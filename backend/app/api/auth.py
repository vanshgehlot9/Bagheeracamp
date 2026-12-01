"""
app/api/auth.py — Authentication & Session endpoints (Local Staff + Firebase Auth)
"""
from __future__ import annotations

import time
import httpx
from fastapi import APIRouter, Depends, Form, HTTPException
from fastapi.responses import JSONResponse
from jose import jwt
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.config import get_settings
from app.core.auth import (
    COOKIE_NAME,
    create_access_token,
    get_current_employee,
    get_employee_permissions,
)
from app.core.security import hash_password, verify_password
from app.core.audit import record_audit
from app.db.database import get_db
from app.models.auth import Department, Employee, Role

router = APIRouter(prefix="/api/auth", tags=["auth"])
FIREBASE_PROJECT_ID = "bagheera-camp"
GOOGLE_CERTS_URL = "https://www.googleapis.com/robot/v1/metadata/x509/securetoken@system.gserviceaccount.com"
_CERTS_CACHE: dict = {"certs": {}, "expires_at": 0.0}


async def _get_firebase_certs() -> dict:
    now = time.time()
    if _CERTS_CACHE["certs"] and now < _CERTS_CACHE["expires_at"]:
        return _CERTS_CACHE["certs"]
    async with httpx.AsyncClient(timeout=10.0) as client:
        resp = await client.get(GOOGLE_CERTS_URL)
        certs = resp.json()
    _CERTS_CACHE["certs"] = certs
    _CERTS_CACHE["expires_at"] = now + 3600.0
    return certs


def _serialize_employee(emp: Employee) -> dict:
    return {
        "id": emp.id,
        "username": emp.username,
        "full_name": emp.full_name,
        "email": emp.email,
        "mobile": emp.mobile,
        "designation": emp.designation,
        "role": emp.role.name if emp.role else None,
        "role_display": emp.role.display_name if emp.role else None,
        "department_id": emp.department_id,
        "department_name": emp.department.name if emp.department else None,
        "permissions": sorted(list(get_employee_permissions(emp))),
    }


def _issue_session(emp: Employee) -> JSONResponse:
    token = create_access_token({"sub": emp.username, "role": emp.role.name if emp.role else "STAFF"})
    resp = JSONResponse({
        "access_token": token,
        "token_type": "bearer",
        "user": _serialize_employee(emp),
    })
    resp.set_cookie(
        key=COOKIE_NAME,
        value=token,
        httponly=True,
        samesite="lax",
        max_age=get_settings().access_token_expire_minutes * 60,
        path="/",
    )
    return resp


@router.post("/login")
async def login(
    username: str = Form(...),
    password: str = Form(...),
    db: Session = Depends(get_db),
):
    ident = username.strip()
    emp = db.query(Employee).filter(
        (Employee.username == ident) | (Employee.email == ident)
    ).first()
    if not emp or not emp.is_active or not verify_password(password, emp.hashed_password):
        raise HTTPException(status_code=401, detail="Invalid username or password")

    record_audit(db, actor=emp, action="login", module="auth", entity_type="employee", entity_id=emp.id)
    db.commit()
    return _issue_session(emp)


class FirebaseLoginPayload(BaseModel):
    id_token: str


@router.post("/firebase-login")
async def firebase_login(
    payload: FirebaseLoginPayload,
    db: Session = Depends(get_db),
):
    """Verifies a Firebase Auth ID token for bagheera-camp and issues an ERP session."""
    try:
        header = jwt.get_unverified_header(payload.id_token)
        kid = header.get("kid")
        certs = await _get_firebase_certs()
        cert = certs.get(kid)
        if not cert:
            _CERTS_CACHE["expires_at"] = 0.0
            certs = await _get_firebase_certs()
            cert = certs.get(kid)
        if not cert:
            raise HTTPException(status_code=401, detail="Invalid Firebase token key")

        claims = jwt.decode(
            payload.id_token,
            cert,
            algorithms=["RS256"],
            audience=FIREBASE_PROJECT_ID,
            issuer=f"https://securetoken.google.com/{FIREBASE_PROJECT_ID}",
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=401, detail=f"Firebase token verification failed: {exc}")

    email = (claims.get("email") or "").strip().lower()
    if not email:
        raise HTTPException(status_code=401, detail="Firebase account has no email")

    emp = db.query(Employee).filter(
        (Employee.email == email) | (Employee.username == email)
    ).first()

    if not emp:
        # Provision Firebase-authenticated camp owner/admin into employees table
        super_role = db.query(Role).filter(Role.name == "SUPER_ADMIN").first()
        admin_dept = db.query(Department).filter(Department.code == "ADMIN").first()
        emp = Employee(
            username=email,
            full_name=claims.get("name") or email.split("@")[0],
            email=email,
            mobile="",
            hashed_password=hash_password(claims.get("user_id") or email),
            role_id=super_role.id,
            department_id=admin_dept.id if admin_dept else None,
            designation="Camp Administrator",
            is_active=True,
            receive_whatsapp_alerts=True,
        )
        db.add(emp)
        db.flush()

    if not emp.is_active:
        raise HTTPException(status_code=403, detail="Account is disabled")

    record_audit(db, actor=emp, action="firebase_login", module="auth", entity_type="employee", entity_id=emp.id)
    db.commit()
    return _issue_session(emp)


@router.post("/logout")
async def logout():
    resp = JSONResponse({"message": "Logged out"})
    resp.delete_cookie(key=COOKIE_NAME, path="/")
    return resp


@router.get("/me")
async def get_me(emp: Employee = Depends(get_current_employee)):
    return _serialize_employee(emp)
