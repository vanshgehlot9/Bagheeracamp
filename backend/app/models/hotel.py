"""
app/models/hotel.py — Rooms, Categories, Guests, Reservations, Folios, Room Service & Safaris
"""
from __future__ import annotations

from datetime import datetime, timezone
from sqlalchemy import (
    Column, Integer, String, Boolean, Float, DateTime, Date, ForeignKey, Text
)
from sqlalchemy.orm import relationship
from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RoomCategory(Base):
    __tablename__ = "room_categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    description = Column(Text, default="")
    base_price = Column(Float, nullable=False, default=0.0)
    max_occupancy = Column(Integer, default=2)
    amenities = Column(Text, default="")

    rooms = relationship("Room", back_populates="category")


class Room(Base):
    __tablename__ = "rooms"

    id = Column(Integer, primary_key=True, index=True)
    room_number = Column(String(30), unique=True, nullable=False, index=True)
    category_id = Column(Integer, ForeignKey("room_categories.id"), nullable=False)
    floor_or_zone = Column(String(50), default="Camp Ground")
    status = Column(String(30), default="available")  # available | occupied | maintenance | cleaning
    price_per_night = Column(Float, nullable=False, default=0.0)
    notes = Column(Text, default="")
    is_active = Column(Boolean, default=True)

    category = relationship("RoomCategory", back_populates="rooms", lazy="selectin")
    reservations = relationship("Reservation", back_populates="room")


class Guest(Base):
    __tablename__ = "guests"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(120), nullable=False, index=True)
    mobile = Column(String(24), unique=True, nullable=False, index=True)
    email = Column(String(120), nullable=True)
    id_proof_type = Column(String(50), default="")
    id_proof_number = Column(String(80), default="")
    address = Column(Text, default="")
    nationality = Column(String(60), default="Indian")
    preferences = Column(Text, default="")
    vip_status = Column(Boolean, default=False)
    notes = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    reservations = relationship("Reservation", back_populates="guest")
    whatsapp_messages = relationship("WhatsAppMessage", back_populates="guest")


class Reservation(Base):
    __tablename__ = "reservations"

    id = Column(Integer, primary_key=True, index=True)
    booking_code = Column(String(30), unique=True, nullable=False, index=True)
    guest_id = Column(Integer, ForeignKey("guests.id"), nullable=False)
    room_id = Column(Integer, ForeignKey("rooms.id"), nullable=False)
    check_in_date = Column(Date, nullable=False)
    check_out_date = Column(Date, nullable=False)
    total_nights = Column(Integer, nullable=False, default=1)
    adults = Column(Integer, default=2)
    children = Column(Integer, default=0)
    price_per_night = Column(Float, nullable=False, default=0.0)
    total_amount = Column(Float, nullable=False, default=0.0)
    paid_amount = Column(Float, nullable=False, default=0.0)
    payment_status = Column(String(20), default="unpaid")  # unpaid | partial | paid
    status = Column(String(20), default="confirmed")       # confirmed | checked_in | checked_out | cancelled
    booking_source = Column(String(30), default="direct")  # direct | website | whatsapp | ota | agent
    special_requests = Column(Text, default="")
    created_by_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    guest = relationship("Guest", back_populates="reservations", lazy="selectin")
    room = relationship("Room", back_populates="reservations", lazy="selectin")
    folio_charges = relationship("FolioCharge", back_populates="reservation")


class FolioCharge(Base):
    __tablename__ = "folio_charges"

    id = Column(Integer, primary_key=True, index=True)
    reservation_id = Column(Integer, ForeignKey("reservations.id", ondelete="CASCADE"), nullable=True)
    guest_id = Column(Integer, ForeignKey("guests.id"), nullable=True)
    room_number = Column(String(60), nullable=False, index=True)
    charge_type = Column(String(30), nullable=False)  # room | food | service | safari | manual
    reference_id = Column(String(64), nullable=True)
    description = Column(String(255), nullable=False)
    amount = Column(Float, nullable=False, default=0.0)
    tax_amount = Column(Float, nullable=False, default=0.0)
    payment_status = Column(String(20), default="unpaid")  # unpaid | paid
    created_at = Column(DateTime(timezone=True), default=utcnow)

    reservation = relationship("Reservation", back_populates="folio_charges")


class ServiceRequest(Base):
    __tablename__ = "service_requests"

    id = Column(Integer, primary_key=True, index=True)
    reservation_id = Column(Integer, ForeignKey("reservations.id"), nullable=True)
    guest_id = Column(Integer, ForeignKey("guests.id"), nullable=True)
    room_number = Column(String(40), nullable=False)
    guest_name = Column(String(120), nullable=False)
    category = Column(String(60), default="Housekeeping")
    item = Column(String(255), nullable=False)
    notes = Column(Text, default="")
    status = Column(String(30), default="pending")  # pending | in_progress | completed | cancelled
    assigned_to_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)


class SafariActivity(Base):
    __tablename__ = "safari_activities"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False)
    category = Column(String(60), default="Leopard Safari")
    description = Column(Text, default="")
    price_per_person = Column(Float, nullable=False, default=0.0)
    duration = Column(String(60), default="3 Hours")
    is_active = Column(Boolean, default=True)


class SafariBooking(Base):
    __tablename__ = "safari_bookings"

    id = Column(Integer, primary_key=True, index=True)
    reservation_id = Column(Integer, ForeignKey("reservations.id"), nullable=True)
    guest_id = Column(Integer, ForeignKey("guests.id"), nullable=True)
    activity_id = Column(Integer, ForeignKey("safari_activities.id"), nullable=True)
    guest_name = Column(String(120), nullable=False)
    mobile = Column(String(24), default="")
    room_number = Column(String(40), default="")
    booking_date = Column(String(20), nullable=False)
    time_slot = Column(String(40), default="Morning (06:00 AM)")
    pax = Column(Integer, default=2)
    amount = Column(Float, nullable=False, default=0.0)
    payment_status = Column(String(20), default="unpaid")
    status = Column(String(30), default="confirmed")  # pending | confirmed | completed | cancelled
    notes = Column(Text, default="")
    created_at = Column(DateTime(timezone=True), default=utcnow)

    activity = relationship("SafariActivity", lazy="selectin")
