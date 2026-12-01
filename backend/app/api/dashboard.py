"""
app/api/dashboard.py — Dynamic Database-Backed Dashboard Analytics
"""
from __future__ import annotations

from datetime import date, timedelta
from fastapi import APIRouter, Depends
from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.auth import require_permission
from app.db.database import get_db
from app.models import (
    Room, Reservation, FolioCharge, FoodOrder, ServiceRequest,
    SafariBooking, Ingredient, LedgerEntry, Department, AuditLog,
)

router = APIRouter(prefix="/api/admin/dashboard", tags=["dashboard"])


@router.get("/overview")
async def get_dashboard_overview(
    db: Session = Depends(get_db),
    _=Depends(require_permission("dashboard:view")),
):
    today = date.today()

    # Rooms & Occupancy
    rooms = db.query(Room).filter(Room.is_active == True).all()
    total_rooms = len(rooms)
    occupied_rooms = sum(1 for r in rooms if r.status == "occupied")
    available_rooms = sum(1 for r in rooms if r.status == "available")
    occupancy_rate = round((occupied_rooms / total_rooms) * 100, 1) if total_rooms else 0.0

    # Reservations
    all_res = db.query(Reservation).all()
    total_bookings = len(all_res)
    todays_checkins = sum(1 for r in all_res if r.check_in_date == today and r.status in ("confirmed", "checked_in"))
    todays_checkouts = sum(1 for r in all_res if r.check_out_date == today and r.status in ("checked_in", "checked_out"))
    upcoming_reservations = sum(1 for r in all_res if r.check_in_date > today and r.status == "confirmed")

    # Revenue & Pending Payments (from Reservations, Food Orders, Safari, Folio Charges)
    res_revenue = sum(r.total_amount for r in all_res if r.status != "cancelled")
    food_orders = db.query(FoodOrder).filter(FoodOrder.status != "cancelled").all()
    food_revenue = sum(o.total_price for o in food_orders)
    safari_bookings = db.query(SafariBooking).filter(SafariBooking.status != "cancelled").all()
    safari_revenue = sum(s.amount for s in safari_bookings)

    # Pending payments across folios & reservations
    pending_res = sum(max(0.0, r.total_amount - r.paid_amount) for r in all_res if r.status != "cancelled" and r.payment_status != "paid")
    pending_food = sum(o.total_price for o in food_orders if o.payment_status != "paid" and not o.reservation_id)
    pending_payments = round(pending_res + pending_food, 2)

    total_revenue = round(res_revenue + food_revenue + safari_revenue, 2)

    # Expenses Overview & Department Summary (only approved ledger entries)
    approved_entries = db.query(LedgerEntry).filter(LedgerEntry.approval_status == "approved").all()
    total_expenses = round(sum(e.amount for e in approved_entries if e.debit_credit == "debit"), 2)
    ledger_income = round(sum(e.amount for e in approved_entries if e.debit_credit == "credit"), 2)
    pending_approvals = db.query(LedgerEntry).filter(LedgerEntry.approval_status == "pending").count()

    departments = db.query(Department).filter(Department.is_active == True).all()
    dept_summary = []
    for d in departments:
        d_exp = sum(e.amount for e in approved_entries if e.department_id == d.id and e.debit_credit == "debit")
        d_inc = sum(e.amount for e in approved_entries if e.department_id == d.id and e.debit_credit == "credit")
        dept_summary.append({
            "id": d.id,
            "name": d.name,
            "code": d.code,
            "expenses": round(d_exp, 2),
            "income": round(d_inc, 2),
            "balance": round(d.current_balance, 2),
        })

    # Inventory Alerts (low stock or expiring within 7 days)
    ingredients = db.query(Ingredient).filter(Ingredient.is_active == True).all()
    low_stock_items = [
        {
            "id": i.id,
            "name": i.name,
            "current_stock": i.current_stock,
            "minimum_stock": i.minimum_stock,
            "unit": i.unit.symbol if i.unit else "",
        }
        for i in ingredients
        if i.current_stock <= i.minimum_stock
    ]
    expiring_soon = [
        {
            "id": i.id,
            "name": i.name,
            "expiry_date": i.expiry_date.isoformat(),
            "current_stock": i.current_stock,
            "unit": i.unit.symbol if i.unit else "",
        }
        for i in ingredients
        if i.expiry_date and i.expiry_date <= today + timedelta(days=7)
    ]
    total_stock_value = round(sum(i.current_stock * i.cost_per_unit for i in ingredients), 2)

    # Monthly Analytics (last 6 months from reservations + approved expenses)
    monthly_series = []
    for m_offset in range(5, -1, -1):
        # Compute year/month
        y = today.year
        m = today.month - m_offset
        while m <= 0:
            m += 12
            y -= 1
        label = date(y, m, 1).strftime("%b %Y")
        m_rev = sum(
            r.total_amount for r in all_res
            if r.status != "cancelled" and r.check_in_date.year == y and r.check_in_date.month == m
        ) + sum(
            o.total_price for o in food_orders
            if o.created_at and o.created_at.year == y and o.created_at.month == m
        )
        m_exp = sum(
            e.amount for e in approved_entries
            if e.debit_credit == "debit" and e.transaction_date.year == y and e.transaction_date.month == m
        )
        monthly_series.append({
            "month": label,
            "revenue": round(m_rev, 2),
            "expenses": round(m_exp, 2),
        })

    # Recent Activities
    recent_logs = (
        db.query(AuditLog)
        .order_by(AuditLog.created_at.desc())
        .limit(15)
        .all()
    )
    recent_activities = [
        {
            "id": log.id,
            "actor": log.actor_username,
            "action": log.action,
            "module": log.module,
            "details": log.details,
            "created_at": log.created_at.isoformat() if log.created_at else "",
        }
        for log in recent_logs
    ]

    pending_service = db.query(ServiceRequest).filter(ServiceRequest.status == "pending").count()

    return {
        "kpis": {
            "total_bookings": total_bookings,
            "todays_checkins": todays_checkins,
            "todays_checkouts": todays_checkouts,
            "upcoming_reservations": upcoming_reservations,
            "total_rooms": total_rooms,
            "occupied_rooms": occupied_rooms,
            "available_rooms": available_rooms,
            "occupancy_rate": occupancy_rate,
            "total_revenue": total_revenue,
            "food_revenue": round(food_revenue, 2),
            "safari_revenue": round(safari_revenue, 2),
            "pending_payments": pending_payments,
            "total_expenses": total_expenses,
            "ledger_income": ledger_income,
            "pending_approvals": pending_approvals,
            "total_stock_value": total_stock_value,
            "low_stock_count": len(low_stock_items),
            "pending_service_requests": pending_service,
        },
        "department_summary": dept_summary,
        "inventory_alerts": {
            "low_stock": low_stock_items,
            "expiring_soon": expiring_soon,
        },
        "monthly_analytics": monthly_series,
        "recent_activities": recent_activities,
    }
