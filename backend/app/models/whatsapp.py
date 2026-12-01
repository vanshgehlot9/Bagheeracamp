"""
app/models/whatsapp.py — Independent WhatsApp Configuration, Templates, Messages & Audit Logs
"""
from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, ForeignKey, Text
)
from sqlalchemy.orm import relationship
from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class WhatsAppConfig(Base):
    __tablename__ = "whatsapp_config"

    id = Column(Integer, primary_key=True, index=True)
    business_name = Column(String(120), default="Bagheera's Camp")
    phone_number_id = Column(String(80), default="")
    waba_id = Column(String(80), default="")
    verify_token = Column(String(120), default="bagheera_verify_token_2026")
    is_active = Column(Boolean, default=True)
    auto_reply_enabled = Column(Boolean, default=True)
    booking_confirmation_enabled = Column(Boolean, default=True)
    checkin_reminder_enabled = Column(Boolean, default=True)
    payment_reminder_enabled = Column(Boolean, default=True)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class WhatsAppTemplate(Base):
    __tablename__ = "whatsapp_templates"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    category = Column(String(50), default="general")  # booking_confirmation | checkin | checkout | payment_reminder | general
    language = Column(String(20), default="en")
    body_text = Column(Text, nullable=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)


class WhatsAppMessage(Base):
    __tablename__ = "whatsapp_messages"

    id = Column(Integer, primary_key=True, index=True)
    wa_id = Column(String(30), nullable=False, index=True)
    guest_id = Column(Integer, ForeignKey("guests.id"), nullable=True)
    guest_name = Column(String(120), default="Guest")
    direction = Column(String(15), nullable=False)  # inbound | outbound
    message_type = Column(String(30), default="text")
    body = Column(Text, nullable=False)
    template_name = Column(String(100), default="")
    wa_message_id = Column(String(120), default="", index=True)
    delivery_status = Column(String(30), default="sent")  # queued | sent | delivered | read | failed
    error_detail = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)

    guest = relationship("Guest", back_populates="whatsapp_messages")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, index=True)
    actor_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    actor_username = Column(String(64), default="system")
    action = Column(String(80), nullable=False)       # e.g. create, update, delete, approve, reject, deduct_stock
    module = Column(String(60), nullable=False)       # e.g. ledger, inventory, reservations, rbac
    entity_type = Column(String(60), nullable=False)
    entity_id = Column(String(64), default="")
    details = Column(Text, default="")
    ip_address = Column(String(50), default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)
