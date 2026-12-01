"""
app/api/hotel.py — Rooms, Guests, Reservations, Folios, Room Service & Safari Bookings
"""
from __future__ import annotations

import csv
import io
from datetime import date, datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.auth import require_permission
from app.core.audit import record_audit
from app.db.database import get_db
from app.models import (
    Employee, RoomCategory, Room, Guest, Reservation,
    FolioCharge, ServiceRequest, SafariActivity, SafariBooking,
)
from app.services.whatsapp_service import render_and_send_template

router = APIRouter(prefix="/api/admin", tags=["hotel"])


# ── Rooms & Categories ────────────────────────────────────────────────────────

@router.get("/room-categories")
async def list_room_categories(
    db: Session = Depends(get_db),
    _=Depends(require_permission("reservations:view", "rooms:manage")),
):
    return db.query(RoomCategory).all()


class RoomCreate(BaseModel):
    room_number: str
    category_id: int
    floor_or_zone: str = "Camp Ground"
    price_per_night: float
    notes: str = ""


@router.get("/rooms")
async def list_rooms(
    db: Session = Depends(get_db),
    _=Depends(require_permission("reservations:view", "rooms:manage")),
):
    rooms = db.query(Room).order_by(Room.room_number).all()
    return [
        {
            "id": r.id,
            "room_number": r.room_number,
            "category_id": r.category_id,
            "category_name": r.category.name if r.category else "",
            "floor_or_zone": r.floor_or_zone,
            "status": r.status,
            "price_per_night": r.price_per_night,
            "notes": r.notes,
            "is_active": r.is_active,
        }
        for r in rooms
    ]


@router.post("/rooms")
async def create_room(
    payload: RoomCreate,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("rooms:manage")),
):
    if db.query(Room).filter(Room.room_number == payload.room_number).first():
        raise HTTPException(status_code=400, detail="Room number already exists")
    room = Room(**payload.model_dump())
    db.add(room)
    db.flush()
    record_audit(db, actor=emp, action="create", module="rooms", entity_type="room", entity_id=room.id, details=room.room_number)
    db.commit()
    return {"id": room.id, "message": "Room created"}


@router.patch("/rooms/{room_id}/status")
async def update_room_status(
    room_id: int,
    body: dict,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("rooms:manage", "reservations:edit")),
):
    room = db.query(Room).filter(Room.id == room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")
    room.status = body.get("status", room.status)
    record_audit(db, actor=emp, action="update_status", module="rooms", entity_type="room", entity_id=room.id, details=f"Status -> {room.status}")
    db.commit()
    return {"message": "Room status updated"}


# ── Guests ────────────────────────────────────────────────────────────────────

class GuestPayload(BaseModel):
    full_name: str
    mobile: str
    email: Optional[str] = None
    id_proof_type: str = ""
    id_proof_number: str = ""
    address: str = ""
    nationality: str = "Indian"
    preferences: str = ""
    vip_status: bool = False
    notes: str = ""


@router.get("/guests")
async def list_guests(
    search: str = "",
    db: Session = Depends(get_db),
    _=Depends(require_permission("reservations:view", "guests:manage")),
):
    q = db.query(Guest)
    if search:
        like = f"%{search}%"
        q = q.filter((Guest.full_name.ilike(like)) | (Guest.mobile.ilike(like)) | (Guest.email.ilike(like)))
    guests = q.order_by(Guest.created_at.desc()).all()
    return [
        {
            "id": g.id,
            "full_name": g.full_name,
            "mobile": g.mobile,
            "email": g.email,
            "id_proof_type": g.id_proof_type,
            "id_proof_number": g.id_proof_number,
            "nationality": g.nationality,
            "preferences": g.preferences,
            "vip_status": g.vip_status,
            "notes": g.notes,
            "total_stays": len(g.reservations),
            "created_at": g.created_at.isoformat() if g.created_at else "",
        }
        for g in guests
    ]


@router.get("/guests/{guest_id}")
async def get_guest_detail(
    guest_id: int,
    db: Session = Depends(get_db),
    _=Depends(require_permission("reservations:view", "guests:manage")),
):
    g = db.query(Guest).filter(Guest.id == guest_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Guest not found")
    return {
        "id": g.id,
        "full_name": g.full_name,
        "mobile": g.mobile,
        "email": g.email,
        "id_proof_type": g.id_proof_type,
        "id_proof_number": g.id_proof_number,
        "address": g.address,
        "nationality": g.nationality,
        "preferences": g.preferences,
        "vip_status": g.vip_status,
        "notes": g.notes,
        "reservations": [
            {
                "id": r.id,
                "booking_code": r.booking_code,
                "room_number": r.room.room_number if r.room else "",
                "check_in_date": r.check_in_date.isoformat(),
                "check_out_date": r.check_out_date.isoformat(),
                "total_amount": r.total_amount,
                "status": r.status,
                "payment_status": r.payment_status,
            }
            for r in g.reservations
        ],
        "messages": [
            {
                "id": m.id,
                "direction": m.direction,
                "body": m.body,
                "delivery_status": m.delivery_status,
                "created_at": m.created_at.isoformat() if m.created_at else "",
            }
            for m in g.whatsapp_messages
        ],
    }


@router.post("/guests")
async def create_guest(
    payload: GuestPayload,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("guests:manage", "reservations:create")),
):
    if db.query(Guest).filter(Guest.mobile == payload.mobile).first():
        raise HTTPException(status_code=400, detail="Guest with this mobile already exists")
    g = Guest(**payload.model_dump())
    db.add(g)
    db.flush()
    record_audit(db, actor=emp, action="create", module="guests", entity_type="guest", entity_id=g.id, details=g.full_name)
    db.commit()
    return {"id": g.id, "message": "Guest profile created"}


@router.patch("/guests/{guest_id}")
async def update_guest(
    guest_id: int,
    payload: GuestPayload,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("guests:manage")),
):
    g = db.query(Guest).filter(Guest.id == guest_id).first()
    if not g:
        raise HTTPException(status_code=404, detail="Guest not found")
    for k, v in payload.model_dump().items():
        setattr(g, k, v)
    record_audit(db, actor=emp, action="update", module="guests", entity_type="guest", entity_id=g.id, details=g.full_name)
    db.commit()
    return {"message": "Guest updated"}


# ── Reservations ──────────────────────────────────────────────────────────────

class ReservationCreate(BaseModel):
    guest_name: str
    mobile: str
    email: Optional[str] = None
    room_id: int
    check_in_date: date
    check_out_date: date
    adults: int = 2
    children: int = 0
    price_per_night: Optional[float] = None
    paid_amount: float = 0.0
    booking_source: str = "direct"
    special_requests: str = ""
    send_whatsapp: bool = True


def _serialize_reservation(r: Reservation) -> dict:
    return {
        "id": r.id,
        "booking_code": r.booking_code,
        "guest_id": r.guest_id,
        "guest_name": r.guest.full_name if r.guest else "",
        "mobile": r.guest.mobile if r.guest else "",
        "room_id": r.room_id,
        "room_number": r.room.room_number if r.room else "",
        "room_category": r.room.category.name if r.room and r.room.category else "",
        "check_in_date": r.check_in_date.isoformat(),
        "check_out_date": r.check_out_date.isoformat(),
        "total_nights": r.total_nights,
        "adults": r.adults,
        "children": r.children,
        "price_per_night": r.price_per_night,
        "total_amount": r.total_amount,
        "paid_amount": r.paid_amount,
        "balance_due": round(max(0.0, r.total_amount - r.paid_amount), 2),
        "payment_status": r.payment_status,
        "status": r.status,
        "booking_source": r.booking_source,
        "special_requests": r.special_requests,
        "created_at": r.created_at.isoformat() if r.created_at else "",
    }


@router.get("/reservations")
async def list_reservations(
    search: str = "",
    status: str = "all",
    payment_status: str = "all",
    db: Session = Depends(get_db),
    _=Depends(require_permission("reservations:view")),
):
    rows = db.query(Reservation).order_by(Reservation.created_at.desc()).all()
    result = []
    for r in rows:
        item = _serialize_reservation(r)
        if status != "all" and item["status"] != status:
            continue
        if payment_status != "all" and item["payment_status"] != payment_status:
            continue
        if search:
            s = search.lower()
            if not (
                s in item["guest_name"].lower()
                or s in item["mobile"].lower()
                or s in item["room_number"].lower()
                or s in item["booking_code"].lower()
            ):
                continue
        result.append(item)
    return result


@router.get("/reservations/export")
async def export_reservations_csv(
    db: Session = Depends(get_db),
    _=Depends(require_permission("reservations:view")),
):
    rows = db.query(Reservation).order_by(Reservation.created_at.desc()).all()
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["Booking Code", "Guest Name", "Mobile", "Room", "Check-In", "Check-Out", "Nights", "Total Amount", "Paid", "Payment Status", "Status", "Source"])
    for r in rows:
        writer.writerow([
            r.booking_code,
            r.guest.full_name if r.guest else "",
            r.guest.mobile if r.guest else "",
            r.room.room_number if r.room else "",
            r.check_in_date.isoformat(),
            r.check_out_date.isoformat(),
            r.total_nights,
            r.total_amount,
            r.paid_amount,
            r.payment_status,
            r.status,
            r.booking_source,
        ])
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=bagheera_reservations.csv"},
    )


@router.post("/reservations")
async def create_reservation(
    payload: ReservationCreate,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("reservations:create")),
):
    room = db.query(Room).filter(Room.id == payload.room_id).first()
    if not room:
        raise HTTPException(status_code=404, detail="Room not found")

    if payload.check_out_date <= payload.check_in_date:
        raise HTTPException(status_code=400, detail="Check-out date must be after check-in date")

    nights = (payload.check_out_date - payload.check_in_date).days
    rate = payload.price_per_night if payload.price_per_night is not None else room.price_per_night
    total_amt = round(rate * nights, 2)

    # Upsert guest by mobile
    guest = db.query(Guest).filter(Guest.mobile == payload.mobile.strip()).first()
    if not guest:
        guest = Guest(full_name=payload.guest_name.strip(), mobile=payload.mobile.strip(), email=payload.email)
        db.add(guest)
        db.flush()

    pay_status = "unpaid"
    if payload.paid_amount >= total_amt and total_amt > 0:
        pay_status = "paid"
    elif payload.paid_amount > 0:
        pay_status = "partial"

    count = db.query(Reservation).count() + 1
    booking_code = f"BC-{1000 + count}"

    res = Reservation(
        booking_code=booking_code,
        guest_id=guest.id,
        room_id=room.id,
        check_in_date=payload.check_in_date,
        check_out_date=payload.check_out_date,
        total_nights=nights,
        adults=payload.adults,
        children=payload.children,
        price_per_night=rate,
        total_amount=total_amt,
        paid_amount=payload.paid_amount,
        payment_status=pay_status,
        status="confirmed",
        booking_source=payload.booking_source,
        special_requests=payload.special_requests,
        created_by_id=emp.id,
    )
    db.add(res)
    db.flush()

    # Add Room Charge to Folio
    db.add(FolioCharge(
        reservation_id=res.id,
        guest_id=guest.id,
        room_number=room.room_number,
        charge_type="room",
        reference_id=str(res.id),
        description=f"Stay {room.room_number} ({nights} nights: {payload.check_in_date} to {payload.check_out_date})",
        amount=total_amt,
        tax_amount=round(total_amt * 0.12, 2),
        payment_status="paid" if pay_status == "paid" else "unpaid",
    ))

    if payload.send_whatsapp and guest.mobile:
        render_and_send_template(
            db,
            template_name="booking_confirmation",
            to_mobile=guest.mobile,
            variables={
                "booking_code": booking_code,
                "room_number": room.room_number,
                "check_in": payload.check_in_date.isoformat(),
                "check_out": payload.check_out_date.isoformat(),
            },
            guest=guest,
            guest_name=guest.full_name,
        )

    record_audit(db, actor=emp, action="create", module="reservations", entity_type="reservation", entity_id=res.id, details=f"{booking_code} for {guest.full_name}")
    db.commit()
    return {"id": res.id, "booking_code": booking_code, "message": "Reservation created"}


@router.patch("/reservations/{res_id}/status")
async def update_reservation_status(
    res_id: int,
    body: dict,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("reservations:edit")),
):
    res = db.query(Reservation).filter(Reservation.id == res_id).first()
    if not res:
        raise HTTPException(status_code=404, detail="Reservation not found")
    new_status = body.get("status")
    if new_status not in ("confirmed", "checked_in", "checked_out", "cancelled"):
        raise HTTPException(status_code=400, detail="Invalid reservation status")

    res.status = new_status
    if res.room:
        if new_status == "checked_in":
            res.room.status = "occupied"
            if res.guest and res.guest.mobile:
                render_and_send_template(
                    db, template_name="checkin_welcome", to_mobile=res.guest.mobile,
                    variables={"room_number": res.room.room_number},
                    guest=res.guest, guest_name=res.guest.full_name,
                )
        elif new_status == "checked_out":
            res.room.status = "cleaning"
        elif new_status == "cancelled":
            res.room.status = "available"

    record_audit(db, actor=emp, action="update_status", module="reservations", entity_type="reservation", entity_id=res.id, details=f"{res.booking_code} -> {new_status}")
    db.commit()
    return {"message": f"Reservation marked as {new_status}"}


@router.delete("/reservations/{res_id}")
async def delete_reservation(
    res_id: int,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("reservations:delete")),
):
    res = db.query(Reservation).filter(Reservation.id == res_id).first()
    if not res:
        raise HTTPException(status_code=404, detail="Reservation not found")
    if res.room and res.status == "checked_in":
        res.room.status = "available"
    record_audit(db, actor=emp, action="delete", module="reservations", entity_type="reservation", entity_id=res.id, details=f"Deleted {res.booking_code}")
    db.delete(res)
    db.commit()
    return {"message": "Reservation deleted"}


# ── Billing & Folios ──────────────────────────────────────────────────────────

@router.get("/billing/folios")
async def list_folios(
    status: str = "unpaid",
    db: Session = Depends(get_db),
    _=Depends(require_permission("billing:manage", "reservations:view")),
):
    charges = db.query(FolioCharge).all()
    folios: dict[str, dict] = {}
    for c in charges:
        if status != "all" and c.payment_status != status:
            continue
        key = c.room_number
        if key not in folios:
            gname = c.reservation.guest.full_name if c.reservation and c.reservation.guest else "Guest"
            folios[key] = {"room_number": key, "guest_name": gname, "total_amount": 0.0, "charge_count": 0}
        folios[key]["total_amount"] = round(folios[key]["total_amount"] + c.amount, 2)
        folios[key]["charge_count"] += 1
    return list(folios.values())


@router.get("/billing/{room_number}")
async def get_room_folio(
    room_number: str,
    status: str = "unpaid",
    db: Session = Depends(get_db),
    _=Depends(require_permission("billing:manage", "reservations:view")),
):
    q = db.query(FolioCharge).filter(FolioCharge.room_number == room_number)
    if status != "all":
        q = q.filter(FolioCharge.payment_status == status)
    charges = q.order_by(FolioCharge.created_at).all()

    total_amount = round(sum(c.amount for c in charges), 2)
    taxes = round(sum(c.tax_amount for c in charges), 2)
    guest_name = ""
    mobile = ""
    res_id = None
    for c in charges:
        if c.reservation and c.reservation.guest:
            guest_name = c.reservation.guest.full_name
            mobile = c.reservation.guest.mobile
            res_id = c.reservation_id
            break

    return {
        "room_number": room_number,
        "guest_name": guest_name or "Walk-In Guest",
        "mobile": mobile,
        "reservation_id": res_id,
        "invoice_number": f"BC-INV-{room_number}",
        "charges": [
            {
                "id": c.id,
                "type": c.charge_type,
                "description": c.description,
                "amount": c.amount,
                "tax_amount": c.tax_amount,
                "payment_status": c.payment_status,
                "date": c.created_at.isoformat() if c.created_at else "",
            }
            for c in charges
        ],
        "total_amount": total_amount,
        "taxes": taxes,
        "grand_total": round(total_amount + taxes, 2),
    }


class ManualChargeCreate(BaseModel):
    room_number: str
    description: str
    amount: float
    charge_type: str = "manual"


@router.post("/billing/manual-charge")
async def add_manual_charge(
    payload: ManualChargeCreate,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("billing:manage")),
):
    res = (
        db.query(Reservation)
        .join(Room)
        .filter(Room.room_number == payload.room_number, Reservation.status.in_(["confirmed", "checked_in"]))
        .first()
    )
    charge = FolioCharge(
        reservation_id=res.id if res else None,
        guest_id=res.guest_id if res else None,
        room_number=payload.room_number,
        charge_type=payload.charge_type,
        description=payload.description,
        amount=payload.amount,
        tax_amount=round(payload.amount * 0.12, 2),
        payment_status="unpaid",
    )
    db.add(charge)
    record_audit(db, actor=emp, action="create", module="billing", entity_type="folio_charge", entity_id=payload.room_number, details=f"{payload.description} ₹{payload.amount}")
    db.commit()
    return {"id": charge.id, "message": "Charge added"}


@router.post("/billing/{room_number}/pay")
async def settle_room_folio(
    room_number: str,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("billing:manage")),
):
    charges = db.query(FolioCharge).filter(FolioCharge.room_number == room_number, FolioCharge.payment_status != "paid").all()
    for c in charges:
        c.payment_status = "paid"
        if c.reservation:
            c.reservation.paid_amount = c.reservation.total_amount
            c.reservation.payment_status = "paid"

    record_audit(db, actor=emp, action="settle_folio", module="billing", entity_type="folio", entity_id=room_number, details=f"Settled {len(charges)} charges")
    db.commit()
    return {"message": "Folio settled successfully"}


# ── Service Requests & Safari Bookings ────────────────────────────────────────

class ServiceRequestCreate(BaseModel):
    room_number: str
    guest_name: str
    category: str = "Housekeeping"
    item: str
    notes: str = ""


@router.get("/service-requests")
async def list_service_requests(
    db: Session = Depends(get_db),
    _=Depends(require_permission("services:manage", "reservations:view")),
):
    return db.query(ServiceRequest).order_by(ServiceRequest.created_at.desc()).all()


@router.post("/service-requests")
async def create_service_request(
    payload: ServiceRequestCreate,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("services:manage")),
):
    sr = ServiceRequest(**payload.model_dump())
    db.add(sr)
    db.commit()
    return {"id": sr.id, "message": "Service request created"}


@router.patch("/service-requests/{req_id}/status")
async def update_service_request(
    req_id: int,
    body: dict,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("services:manage")),
):
    sr = db.query(ServiceRequest).filter(ServiceRequest.id == req_id).first()
    if not sr:
        raise HTTPException(status_code=404, detail="Service request not found")
    sr.status = body.get("status", sr.status)
    db.commit()
    return {"message": "Service request updated"}


@router.get("/safari-activities")
async def list_safari_activities(
    db: Session = Depends(get_db),
    _=Depends(require_permission("services:manage", "reservations:view")),
):
    return db.query(SafariActivity).filter(SafariActivity.is_active == True).all()


class SafariBookingCreate(BaseModel):
    activity_id: Optional[int] = None
    guest_name: str
    mobile: str = ""
    room_number: str = ""
    booking_date: str
    time_slot: str = "Morning (06:00 AM)"
    pax: int = 2
    amount: float
    notes: str = ""


@router.get("/safari-bookings")
async def list_safari_bookings(
    db: Session = Depends(get_db),
    _=Depends(require_permission("services:manage", "reservations:view")),
):
    rows = db.query(SafariBooking).order_by(SafariBooking.created_at.desc()).all()
    return [
        {
            "id": b.id,
            "activity_id": b.activity_id,
            "activity_name": b.activity.name if b.activity else "Jawai Safari",
            "guest_name": b.guest_name,
            "mobile": b.mobile,
            "room_number": b.room_number,
            "booking_date": b.booking_date,
            "time_slot": b.time_slot,
            "pax": b.pax,
            "amount": b.amount,
            "payment_status": b.payment_status,
            "status": b.status,
            "notes": b.notes,
        }
        for b in rows
    ]


@router.post("/safari-bookings")
async def create_safari_booking(
    payload: SafariBookingCreate,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("services:manage")),
):
    sb = SafariBooking(**payload.model_dump())
    db.add(sb)
    db.flush()
    if payload.room_number:
        db.add(FolioCharge(
            room_number=payload.room_number,
            charge_type="safari",
            reference_id=str(sb.id),
            description=f"Safari Excursion ({payload.pax} pax) — {payload.booking_date}",
            amount=payload.amount,
            tax_amount=round(payload.amount * 0.05, 2),
        ))
    record_audit(db, actor=emp, action="create", module="safari", entity_type="safari_booking", entity_id=sb.id, details=f"{payload.guest_name} ({payload.pax} pax)")
    db.commit()
    return {"id": sb.id, "message": "Safari booking created"}


@router.patch("/safari-bookings/{booking_id}/status")
async def update_safari_booking_status(
    booking_id: int,
    body: dict,
    db: Session = Depends(get_db),
    _=Depends(require_permission("services:manage")),
):
    sb = db.query(SafariBooking).filter(SafariBooking.id == booking_id).first()
    if not sb:
        raise HTTPException(status_code=404, detail="Safari booking not found")
    sb.status = body.get("status", sb.status)
    db.commit()
    return {"message": "Safari booking updated"}
