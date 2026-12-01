"""
app/services/ledger_service.py — Double-Entry Departmental Ledger & Purchase Posting
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.auth import Department, Employee
from app.models.finance import (
    LedgerEntry, AccountingJournalLine, PaymentMethod, Supplier, PurchaseOrder,
)
from app.models.inventory import Ingredient, InventoryTransaction
from app.services.inventory_service import _convert_qty
from app.core.audit import record_audit


def _next_entry_number(db: Session, prefix: str = "TXN") -> str:
    count = db.query(LedgerEntry).count() + 1
    return f"{prefix}-{1000 + count}"


def approve_ledger_entry(
    db: Session,
    entry: LedgerEntry,
    approver: Employee,
) -> LedgerEntry:
    """
    Approves a pending departmental ledger entry:
    1. Updates department balance
    2. Updates cash/bank/UPI payment method balance
    3. Updates supplier payable if applicable
    4. Generates balanced double-entry AccountingJournalLine records (Debit == Credit)
    """
    if entry.approval_status == "approved":
        return entry
    if entry.approval_status == "rejected":
        raise HTTPException(status_code=400, detail="Cannot approve an already rejected entry")

    dept = db.query(Department).filter(Department.id == entry.department_id).with_for_update().first()
    if not dept:
        raise HTTPException(status_code=404, detail="Department not found")

    pm: Optional[PaymentMethod] = None
    if entry.payment_method_id:
        pm = db.query(PaymentMethod).filter(PaymentMethod.id == entry.payment_method_id).with_for_update().first()

    supplier: Optional[Supplier] = None
    if entry.supplier_id:
        supplier = db.query(Supplier).filter(Supplier.id == entry.supplier_id).with_for_update().first()

    amt = float(entry.amount)
    is_credit = entry.debit_credit == "credit"  # credit = income/inflow to department; debit = expense/outflow

    # Update department running balance
    if is_credit:
        dept.current_balance = round(dept.current_balance + amt, 2)
    else:
        dept.current_balance = round(dept.current_balance - amt, 2)
    entry.running_balance = dept.current_balance

    # Update payment method & supplier balances + build double-entry journal lines
    pm_name = pm.name if pm else "Cash"
    pm_code = f"ACCT-{pm.account_type.upper()}" if pm else "ACCT-CASH"
    cat_name = entry.category.name if entry.category else entry.entry_type.replace("_", " ").title()

    if entry.entry_type == "supplier_payment" and supplier:
        # Paying off a vendor payable: Debit Accounts Payable, Credit Cash/Bank
        supplier.current_payable = round(supplier.current_payable - amt, 2)
        if pm and pm.account_type != "credit":
            pm.current_balance = round(pm.current_balance - amt, 2)
        db.add(AccountingJournalLine(
            ledger_entry_id=entry.id,
            account_code="2010-AP",
            account_name=f"Accounts Payable — {supplier.name}",
            debit=amt,
            credit=0.0,
            department_id=dept.id,
        ))
        db.add(AccountingJournalLine(
            ledger_entry_id=entry.id,
            account_code=pm_code,
            account_name=pm_name,
            debit=0.0,
            credit=amt,
            department_id=dept.id,
        ))
    elif is_credit:
        # Department Income: Debit Cash/Bank, Credit Department Revenue
        if pm and pm.account_type != "credit":
            pm.current_balance = round(pm.current_balance + amt, 2)
        db.add(AccountingJournalLine(
            ledger_entry_id=entry.id,
            account_code=pm_code,
            account_name=pm_name,
            debit=amt,
            credit=0.0,
            department_id=dept.id,
        ))
        db.add(AccountingJournalLine(
            ledger_entry_id=entry.id,
            account_code=f"4000-{dept.code}",
            account_name=f"Revenue — {dept.name}",
            debit=0.0,
            credit=amt,
            department_id=dept.id,
        ))
    else:
        # Expense / Purchase / Petty Cash / Reimbursement: Debit Expense, Credit Payment Method (or AP)
        if pm and pm.account_type == "credit" and supplier:
            supplier.current_payable = round(supplier.current_payable + amt, 2)
            credit_code = "2010-AP"
            credit_name = f"Accounts Payable — {supplier.name}"
        else:
            if pm:
                pm.current_balance = round(pm.current_balance - amt, 2)
            credit_code = pm_code
            credit_name = pm_name

        db.add(AccountingJournalLine(
            ledger_entry_id=entry.id,
            account_code=f"5000-{dept.code}",
            account_name=f"{cat_name} — {dept.name}",
            debit=amt,
            credit=0.0,
            department_id=dept.id,
        ))
        db.add(AccountingJournalLine(
            ledger_entry_id=entry.id,
            account_code=credit_code,
            account_name=credit_name,
            debit=0.0,
            credit=amt,
            department_id=dept.id,
        ))

    entry.approval_status = "approved"
    entry.approved_by_id = approver.id
    entry.approved_at = datetime.now(timezone.utc)

    record_audit(
        db,
        actor=approver,
        action="approve",
        module="ledger",
        entity_type="ledger_entry",
        entity_id=entry.id,
        details=f"Approved {entry.entry_number} ({dept.name}) ₹{amt}",
    )
    return entry


def approve_purchase_order(
    db: Session,
    po: PurchaseOrder,
    approver: Employee,
    payment_method_id: Optional[int] = None,
) -> PurchaseOrder:
    """
    Approves a Purchase Order:
    - Increases ingredient inventory once (checked via po.inventory_posted)
    - Creates & approves corresponding departmental ledger entry once (checked via po.ledger_posted)
    """
    if po.approval_status == "approved" and po.inventory_posted and po.ledger_posted:
        return po
    if po.approval_status == "rejected":
        raise HTTPException(status_code=400, detail="Cannot approve a rejected purchase order")

    # 1. Post Inventory Stock Increase (once)
    if not po.inventory_posted:
        for item in po.items:
            if not item.ingredient_id:
                continue
            ing = db.query(Ingredient).filter(Ingredient.id == item.ingredient_id).with_for_update().first()
            if not ing:
                continue
            from_conv = item.unit.conversion_to_base if item.unit else ing.unit.conversion_to_base
            add_qty = _convert_qty(item.quantity, from_conv, ing.unit.conversion_to_base)

            prev_stock = ing.current_stock
            new_stock = round(prev_stock + add_qty, 4)
            ing.current_stock = new_stock
            if add_qty > 0:
                ing.cost_per_unit = round(item.total_price / add_qty, 4)
            if item.expiry_date:
                ing.expiry_date = item.expiry_date

            db.add(InventoryTransaction(
                ingredient_id=ing.id,
                transaction_type="purchase",
                quantity_change=add_qty,
                previous_stock=prev_stock,
                new_stock=new_stock,
                unit_cost=ing.cost_per_unit,
                total_cost=item.total_price,
                reference_type="purchase_order",
                reference_id=str(po.id),
                notes=f"Purchase Order {po.po_number} (Inv: {po.invoice_number or 'N/A'})",
                created_by_id=approver.id,
            ))
        po.inventory_posted = True

    # 2. Post Departmental Ledger Entry (once)
    if not po.ledger_posted:
        # If unpaid/partial, credit supplier payable via Supplier Credit payment method if none provided
        if not payment_method_id:
            credit_pm = db.query(PaymentMethod).filter(PaymentMethod.account_type == "credit").first()
            payment_method_id = credit_pm.id if credit_pm else None

        entry = LedgerEntry(
            entry_number=_next_entry_number(db, "PO-TXN"),
            transaction_date=po.purchase_date,
            department_id=po.department_id,
            entry_type="purchase",
            debit_credit="debit",
            payment_method_id=payment_method_id,
            supplier_id=po.supplier_id,
            description=f"Purchase Order {po.po_number} — {po.supplier.name if po.supplier else 'Supplier'}",
            amount=po.total_amount,
            invoice_number=po.invoice_number,
            bill_file_url=po.bill_file_url,
            approval_status="pending",
            reference_type="purchase_order",
            reference_id=str(po.id),
            notes=po.notes,
            created_by_id=po.created_by_id or approver.id,
        )
        db.add(entry)
        db.flush()
        approve_ledger_entry(db, entry, approver)
        po.ledger_posted = True

    po.approval_status = "approved"
    po.approved_by_id = approver.id

    record_audit(
        db,
        actor=approver,
        action="approve_po",
        module="suppliers",
        entity_type="purchase_order",
        entity_id=po.id,
        details=f"Approved PO {po.po_number} ₹{po.total_amount}",
    )
    return po
