"""
app/core/auth.py — JWT Authentication & Granular RBAC Permission Enforcement
"""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Dict, Optional

from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db.database import get_db
from app.models.auth import Employee

settings = get_settings()
security_scheme = HTTPBearer(auto_error=False)
COOKIE_NAME = "bagheera_erp_session"


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    expire = datetime.now(timezone.utc) + (
        expires_delta or timedelta(minutes=settings.access_token_expire_minutes)
    )
    to_encode.update({"exp": expire})
    return jwt.encode(to_encode, settings.secret_key, algorithm=settings.algorithm)


def _extract_token(request: Request, credentials: Optional[HTTPAuthorizationCredentials]) -> Optional[str]:
    if credentials and credentials.credentials:
        return credentials.credentials
    auth_header = request.headers.get("authorization")
    if auth_header and auth_header.lower().startswith("bearer "):
        return auth_header.split(" ", 1)[1].strip()
    return request.cookies.get(COOKIE_NAME)


async def get_current_employee(
    request: Request,
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: Session = Depends(get_db),
) -> Employee:
    token = _extract_token(request, credentials)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        payload = jwt.decode(token, settings.secret_key, algorithms=[settings.algorithm])
        username: Optional[str] = payload.get("sub")
        if not username:
            raise HTTPException(status_code=401, detail="Invalid token")
    except JWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc

    emp = db.query(Employee).filter(Employee.username == username, Employee.is_active == True).first()
    if not emp:
        raise HTTPException(status_code=401, detail="User account inactive or not found")
    return emp


def get_employee_permissions(emp: Employee) -> set[str]:
    if not emp.role:
        return set()
    if emp.role.name == "SUPER_ADMIN":
        return {"*"}
    return {p.code for p in emp.role.permissions}


def require_permission(*required_codes: str):
    """Backend dependency enforcing RBAC permission(s) on every sensitive endpoint."""
    async def _checker(emp: Employee = Depends(get_current_employee)) -> Employee:
        perms = get_employee_permissions(emp)
        if "*" in perms:
            return emp
        if not any(code in perms for code in required_codes):
            raise HTTPException(
                status_code=403,
                detail=f"Permission denied. Required: {', '.join(required_codes)}",
            )
        return emp

    return _checker
