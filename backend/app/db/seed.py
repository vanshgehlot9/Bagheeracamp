"""
app/db/seed.py — Idempotent database seeding for Bagheera's Camp ERP
Safe to run multiple times without creating duplicate records.
"""
from __future__ import annotations

import logging
from datetime import date, timedelta
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.db.database import SessionLocal, engine, Base
from app.models import (
    Role, Permission, Department, Employee,
    RoomCategory, Room, SafariActivity,
    InventoryCategory, IngredientUnit, Ingredient,
    MenuItem, Recipe, RecipeIngredient, InventoryTransaction,
    ExpenseCategory, PaymentMethod,
    WhatsAppConfig, WhatsAppTemplate,
)

logger = logging.getLogger(__name__)

PERMISSIONS = [
    # Dashboard
    ("dashboard:view", "dashboard", "View main ERP dashboard"),
    # Reservations & Rooms & Guests
    ("reservations:view", "reservations", "View reservations and rooms"),
    ("reservations:create", "reservations", "Create reservations and guests"),
    ("reservations:edit", "reservations", "Update reservations, check-in, check-out"),
    ("reservations:delete", "reservations", "Cancel or delete reservations"),
    ("billing:manage", "billing", "Manage guest folios, charges, and payments"),
    ("guests:manage", "guests", "Create and edit guest profiles"),
    ("rooms:manage", "rooms", "Manage room categories and rooms"),
    ("services:manage", "services", "Manage room service and safari bookings"),
    # Kitchen, Menu & Recipes
    ("menu:view", "kitchen", "View food menu and recipes"),
    ("menu:manage", "kitchen", "Create, edit, and delete menu items"),
    ("recipes:manage", "kitchen", "Create and update dish recipes"),
    ("kitchen:view", "kitchen", "View kitchen food orders"),
    ("kitchen:order", "kitchen", "Create and confirm food orders (triggers stock deduction)"),
    # Inventory
    ("inventory:view", "inventory", "View grocery stock and transactions"),
    ("inventory:manage", "inventory", "Manage ingredients, stock adjustments, and wastage"),
    ("inventory:allow_negative", "inventory", "Allow negative stock override"),
    # Suppliers & Purchases
    ("suppliers:view", "suppliers", "View suppliers and purchase orders"),
    ("suppliers:manage", "suppliers", "Create and manage suppliers and purchase orders"),
    ("purchases:approve", "suppliers", "Approve purchase orders"),
    # Department Ledger & Finance
    ("ledger:view_dept", "ledger", "View own department ledger"),
    ("ledger:view_all", "ledger", "View all departments, cashbook, bankbook, and financial reports"),
    ("ledger:create", "ledger", "Create departmental expense/income entries"),
    ("ledger:approve", "ledger", "Approve or reject departmental ledger entries"),
    # WhatsApp
    ("whatsapp:view", "whatsapp", "View WhatsApp conversations and templates"),
    ("whatsapp:manage", "whatsapp", "Send messages, edit templates, and configure WhatsApp API"),
    # Employees & Roles & Audit
    ("employees:view", "rbac", "View employees and departments"),
    ("employees:manage", "rbac", "Manage employees, roles, permissions, and departments"),
    ("audit:view", "audit", "View system audit logs"),
]

ROLE_DEFINITIONS = {
    "SUPER_ADMIN": {
        "display_name": "Super Admin",
        "description": "Full unrestricted access across all Bagheera's Camp ERP modules.",
        "perms": [p[0] for p in PERMISSIONS],
    },
    "GENERAL_MANAGER": {
        "display_name": "General Manager",
        "description": "Oversees operations, approvals, inventory, reservations, and financials.",
        "perms": [
            "dashboard:view", "reservations:view", "reservations:create", "reservations:edit",
            "billing:manage", "guests:manage", "rooms:manage", "services:manage",
            "menu:view", "menu:manage", "recipes:manage", "kitchen:view", "kitchen:order",
            "inventory:view", "inventory:manage", "suppliers:view", "suppliers:manage", "purchases:approve",
            "ledger:view_all", "ledger:create", "ledger:approve",
            "whatsapp:view", "whatsapp:manage", "employees:view", "audit:view",
        ],
    },
    "DEPARTMENT_MANAGER": {
        "display_name": "Department Manager",
        "description": "Manages departmental operations and approves permitted departmental entries.",
        "perms": [
            "dashboard:view", "reservations:view", "services:manage",
            "menu:view", "kitchen:view", "kitchen:order",
            "inventory:view", "suppliers:view", "suppliers:manage",
            "ledger:view_dept", "ledger:create", "ledger:approve",
            "whatsapp:view", "employees:view",
        ],
    },
    "ACCOUNTANT": {
        "display_name": "Accountant",
        "description": "Full financial ledger, cashbook, bankbook, vendor payables, and approval access.",
        "perms": [
            "dashboard:view", "reservations:view", "billing:manage",
            "inventory:view", "suppliers:view", "suppliers:manage", "purchases:approve",
            "ledger:view_all", "ledger:create", "ledger:approve", "audit:view",
        ],
    },
    "FRONT_OFFICE": {
        "display_name": "Front Office Staff",
        "description": "Handles reservations, check-in/out, guest profiles, folios, and WhatsApp.",
        "perms": [
            "dashboard:view", "reservations:view", "reservations:create", "reservations:edit",
            "billing:manage", "guests:manage", "services:manage",
            "menu:view", "kitchen:view", "kitchen:order",
            "whatsapp:view", "whatsapp:manage", "ledger:view_dept", "ledger:create",
        ],
    },
    "KITCHEN_STAFF": {
        "display_name": "Kitchen Staff",
        "description": "Views recipes, manages kitchen orders, and triggers automated stock consumption.",
        "perms": [
            "dashboard:view", "menu:view", "recipes:manage", "kitchen:view", "kitchen:order",
            "inventory:view", "ledger:view_dept", "ledger:create",
        ],
    },
    "INVENTORY_MANAGER": {
        "display_name": "Inventory Manager",
        "description": "Manages grocery stock, suppliers, purchases, and wastage/adjustments.",
        "perms": [
            "dashboard:view", "menu:view", "recipes:manage",
            "inventory:view", "inventory:manage", "suppliers:view", "suppliers:manage",
            "ledger:view_dept", "ledger:create",
        ],
    },
    "HOUSEKEEPING": {
        "display_name": "Housekeeping Staff",
        "description": "Handles room readiness, room service requests, and housekeeping expenses.",
        "perms": [
            "dashboard:view", "reservations:view", "services:manage",
            "ledger:view_dept", "ledger:create",
        ],
    },
}

DEPARTMENTS = [
    ("Kitchen & Restaurant", "KITCHEN", "Camp dining, kitchen operations, and culinary supplies", 0.0),
    ("Housekeeping", "HK", "Tent & suite housekeeping, laundry, and amenities", 0.0),
    ("Front Office", "FO", "Guest reception, reservations, and concierge", 0.0),
    ("Maintenance", "MAINT", "Property engineering, solar, water, and camp upkeep", 0.0),
    ("Administration", "ADMIN", "General administration, licensing, and utilities", 0.0),
    ("Safari & Activities", "SAFARI", "Leopard safaris, bush dining, and cultural excursions", 0.0),
    ("Transport", "TRANS", "Gypsy fleet, airport transfers, and fuel", 0.0),
    ("Marketing", "MKT", "Digital marketing, OTA commissions, and promotions", 0.0),
    ("Other Departments", "OTHER", "Miscellaneous operational departments", 0.0),
]


def seed_database(db: Session) -> None:
    # 1. Permissions
    perm_map: dict[str, Permission] = {}
    for code, module, desc in PERMISSIONS:
        perm = db.query(Permission).filter(Permission.code == code).first()
        if not perm:
            perm = Permission(code=code, module=module, description=desc)
            db.add(perm)
            db.flush()
        perm_map[code] = perm

    # 2. Roles
    role_map: dict[str, Role] = {}
    for role_name, cfg in ROLE_DEFINITIONS.items():
        role = db.query(Role).filter(Role.name == role_name).first()
        if not role:
            role = Role(
                name=role_name,
                display_name=cfg["display_name"],
                description=cfg["description"],
                is_system=True,
            )
            db.add(role)
            db.flush()
        role.permissions = [perm_map[c] for c in cfg["perms"] if c in perm_map]
        role_map[role_name] = role

    # 3. Departments
    dept_map: dict[str, Department] = {}
    for name, code, desc, ob in DEPARTMENTS:
        dept = db.query(Department).filter(Department.code == code).first()
        if not dept:
            dept = Department(
                name=name, code=code, description=desc,
                opening_balance=ob, current_balance=ob,
            )
            db.add(dept)
            db.flush()
        dept_map[code] = dept

    # 4. Bootstrap Super Admin (additional Accountant, Kitchen, and Staff accounts are created in Admin > Staff, Roles & Audit)
    if not db.query(Employee).filter(Employee.username == "admin").first():
        db.add(Employee(
            username="admin",
            full_name="Bagheera Camp Admin",
            email="admin@bagheerascamp.com",
            mobile="9829011001",
            hashed_password=hash_password("Admin@123"),
            role_id=role_map["SUPER_ADMIN"].id,
            department_id=dept_map["ADMIN"].id,
            designation="Super Admin",
            is_active=True,
            receive_whatsapp_alerts=True,
        ))

    # 5. Room Categories (structural defaults only; rooms are added by admin)
    room_cats = [
        ("Luxury Tent", "Luxury canvas tent", 0.0, 2, ""),
        ("Heritage Cottage", "Stone cottage accommodation", 0.0, 2, ""),
        ("Safari Villa", "Private villa accommodation", 0.0, 4, ""),
        ("Deluxe Room", "Standard deluxe room", 0.0, 2, ""),
    ]
    for name, desc, price, occ, amen in room_cats:
        if not db.query(RoomCategory).filter(RoomCategory.name == name).first():
            db.add(RoomCategory(name=name, description=desc, base_price=price, max_occupancy=occ, amenities=amen))

    # 6. Inventory Categories & Units (structural only; ingredients & recipes are added by staff)
    inv_cats = [
        ("Dairy & Paneer", "Milk, paneer, butter, ghee, curd"),
        ("Fresh Vegetables", "Onions, tomatoes, potatoes, leafy greens"),
        ("Oils & Fats", "Mustard oil, refined oil, olive oil"),
        ("Spices & Condiments", "Whole spices, masalas, salt, sugar"),
        ("Grains & Flours", "Basmati rice, wheat flour, lentils"),
        ("Beverages & Tea", "Tea leaves, coffee beans, juices"),
        ("Meat & Poultry", "Chicken, mutton, eggs"),
    ]
    for name, desc in inv_cats:
        if not db.query(InventoryCategory).filter(InventoryCategory.name == name).first():
            db.add(InventoryCategory(name=name, description=desc))

    units = [
        ("Kilogram", "kg", "g", 1000.0),
        ("Gram", "g", "g", 1.0),
        ("Litre", "litre", "ml", 1000.0),
        ("Millilitre", "ml", "ml", 1.0),
        ("Pieces", "pieces", "pieces", 1.0),
    ]
    for name, sym, base, conv in units:
        if not db.query(IngredientUnit).filter(IngredientUnit.symbol == sym).first():
            db.add(IngredientUnit(name=name, symbol=sym, base_unit=base, conversion_to_base=conv))

    # 10. Expense Categories & Payment Methods
    exp_cats = [
        ("Grocery & Provisions", "EXP-GROC", "Kitchen groceries, dairy, vegetables, spices"),
        ("Fuel & Transport", "EXP-FUEL", "Safari gypsy diesel, guest transfer fuel"),
        ("Utilities & Solar", "EXP-UTIL", "Electricity, water, solar maintenance"),
        ("Repairs & Maintenance", "EXP-MAINT", "Plumbing, carpentry, tent repairs"),
        ("Staff Welfare & Salaries", "EXP-STAFF", "Staff meals, uniforms, allowances"),
        ("Housekeeping Supplies", "EXP-HK", "Linen, toiletries, cleaning agents"),
        ("Marketing & Commissions", "EXP-MKT", "OTA fees, travel agent commissions"),
        ("Miscellaneous", "EXP-MISC", "General camp expenses"),
    ]
    for name, code, desc in exp_cats:
        if not db.query(ExpenseCategory).filter(ExpenseCategory.code == code).first():
            db.add(ExpenseCategory(name=name, code=code, description=desc))

    pay_methods = [
        ("Cash", "cash", 0.0),
        ("HDFC Bank - Camp Account", "bank", 0.0),
        ("Camp UPI", "upi", 0.0),
        ("Corporate Card", "card", 0.0),
        ("Supplier Credit (Payable)", "credit", 0.0),
    ]
    for name, atype, ob in pay_methods:
        if not db.query(PaymentMethod).filter(PaymentMethod.name == name).first():
            db.add(PaymentMethod(name=name, account_type=atype, opening_balance=ob, current_balance=ob))

    # 11. WhatsApp Independent Config & Templates
    if not db.query(WhatsAppConfig).first():
        db.add(WhatsAppConfig(
            business_name="Bagheera's Camp — Jawai",
            phone_number_id="",
            waba_id="",
            verify_token="bagheera_verify_token_2026",
            is_active=True,
            auto_reply_enabled=True,
            booking_confirmation_enabled=True,
            checkin_reminder_enabled=True,
            payment_reminder_enabled=True,
        ))

    templates = [
        ("booking_confirmation", "booking_confirmation", "Warm greetings from Bagheera's Camp, Jawai! Your reservation ({{booking_code}}) for {{room_number}} from {{check_in}} to {{check_out}} is confirmed. We look forward to hosting you in leopard country."),
        ("checkin_welcome", "checkin", "Welcome to Bagheera's Camp, Jawai! You are checked into {{room_number}}. Reply 'MENU' for in-camp dining, 'SAFARI' for Jawai Leopard Safari, or 'HELP' for camp concierge."),
        ("checkout_thankyou", "checkout", "Thank you for staying at Bagheera's Camp, Jawai! Your folio invoice {{invoice_number}} has been settled. Wishing you safe travels!"),
        ("payment_reminder", "payment_reminder", "Gentle reminder from Bagheera's Camp: Your pending folio balance for {{room_number}} is ₹{{amount}}. Please contact Front Office for settlement."),
    ]
    for name, cat, body in templates:
        if not db.query(WhatsAppTemplate).filter(WhatsAppTemplate.name == name).first():
            db.add(WhatsAppTemplate(name=name, category=cat, body_text=body))

    db.commit()
    logger.info("Bagheera's Camp ERP database seeded successfully.")


if __name__ == "__main__":
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
        print("Database seeded successfully!")
    finally:
        db.close()
