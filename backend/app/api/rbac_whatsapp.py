"""
app/api/rbac_whatsapp.py — Employees, Roles, Permissions, Departments, Independent WhatsApp & Audit Logs
"""
from __future__ import annotations

import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.auth import require_permission
from app.core.security import hash_password
from app.core.audit import record_audit
from app.db.database import get_db
from app.models import (
    Role, Permission, Department, Employee,
    WhatsAppConfig, WhatsAppTemplate, WhatsAppMessage, AuditLog, Guest,
)
from app.services.whatsapp_service import send_whatsapp_message, normalize_phone

logger = logging.getLogger(__name__)
router = APIRouter(tags=["rbac-whatsapp"])


# ── Employees, Roles & Departments ────────────────────────────────────────────

@router.get("/api/admin/roles")
async def list_roles(
    db: Session = Depends(get_db),
    _=Depends(require_permission("employees:view", "employees:manage")),
):
    roles = db.query(Role).all()
    perms = db.query(Permission).order_by(Permission.module, Permission.code).all()
    return {
        "roles": [
            {
                "id": r.id,
                "name": r.name,
                "display_name": r.display_name,
                "description": r.description,
                "permissions": [p.code for p in r.permissions],
            }
            for r in roles
        ],
        "all_permissions": [
            {"id": p.id, "code": p.code, "module": p.module, "description": p.description}
            for p in perms
        ],
    }


@router.put("/api/admin/roles/{role_id}/permissions")
async def update_role_permissions(
    role_id: int,
    body: dict,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("employees:manage")),
):
    role = db.query(Role).filter(Role.id == role_id).first()
    if not role:
        raise HTTPException(status_code=404, detail="Role not found")
    if role.name == "SUPER_ADMIN":
        raise HTTPException(status_code=400, detail="Cannot restrict Super Admin permissions")
    codes = body.get("permissions", [])
    perms = db.query(Permission).filter(Permission.code.in_(codes)).all()
    role.permissions = perms
    record_audit(db, actor=emp, action="update_permissions", module="rbac", entity_type="role", entity_id=role.id, details=f"{role.name}: {len(perms)} perms")
    db.commit()
    return {"message": "Role permissions updated"}


@router.get("/api/admin/departments")
async def list_departments(
    db: Session = Depends(get_db),
    _=Depends(require_permission("employees:view", "ledger:view_dept", "ledger:view_all")),
):
    return db.query(Department).order_by(Department.name).all()


class DepartmentCreate(BaseModel):
    name: str
    code: str
    description: str = ""
    opening_balance: float = 0.0


@router.post("/api/admin/departments")
async def create_department(
    payload: DepartmentCreate,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("employees:manage")),
):
    if db.query(Department).filter((Department.name == payload.name) | (Department.code == payload.code.upper())).first():
        raise HTTPException(status_code=400, detail="Department name or code already exists")
    d = Department(
        name=payload.name.strip(),
        code=payload.code.strip().upper(),
        description=payload.description,
        opening_balance=payload.opening_balance,
        current_balance=payload.opening_balance,
    )
    db.add(d)
    db.flush()
    record_audit(db, actor=emp, action="create", module="rbac", entity_type="department", entity_id=d.id, details=d.name)
    db.commit()
    return {"id": d.id, "message": "Department created"}


@router.get("/api/admin/employees")
async def list_employees(
    db: Session = Depends(get_db),
    _=Depends(require_permission("employees:view", "employees:manage")),
):
    emps = db.query(Employee).order_by(Employee.created_at.desc()).all()
    return [
        {
            "id": e.id,
            "username": e.username,
            "full_name": e.full_name,
            "email": e.email,
            "mobile": e.mobile,
            "designation": e.designation,
            "role_id": e.role_id,
            "role_name": e.role.name if e.role else "",
            "role_display": e.role.display_name if e.role else "",
            "department_id": e.department_id,
            "department_name": e.department.name if e.department else "",
            "is_active": e.is_active,
            "receive_whatsapp_alerts": e.receive_whatsapp_alerts,
        }
        for e in emps
    ]


class EmployeeCreate(BaseModel):
    username: str
    full_name: str
    email: Optional[str] = None
    mobile: str
    password: str
    role_id: int
    department_id: Optional[int] = None
    designation: str = ""
    receive_whatsapp_alerts: bool = False


@router.post("/api/admin/employees")
async def create_employee(
    payload: EmployeeCreate,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("employees:manage")),
):
    if db.query(Employee).filter(Employee.username == payload.username.strip()).first():
        raise HTTPException(status_code=400, detail="Username already exists")
    new_emp = Employee(
        username=payload.username.strip(),
        full_name=payload.full_name.strip(),
        email=payload.email,
        mobile=payload.mobile,
        hashed_password=hash_password(payload.password),
        role_id=payload.role_id,
        department_id=payload.department_id,
        designation=payload.designation,
        receive_whatsapp_alerts=payload.receive_whatsapp_alerts,
    )
    db.add(new_emp)
    db.flush()
    record_audit(db, actor=emp, action="create", module="rbac", entity_type="employee", entity_id=new_emp.id, details=new_emp.username)
    db.commit()
    return {"id": new_emp.id, "message": "Employee created"}


@router.patch("/api/admin/employees/{emp_id}")
async def update_employee(
    emp_id: int,
    body: dict,
    db: Session = Depends(get_db),
    actor: Employee = Depends(require_permission("employees:manage")),
):
    target = db.query(Employee).filter(Employee.id == emp_id).first()
    if not target:
        raise HTTPException(status_code=404, detail="Employee not found")
    if "username" in body and body["username"]:
        new_uname = body["username"].strip()
        if new_uname != target.username:
            if db.query(Employee).filter(Employee.username == new_uname).first():
                raise HTTPException(status_code=400, detail="Username already exists")
            target.username = new_uname
    for field in ("full_name", "mobile", "email", "designation", "role_id", "department_id", "is_active", "receive_whatsapp_alerts"):
        if field in body:
            setattr(target, field, body[field])
    if body.get("password"):
        target.hashed_password = hash_password(body["password"])
    record_audit(db, actor=actor, action="update", module="rbac", entity_type="employee", entity_id=target.id, details=target.username)
    db.commit()
    return {"message": "Employee updated"}


# ── Independent WhatsApp Management ───────────────────────────────────────────

@router.get("/api/admin/whatsapp/config")
async def get_whatsapp_config(
    db: Session = Depends(get_db),
    _=Depends(require_permission("whatsapp:view", "whatsapp:manage")),
):
    cfg = db.query(WhatsAppConfig).first()
    templates = db.query(WhatsAppTemplate).order_by(WhatsAppTemplate.name).all()
    settings = get_settings()
    return {
        "config": {
            "id": cfg.id if cfg else 1,
            "business_name": cfg.business_name if cfg else "Bagheera's Camp",
            "phone_number_id": cfg.phone_number_id if cfg else "",
            "waba_id": cfg.waba_id if cfg else "",
            "verify_token": cfg.verify_token if cfg else settings.whatsapp_verify_token,
            "is_active": cfg.is_active if cfg else True,
            "auto_reply_enabled": cfg.auto_reply_enabled if cfg else True,
            "booking_confirmation_enabled": cfg.booking_confirmation_enabled if cfg else True,
            "checkin_reminder_enabled": cfg.checkin_reminder_enabled if cfg else True,
            "payment_reminder_enabled": cfg.payment_reminder_enabled if cfg else True,
            "api_token_configured": bool(settings.whatsapp_access_token),
        },
        "templates": templates,
    }


@router.put("/api/admin/whatsapp/config")
async def update_whatsapp_config(
    body: dict,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("whatsapp:manage")),
):
    cfg = db.query(WhatsAppConfig).first()
    if not cfg:
        cfg = WhatsAppConfig()
        db.add(cfg)
    for field in (
        "business_name", "phone_number_id", "waba_id", "verify_token",
        "is_active", "auto_reply_enabled", "booking_confirmation_enabled",
        "checkin_reminder_enabled", "payment_reminder_enabled",
    ):
        if field in body:
            setattr(cfg, field, body[field])
    record_audit(db, actor=emp, action="update", module="whatsapp", entity_type="whatsapp_config", entity_id=1)
    db.commit()
    return {"message": "WhatsApp configuration updated"}


class WhatsAppTemplatePayload(BaseModel):
    name: str
    category: str = "general"
    body_text: str
    is_active: bool = True


@router.post("/api/admin/whatsapp/templates")
async def save_whatsapp_template(
    payload: WhatsAppTemplatePayload,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("whatsapp:manage")),
):
    tpl = db.query(WhatsAppTemplate).filter(WhatsAppTemplate.name == payload.name.strip()).first()
    if tpl:
        tpl.category = payload.category
        tpl.body_text = payload.body_text
        tpl.is_active = payload.is_active
    else:
        tpl = WhatsAppTemplate(**payload.model_dump())
        db.add(tpl)
    record_audit(db, actor=emp, action="upsert", module="whatsapp", entity_type="template", entity_id=payload.name)
    db.commit()
    return {"message": "Template saved"}


@router.get("/api/admin/whatsapp/messages")
async def list_whatsapp_messages(
    wa_id: Optional[str] = None,
    db: Session = Depends(get_db),
    _=Depends(require_permission("whatsapp:view", "whatsapp:manage")),
):
    q = db.query(WhatsAppMessage)
    if wa_id:
        q = q.filter(WhatsAppMessage.wa_id == wa_id)
    msgs = q.order_by(WhatsAppMessage.created_at.desc()).limit(200).all()
    return [
        {
            "id": m.id,
            "wa_id": m.wa_id,
            "guest_name": m.guest_name,
            "direction": m.direction,
            "message_type": m.message_type,
            "body": m.body,
            "template_name": m.template_name,
            "delivery_status": m.delivery_status,
            "error_detail": m.error_detail,
            "created_at": m.created_at.isoformat() if m.created_at else "",
        }
        for m in msgs
    ]


class SendWhatsAppPayload(BaseModel):
    mobile: str
    guest_name: str = "Guest"
    body: str


@router.post("/api/admin/whatsapp/send")
async def send_manual_whatsapp(
    payload: SendWhatsAppPayload,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("whatsapp:manage")),
):
    guest = db.query(Guest).filter(Guest.mobile == payload.mobile).first()
    msg = send_whatsapp_message(
        db,
        to_mobile=payload.mobile,
        body=payload.body,
        guest=guest,
        guest_name=payload.guest_name,
    )
    record_audit(db, actor=emp, action="send_message", module="whatsapp", entity_type="whatsapp_message", entity_id=payload.mobile)
    db.commit()
    return {"id": msg.id, "delivery_status": msg.delivery_status}


# ── WhatsApp Cloud API Webhook (Bagheera's Camp) ──────────────────────────────

@router.get("/webhook/whatsapp")
async def verify_whatsapp_webhook(
    hub_mode: str = Query(alias="hub.mode"),
    hub_verify_token: str = Query(alias="hub.verify_token"),
    hub_challenge: str = Query(alias="hub.challenge"),
    db: Session = Depends(get_db),
):
    cfg = db.query(WhatsAppConfig).first()
    expected = cfg.verify_token if cfg and cfg.verify_token else get_settings().whatsapp_verify_token
    if hub_mode == "subscribe" and hub_verify_token == expected:
        return Response(content=hub_challenge, media_type="text/plain")
    raise HTTPException(status_code=403, detail="Verification failed")


@router.post("/webhook/whatsapp")
async def receive_whatsapp_webhook(request: Request, db: Session = Depends(get_db)):
    try:
        body = await request.json()
        entry = (body.get("entry") or [{}])[0]
        changes = (entry.get("changes") or [{}])[0]
        value = changes.get("value", {})

        # Delivery status updates
        statuses = value.get("statuses", [])
        if statuses:
            for st in statuses:
                wamid = st.get("id", "")
                msg = db.query(WhatsAppMessage).filter(WhatsAppMessage.wa_message_id == wamid).first()
                if msg:
                    msg.delivery_status = st.get("status", msg.delivery_status)
                    if st.get("errors"):
                        msg.error_detail = str(st.get("errors"))[:300]
            db.commit()
            return {"status": "statuses_updated"}

        messages = value.get("messages", [])
        if not messages:
            return {"status": "ignored"}

        m = messages[0]
        wa_id = m.get("from", "")
        text_body = m.get("text", {}).get("body", "") if m.get("type") == "text" else str(m.get("type", ""))
        contacts = value.get("contacts", [])
        pname = contacts[0].get("profile", {}).get("name", "Guest") if contacts else "Guest"

        guest = db.query(Guest).filter(Guest.mobile.contains(wa_id[-10:])).first() if wa_id else None
        db.add(WhatsAppMessage(
            wa_id=wa_id,
            guest_id=guest.id if guest else None,
            guest_name=guest.full_name if guest else pname,
            direction="inbound",
            message_type=m.get("type", "text"),
            body=text_body,
            wa_message_id=m.get("id", ""),
            delivery_status="received",
        ))

        cfg = db.query(WhatsAppConfig).first()
        if cfg and cfg.auto_reply_enabled and text_body:
            upper = text_body.strip().upper()
            if "MENU" in upper:
                reply = "Welcome to Bagheera's Camp Dining! Our Jawai Kitchen serves Rajasthani & Continental specialties. Contact Front Office or your camp host to place an order."
            elif "SAFARI" in upper:
                reply = "Jawai Leopard Safaris run daily at 06:00 AM and 04:00 PM in 4x4 Gypsies. Let us know your preferred slot and pax!"
            elif "HELP" in upper or "HI" == upper or "HELLO" == upper:
                reply = "Namaste from Bagheera's Camp, Jawai! Reply MENU for dining, SAFARI for leopard excursions, or message us your request and our camp concierge will assist you."
            else:
                reply = ""
            if reply:
                send_whatsapp_message(db, to_mobile=wa_id, body=reply, guest=guest, guest_name=pname)

        db.commit()
        return {"status": "processed"}
    except Exception as exc:
        logger.exception("Webhook error: %s", exc)
        return {"status": "error"}


# ── Audit Logs ────────────────────────────────────────────────────────────────

@router.get("/audit-logs")
async def list_audit_logs(
    module: str = "all",
    limit: int = 100,
    db: Session = Depends(get_db),
    _=Depends(require_permission("audit:view")),
):
    q = db.query(AuditLog)
    if module != "all":
        q = q.filter(AuditLog.module == module)
    return q.order_by(AuditLog.created_at.desc()).limit(limit).all()
