"""
app/models/finance.py — Suppliers, Purchases, Expense Categories, Payment Methods & Double-Entry Department Ledger
"""
from __future__ import annotations

from datetime import datetime, timezone, date
from sqlalchemy import (
    Column, Integer, String, Boolean, Float, DateTime, Date, ForeignKey, Text
)
from sqlalchemy.orm import relationship
from app.db.database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Supplier(Base):
    __tablename__ = "suppliers"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), unique=True, nullable=False, index=True)
    category = Column(String(60), default="grocery")  # grocery | maintenance | housekeeping | general
    contact_person = Column(String(120), default="")
    mobile = Column(String(24), nullable=False)
    email = Column(String(120), default="")
    address = Column(Text, default="")
    gst_number = Column(String(30), default="")
    opening_balance = Column(Float, default=0.0)
    current_payable = Column(Float, default=0.0)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    purchase_orders = relationship("PurchaseOrder", back_populates="supplier")
    ledger_entries = relationship("LedgerEntry", back_populates="supplier")


class PurchaseOrder(Base):
    __tablename__ = "purchase_orders"

    id = Column(Integer, primary_key=True, index=True)
    po_number = Column(String(40), unique=True, nullable=False, index=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False)
    invoice_number = Column(String(80), default="")
    purchase_date = Column(Date, default=date.today, nullable=False)
    total_amount = Column(Float, default=0.0, nullable=False)
    paid_amount = Column(Float, default=0.0, nullable=False)
    payment_status = Column(String(20), default="unpaid")       # unpaid | partial | paid
    approval_status = Column(String(20), default="pending")     # pending | approved | rejected
    approved_by_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    bill_file_url = Column(String(255), default="")
    notes = Column(Text, default="")
    inventory_posted = Column(Boolean, default=False, nullable=False)
    ledger_posted = Column(Boolean, default=False, nullable=False)
    created_by_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    supplier = relationship("Supplier", back_populates="purchase_orders", lazy="selectin")
    department = relationship("Department", back_populates="purchase_orders", lazy="selectin")
    items = relationship("PurchaseOrderItem", back_populates="purchase_order", cascade="all, delete-orphan", lazy="selectin")


class PurchaseOrderItem(Base):
    __tablename__ = "purchase_order_items"

    id = Column(Integer, primary_key=True, index=True)
    purchase_order_id = Column(Integer, ForeignKey("purchase_orders.id", ondelete="CASCADE"), nullable=False)
    ingredient_id = Column(Integer, ForeignKey("ingredients.id"), nullable=True)
    item_name = Column(String(150), nullable=False)
    quantity = Column(Float, nullable=False)
    unit_id = Column(Integer, ForeignKey("ingredient_units.id"), nullable=True)
    unit_price = Column(Float, nullable=False)
    total_price = Column(Float, nullable=False)
    expiry_date = Column(Date, nullable=True)

    purchase_order = relationship("PurchaseOrder", back_populates="items")
    ingredient = relationship("Ingredient", lazy="selectin")
    unit = relationship("IngredientUnit", lazy="selectin")


class ExpenseCategory(Base):
    __tablename__ = "expense_categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(100), unique=True, nullable=False)
    code = Column(String(30), unique=True, nullable=False)
    description = Column(Text, default="")


class PaymentMethod(Base):
    __tablename__ = "payment_methods"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(80), unique=True, nullable=False)   # Cash, HDFC Bank, UPI, Corporate Card, Supplier Credit
    account_type = Column(String(30), nullable=False)        # cash | bank | upi | card | credit
    opening_balance = Column(Float, default=0.0, nullable=False)
    current_balance = Column(Float, default=0.0, nullable=False)
    is_active = Column(Boolean, default=True)


class LedgerEntry(Base):
    __tablename__ = "ledger_entries"

    id = Column(Integer, primary_key=True, index=True)
    entry_number = Column(String(40), unique=True, nullable=False, index=True)
    transaction_date = Column(Date, nullable=False, default=date.today, index=True)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=False, index=True)
    entry_type = Column(String(40), nullable=False)          # expense | purchase | supplier_payment | petty_cash | cash_tx | bank_tx | advance | reimbursement | income
    debit_credit = Column(String(10), nullable=False)        # debit | credit
    category_id = Column(Integer, ForeignKey("expense_categories.id"), nullable=True)
    payment_method_id = Column(Integer, ForeignKey("payment_methods.id"), nullable=True)
    supplier_id = Column(Integer, ForeignKey("suppliers.id"), nullable=True)
    description = Column(String(255), nullable=False)
    amount = Column(Float, nullable=False)
    running_balance = Column(Float, default=0.0)
    invoice_number = Column(String(80), default="")
    bill_file_url = Column(String(255), default="")
    approval_status = Column(String(20), default="pending")  # pending | approved | rejected
    approved_by_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    approved_at = Column(DateTime(timezone=True), nullable=True)
    rejection_reason = Column(Text, default="")
    reference_type = Column(String(40), nullable=True)
    reference_id = Column(String(64), nullable=True)
    notes = Column(Text, default="")
    created_by_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    department = relationship("Department", back_populates="ledger_entries", lazy="selectin")
    category = relationship("ExpenseCategory", lazy="selectin")
    payment_method = relationship("PaymentMethod", lazy="selectin")
    supplier = relationship("Supplier", back_populates="ledger_entries", lazy="selectin")
    journal_lines = relationship("AccountingJournalLine", back_populates="ledger_entry", cascade="all, delete-orphan", lazy="selectin")


class AccountingJournalLine(Base):
    __tablename__ = "accounting_journal_lines"

    id = Column(Integer, primary_key=True, index=True)
    ledger_entry_id = Column(Integer, ForeignKey("ledger_entries.id", ondelete="CASCADE"), nullable=False)
    account_code = Column(String(30), nullable=False)
    account_name = Column(String(120), nullable=False)
    debit = Column(Float, default=0.0, nullable=False)
    credit = Column(Float, default=0.0, nullable=False)
    department_id = Column(Integer, ForeignKey("departments.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    ledger_entry = relationship("LedgerEntry", back_populates="journal_lines")
