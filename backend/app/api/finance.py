"""
app/api/finance.py — Department-Wise Ledger, Double-Entry Accounting, Approvals, Cashbook/Bankbook, Exports & Suppliers/POs
"""
from __future__ import annotations

import io
import os
import uuid
from datetime import date, datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook
from pydantic import BaseModel
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer
from reportlab.lib.styles import getSampleStyleSheet
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.auth import get_employee_permissions, require_permission
from app.core.audit import record_audit
from app.db.database import get_db
from app.models import (
    Department, Employee, ExpenseCategory, PaymentMethod,
    Supplier, PurchaseOrder, PurchaseOrderItem,
    LedgerEntry, AccountingJournalLine,
)
from app.services.ledger_service import (
    _next_entry_number,
    approve_ledger_entry,
    approve_purchase_order,
)

router = APIRouter(prefix="/api/admin", tags=["finance-ledger-suppliers"])


# ── Meta & Departments ────────────────────────────────────────────────────────

@router.get("/finance/meta")
async def get_finance_meta(
    db: Session = Depends(get_db),
    _=Depends(require_permission("ledger:view_dept", "ledger:view_all", "ledger:create", "suppliers:view")),
):
    return {
        "departments": db.query(Department).filter(Department.is_active == True).order_by(Department.name).all(),
        "expense_categories": db.query(ExpenseCategory).order_by(ExpenseCategory.name).all(),
        "payment_methods": db.query(PaymentMethod).filter(PaymentMethod.is_active == True).order_by(PaymentMethod.id).all(),
    }


@router.get("/finance/dashboard")
async def get_finance_dashboard(
    db: Session = Depends(get_db),
    _=Depends(require_permission("ledger:view_all", "ledger:view_dept")),
):
    approved = db.query(LedgerEntry).filter(LedgerEntry.approval_status == "approved").all()
    total_income = round(sum(e.amount for e in approved if e.debit_credit == "credit"), 2)
    total_expenses = round(sum(e.amount for e in approved if e.debit_credit == "debit"), 2)
    net_balance = round(total_income - total_expenses, 2)
    pending_approvals = db.query(LedgerEntry).filter(LedgerEntry.approval_status == "pending").count()

    suppliers = db.query(Supplier).filter(Supplier.is_active == True).all()
    outstanding_payables = round(sum(max(0.0, s.current_payable) for s in suppliers), 2)

    pms = db.query(PaymentMethod).filter(PaymentMethod.is_active == True).all()
    cash_balance = round(sum(p.current_balance for p in pms if p.account_type == "cash"), 2)
    bank_balance = round(sum(p.current_balance for p in pms if p.account_type in ("bank", "upi")), 2)

    depts = db.query(Department).filter(Department.is_active == True).all()
    dept_breakdown = []
    for d in depts:
        exp = sum(e.amount for e in approved if e.department_id == d.id and e.debit_credit == "debit")
        inc = sum(e.amount for e in approved if e.department_id == d.id and e.debit_credit == "credit")
        dept_breakdown.append({
            "id": d.id,
            "name": d.name,
            "code": d.code,
            "expenses": round(exp, 2),
            "income": round(inc, 2),
            "balance": round(d.current_balance, 2),
        })

    return {
        "total_income": total_income,
        "total_expenses": total_expenses,
        "net_operating_balance": net_balance,
        "outstanding_vendor_payables": outstanding_payables,
        "pending_approvals": pending_approvals,
        "cash_balance": cash_balance,
        "bank_balance": bank_balance,
        "department_expenditure": dept_breakdown,
    }


# ── Bill / Receipt File Upload ────────────────────────────────────────────────

@router.post("/finance/upload-bill")
async def upload_bill_file(
    file: UploadFile = File(...),
    emp: Employee = Depends(require_permission("ledger:create", "suppliers:manage")),
):
    settings = get_settings()
    os.makedirs(settings.upload_dir, exist_ok=True)
    ext = os.path.splitext(file.filename or "bill.pdf")[1].lower()
    if ext not in (".pdf", ".png", ".jpg", ".jpeg", ".webp"):
        raise HTTPException(status_code=400, detail="Only PDF, PNG, JPG, or WEBP receipts allowed")
    fname = f"bill_{uuid.uuid4().hex[:12]}{ext}"
    fpath = os.path.join(settings.upload_dir, fname)
    content = await file.read()
    with open(fpath, "wb") as f:
        f.write(content)
    return {"url": f"/static/uploads/{fname}", "filename": fname}


# ── Departmental Ledger Entries ───────────────────────────────────────────────

class LedgerEntryCreate(BaseModel):
    transaction_date: date
    department_id: int
    entry_type: str = "expense"   # expense | purchase | supplier_payment | petty_cash | cash_tx | bank_tx | advance | reimbursement | income
    debit_credit: str = "debit"   # debit | credit
    category_id: Optional[int] = None
    payment_method_id: Optional[int] = None
    supplier_id: Optional[int] = None
    description: str
    amount: float
    invoice_number: str = ""
    bill_file_url: str = ""
    notes: str = ""


def _serialize_ledger(e: LedgerEntry) -> dict:
    return {
        "id": e.id,
        "entry_number": e.entry_number,
        "transaction_date": e.transaction_date.isoformat(),
        "department_id": e.department_id,
        "department_name": e.department.name if e.department else "",
        "entry_type": e.entry_type,
        "debit_credit": e.debit_credit,
        "category_id": e.category_id,
        "category_name": e.category.name if e.category else "",
        "payment_method_id": e.payment_method_id,
        "payment_method_name": e.payment_method.name if e.payment_method else "",
        "supplier_id": e.supplier_id,
        "supplier_name": e.supplier.name if e.supplier else "",
        "description": e.description,
        "amount": e.amount,
        "running_balance": e.running_balance,
        "invoice_number": e.invoice_number,
        "bill_file_url": e.bill_file_url,
        "approval_status": e.approval_status,
        "rejection_reason": e.rejection_reason,
        "notes": e.notes,
        "journal_lines": [
            {"account_code": j.account_code, "account_name": j.account_name, "debit": j.debit, "credit": j.credit}
            for j in e.journal_lines
        ],
        "created_at": e.created_at.isoformat() if e.created_at else "",
    }


def _query_ledger(
    db: Session,
    emp: Employee,
    department_id: Optional[int],
    approval_status: str,
    entry_type: str,
    start_date: Optional[date],
    end_date: Optional[date],
    book_type: str = "all",  # all | cashbook | bankbook
):
    perms = get_employee_permissions(emp)
    q = db.query(LedgerEntry)
    if "*" not in perms and "ledger:view_all" not in perms:
        if emp.department_id:
            q = q.filter(LedgerEntry.department_id == emp.department_id)
    elif department_id:
        q = q.filter(LedgerEntry.department_id == department_id)

    if approval_status != "all":
        q = q.filter(LedgerEntry.approval_status == approval_status)
    if entry_type != "all":
        q = q.filter(LedgerEntry.entry_type == entry_type)
    if start_date:
        q = q.filter(LedgerEntry.transaction_date >= start_date)
    if end_date:
        q = q.filter(LedgerEntry.transaction_date <= end_date)
    if book_type == "cashbook":
        q = q.join(PaymentMethod).filter(PaymentMethod.account_type == "cash")
    elif book_type == "bankbook":
        q = q.join(PaymentMethod).filter(PaymentMethod.account_type.in_(["bank", "upi", "card"]))

    return q.order_by(LedgerEntry.transaction_date.desc(), LedgerEntry.id.desc()).all()


@router.get("/ledger")
async def list_ledger_entries(
    department_id: Optional[int] = None,
    approval_status: str = "all",
    entry_type: str = "all",
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    book_type: str = "all",
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("ledger:view_dept", "ledger:view_all")),
):
    rows = _query_ledger(db, emp, department_id, approval_status, entry_type, start_date, end_date, book_type)
    return [_serialize_ledger(e) for e in rows]


@router.post("/ledger")
async def create_ledger_entry(
    payload: LedgerEntryCreate,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("ledger:create")),
):
    if payload.amount <= 0:
        raise HTTPException(status_code=400, detail="Amount must be greater than zero")

    entry = LedgerEntry(
        entry_number=_next_entry_number(db, "LED"),
        transaction_date=payload.transaction_date,
        department_id=payload.department_id,
        entry_type=payload.entry_type,
        debit_credit=payload.debit_credit,
        category_id=payload.category_id,
        payment_method_id=payload.payment_method_id,
        supplier_id=payload.supplier_id,
        description=payload.description,
        amount=round(payload.amount, 2),
        invoice_number=payload.invoice_number,
        bill_file_url=payload.bill_file_url,
        approval_status="pending",
        notes=payload.notes,
        created_by_id=emp.id,
    )
    db.add(entry)
    db.flush()
    record_audit(db, actor=emp, action="create", module="ledger", entity_type="ledger_entry", entity_id=entry.id, details=f"{entry.entry_number} ₹{entry.amount} (pending)")
    db.commit()
    return {"id": entry.id, "entry_number": entry.entry_number, "approval_status": "pending"}


@router.post("/ledger/{entry_id}/approve")
async def approve_entry(
    entry_id: int,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("ledger:approve")),
):
    entry = db.query(LedgerEntry).filter(LedgerEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Ledger entry not found")
    approve_ledger_entry(db, entry, emp)
    db.commit()
    return {"message": "Ledger entry approved & posted to double-entry journal", "running_balance": entry.running_balance}


@router.post("/ledger/{entry_id}/reject")
async def reject_entry(
    entry_id: int,
    body: dict,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("ledger:approve")),
):
    entry = db.query(LedgerEntry).filter(LedgerEntry.id == entry_id).first()
    if not entry:
        raise HTTPException(status_code=404, detail="Ledger entry not found")
    if entry.approval_status != "pending":
        raise HTTPException(status_code=400, detail="Only pending entries can be rejected")
    entry.approval_status = "rejected"
    entry.approved_by_id = emp.id
    entry.approved_at = datetime.now(timezone.utc)
    entry.rejection_reason = body.get("reason", "Rejected by manager")
    record_audit(db, actor=emp, action="reject", module="ledger", entity_type="ledger_entry", entity_id=entry.id, details=entry.rejection_reason)
    db.commit()
    return {"message": "Ledger entry rejected"}


@router.get("/ledger/export/excel")
async def export_ledger_excel(
    department_id: Optional[int] = None,
    approval_status: str = "approved",
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("ledger:view_dept", "ledger:view_all")),
):
    rows = _query_ledger(db, emp, department_id, approval_status, "all", start_date, end_date)
    wb = Workbook()
    ws = wb.active
    ws.title = "Department Ledger"
    ws.append(["Entry #", "Date", "Department", "Type", "D/C", "Category", "Payment Method", "Supplier", "Description", "Invoice #", "Amount (INR)", "Running Balance", "Status"])
    for e in rows:
        ws.append([
            e.entry_number,
            e.transaction_date.isoformat(),
            e.department.name if e.department else "",
            e.entry_type,
            e.debit_credit.upper(),
            e.category.name if e.category else "",
            e.payment_method.name if e.payment_method else "",
            e.supplier.name if e.supplier else "",
            e.description,
            e.invoice_number,
            e.amount,
            e.running_balance,
            e.approval_status,
        ])
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": "attachment; filename=bagheera_ledger.xlsx"},
    )


@router.get("/ledger/export/pdf")
async def export_ledger_pdf(
    department_id: Optional[int] = None,
    approval_status: str = "approved",
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("ledger:view_dept", "ledger:view_all")),
):
    rows = _query_ledger(db, emp, department_id, approval_status, "all", start_date, end_date)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=landscape(A4))
    styles = getSampleStyleSheet()
    elements = [
        Paragraph("Bagheera's Camp — Departmental Financial Ledger", styles["Title"]),
        Spacer(1, 12),
    ]
    data = [["Entry #", "Date", "Department", "Type", "D/C", "Description", "Amount (INR)", "Status"]]
    for e in rows:
        data.append([
            e.entry_number,
            e.transaction_date.isoformat(),
            e.department.name if e.department else "",
            e.entry_type,
            e.debit_credit.upper(),
            e.description[:45],
            f"{e.amount:,.2f}",
            e.approval_status.upper(),
        ])
    table = Table(data, repeatRows=1)
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#b45309")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
    ]))
    elements.append(table)
    doc.build(elements)
    buf.seek(0)
    return StreamingResponse(
        buf,
        media_type="application/pdf",
        headers={"Content-Disposition": "attachment; filename=bagheera_ledger.pdf"},
    )


# ── Suppliers & Purchase Orders ───────────────────────────────────────────────

class SupplierCreate(BaseModel):
    name: str
    category: str = "grocery"
    contact_person: str = ""
    mobile: str
    email: str = ""
    address: str = ""
    gst_number: str = ""
    opening_balance: float = 0.0


@router.get("/suppliers")
async def list_suppliers(
    category: str = "all",
    db: Session = Depends(get_db),
    _=Depends(require_permission("suppliers:view", "ledger:view_all")),
):
    q = db.query(Supplier).filter(Supplier.is_active == True)
    if category != "all":
        q = q.filter(Supplier.category == category)
    return q.order_by(Supplier.name).all()


@router.post("/suppliers")
async def create_supplier(
    payload: SupplierCreate,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("suppliers:manage")),
):
    if db.query(Supplier).filter(Supplier.name == payload.name.strip()).first():
        raise HTTPException(status_code=400, detail="Supplier already exists")
    s = Supplier(
        name=payload.name.strip(),
        category=payload.category,
        contact_person=payload.contact_person,
        mobile=payload.mobile,
        email=payload.email,
        address=payload.address,
        gst_number=payload.gst_number,
        opening_balance=payload.opening_balance,
        current_payable=payload.opening_balance,
    )
    db.add(s)
    db.flush()
    record_audit(db, actor=emp, action="create", module="suppliers", entity_type="supplier", entity_id=s.id, details=s.name)
    db.commit()
    return {"id": s.id, "message": "Supplier created"}


class POItemInput(BaseModel):
    ingredient_id: Optional[int] = None
    item_name: str
    quantity: float
    unit_id: Optional[int] = None
    unit_price: float
    expiry_date: Optional[date] = None


class POCreate(BaseModel):
    supplier_id: int
    department_id: int
    invoice_number: str = ""
    purchase_date: date
    bill_file_url: str = ""
    notes: str = ""
    items: List[POItemInput]


@router.get("/purchase-orders")
async def list_purchase_orders(
    db: Session = Depends(get_db),
    _=Depends(require_permission("suppliers:view", "inventory:view")),
):
    pos = db.query(PurchaseOrder).order_by(PurchaseOrder.created_at.desc()).all()
    return [
        {
            "id": p.id,
            "po_number": p.po_number,
            "supplier_id": p.supplier_id,
            "supplier_name": p.supplier.name if p.supplier else "",
            "department_id": p.department_id,
            "department_name": p.department.name if p.department else "",
            "invoice_number": p.invoice_number,
            "purchase_date": p.purchase_date.isoformat(),
            "total_amount": p.total_amount,
            "approval_status": p.approval_status,
            "inventory_posted": p.inventory_posted,
            "ledger_posted": p.ledger_posted,
            "bill_file_url": p.bill_file_url,
            "items": [
                {
                    "id": i.id,
                    "ingredient_id": i.ingredient_id,
                    "item_name": i.item_name,
                    "quantity": i.quantity,
                    "unit_symbol": i.unit.symbol if i.unit else "",
                    "unit_price": i.unit_price,
                    "total_price": i.total_price,
                }
                for i in p.items
            ],
        }
        for p in pos
    ]


@router.post("/purchase-orders")
async def create_purchase_order(
    payload: POCreate,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("suppliers:manage")),
):
    if not payload.items:
        raise HTTPException(status_code=400, detail="Purchase order needs at least one item")
    count = db.query(PurchaseOrder).count() + 1
    po_number = f"PO-{1000 + count}"

    po = PurchaseOrder(
        po_number=po_number,
        supplier_id=payload.supplier_id,
        department_id=payload.department_id,
        invoice_number=payload.invoice_number,
        purchase_date=payload.purchase_date,
        bill_file_url=payload.bill_file_url,
        notes=payload.notes,
        approval_status="pending",
        created_by_id=emp.id,
    )
    db.add(po)
    db.flush()

    total = 0.0
    for item_in in payload.items:
        line_total = round(item_in.quantity * item_in.unit_price, 2)
        total += line_total
        db.add(PurchaseOrderItem(
            purchase_order_id=po.id,
            ingredient_id=item_in.ingredient_id,
            item_name=item_in.item_name,
            quantity=item_in.quantity,
            unit_id=item_in.unit_id,
            unit_price=item_in.unit_price,
            total_price=line_total,
            expiry_date=item_in.expiry_date,
        ))
    po.total_amount = round(total, 2)
    record_audit(db, actor=emp, action="create", module="suppliers", entity_type="purchase_order", entity_id=po.id, details=f"{po_number} ₹{total}")
    db.commit()
    return {"id": po.id, "po_number": po_number, "total_amount": po.total_amount}


@router.post("/purchase-orders/{po_id}/approve")
async def approve_po_endpoint(
    po_id: int,
    body: dict = {},
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("purchases:approve", "ledger:approve")),
):
    po = db.query(PurchaseOrder).filter(PurchaseOrder.id == po_id).first()
    if not po:
        raise HTTPException(status_code=404, detail="Purchase order not found")
    approve_purchase_order(db, po, emp, payment_method_id=body.get("payment_method_id"))
    db.commit()
    return {"message": "Purchase order approved: inventory & ledger updated"}
