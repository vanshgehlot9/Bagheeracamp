"""
app/services/whatsapp_service.py — Independent WhatsApp Business Cloud API service for Bagheera's Camp
Never shares credentials or customer data with Jee Ri Haveli.
"""
from __future__ import annotations

import logging
import re
from typing import Optional
import httpx
from sqlalchemy.orm import Session

from app.config import get_settings
from app.models.whatsapp import WhatsAppConfig, WhatsAppMessage, WhatsAppTemplate
from app.models.hotel import Guest

logger = logging.getLogger(__name__)


def normalize_phone(mobile: str) -> str:
    clean = re.sub(r"[\s\-\(\)\+]", "", mobile or "")
    digits = re.sub(r"\D", "", clean)
    if len(digits) == 10:
        return "91" + digits
    return digits


def send_whatsapp_message(
    db: Session,
    *,
    to_mobile: str,
    body: str,
    guest: Optional[Guest] = None,
    guest_name: str = "Guest",
    template_name: str = "",
) -> WhatsAppMessage:
    settings = get_settings()
    wa_id = normalize_phone(to_mobile)

    cfg = db.query(WhatsAppConfig).first()
    token = settings.whatsapp_access_token
    phone_id = (cfg.phone_number_id if cfg and cfg.phone_number_id else settings.whatsapp_phone_number_id)

    wa_message_id = ""
    delivery_status = "queued_local"
    error_detail = ""

    if token and phone_id and wa_id:
        url = f"https://graph.facebook.com/v21.0/{phone_id}/messages"
        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }
        payload = {
            "messaging_product": "whatsapp",
            "to": wa_id,
            "type": "text",
            "text": {"preview_url": False, "body": body},
        }
        try:
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(url, headers=headers, json=payload)
            if resp.status_code in (200, 201):
                data = resp.json()
                wa_message_id = data.get("messages", [{}])[0].get("id", "")
                delivery_status = "sent"
            else:
                delivery_status = "failed"
                error_detail = resp.text[:300]
                logger.warning("WhatsApp API error %s: %s", resp.status_code, error_detail)
        except Exception as exc:
            delivery_status = "failed"
            error_detail = str(exc)[:300]
            logger.error("WhatsApp send exception: %s", exc)

    msg = WhatsAppMessage(
        wa_id=wa_id,
        guest_id=guest.id if guest else None,
        guest_name=guest.full_name if guest else guest_name,
        direction="outbound",
        message_type="template" if template_name else "text",
        body=body,
        template_name=template_name,
        wa_message_id=wa_message_id,
        delivery_status=delivery_status,
        error_detail=error_detail,
    )
    db.add(msg)
    return msg


def render_and_send_template(
    db: Session,
    *,
    template_name: str,
    to_mobile: str,
    variables: dict[str, str],
    guest: Optional[Guest] = None,
    guest_name: str = "Guest",
) -> Optional[WhatsAppMessage]:
    tpl = db.query(WhatsAppTemplate).filter(
        WhatsAppTemplate.name == template_name,
        WhatsAppTemplate.is_active == True,
    ).first()
    if not tpl:
        return None
    text = tpl.body_text
    for k, v in variables.items():
        text = text.replace(f"{{{{{k}}}}}", str(v))
    return send_whatsapp_message(
        db,
        to_mobile=to_mobile,
        body=text,
        guest=guest,
        guest_name=guest_name,
        template_name=template_name,
    )
