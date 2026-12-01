"""
app/core/audit.py — Centralised Audit Logging helper
"""
from __future__ import annotations

from typing import Optional
from sqlalchemy.orm import Session
from app.models.whatsapp import AuditLog
from app.models.auth import Employee


def record_audit(
    db: Session,
    *,
    actor: Optional[Employee] = None,
    action: str,
    module: str,
    entity_type: str,
    entity_id: str | int = "",
    details: str = "",
    ip_address: str = "",
) -> AuditLog:
    log = AuditLog(
        actor_id=actor.id if actor else None,
        actor_username=actor.username if actor else "system",
        action=action,
        module=module,
        entity_type=entity_type,
        entity_id=str(entity_id),
        details=details,
        ip_address=ip_address,
    )
    db.add(log)
    return log
