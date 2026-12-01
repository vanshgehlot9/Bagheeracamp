"""
tests/test_erp_core.py — End-to-end backend tests for Bagheera's Camp ERP
Tests: Auth & RBAC, Recipe-Based Stock Deduction & Reversal, Double-Entry Ledger, PO Approval, Reservations.
"""
from __future__ import annotations

import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["DATABASE_URL"] = "sqlite:///./test_bagheera_erp.db"
os.environ["FIREBASE_SERVICE_ACCOUNT_PATH"] = ""
os.environ["FIREBASE_SERVICE_ACCOUNT_JSON"] = ""

from app.db.database import Base, get_db
from app.db.seed import seed_database
from app.main import app
from app.models import Ingredient, AccountingJournalLine, InventoryTransaction

TEST_DB_URL = "sqlite:///./test_bagheera_erp.db"
engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="module", autouse=True)
def setup_test_db():
    if os.path.exists("./test_bagheera_erp.db"):
        os.remove("./test_bagheera_erp.db")
    Base.metadata.create_all(bind=engine)
    db = TestingSessionLocal()
    seed_database(db)
    db.close()
    yield
    if os.path.exists("./test_bagheera_erp.db"):
        os.remove("./test_bagheera_erp.db")


client = TestClient(app)


def login_as(username: str, password: str) -> dict:
    resp = client.post("/api/auth/login", data={"username": username, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _ensure_role_users():
    admin_hdr = login_as("admin", "Admin@123")
    roles = client.get("/api/admin/roles", headers=admin_hdr).json()["roles"]
    role_by_name = {r["name"]: r["id"] for r in roles}
    emps = client.get("/api/admin/employees", headers=admin_hdr).json()
    existing = {e["username"] for e in emps}
    if "kitchen" not in existing:
        r = client.post(
            "/api/admin/employees",
            headers=admin_hdr,
            json={
                "username": "kitchen",
                "full_name": "Chef Test",
                "mobile": "9829011005",
                "password": "Kitchen@123",
                "role_id": role_by_name["KITCHEN_STAFF"],
            },
        )
        assert r.status_code == 200, r.text
    if "accountant" not in existing:
        r = client.post(
            "/api/admin/employees",
            headers=admin_hdr,
            json={
                "username": "accountant",
                "full_name": "Accounts Test",
                "mobile": "9829011003",
                "password": "Accounts@123",
                "role_id": role_by_name["ACCOUNTANT"],
            },
        )
        assert r.status_code == 200, r.text


def test_rbac_enforcement():
    _ensure_role_users()
    kitchen_hdr = login_as("kitchen", "Kitchen@123")
    admin_hdr = login_as("admin", "Admin@123")

    # Kitchen staff should be blocked from approving ledger entries
    resp = client.post("/api/admin/ledger/1/approve", headers=kitchen_hdr)
    assert resp.status_code == 403

    # Kitchen staff can view menu & recipes
    resp = client.get("/api/admin/menu", headers=kitchen_hdr)
    assert resp.status_code == 200
    assert isinstance(resp.json(), list)

    # Admin can access dashboard overview
    resp = client.get("/api/admin/dashboard/overview", headers=admin_hdr)
    assert resp.status_code == 200
    assert resp.json()["kpis"]["total_rooms"] == 0


def test_paneer_ki_sabji_auto_deduction_and_reversal():
    admin_hdr = login_as("admin", "Admin@123")
    kitchen_hdr = login_as("kitchen", "Kitchen@123")

    # Seed real test ingredients & Paneer Ki Sabji recipe via API
    inv_meta = client.get("/api/admin/inventory/meta", headers=admin_hdr).json()
    cat_id = inv_meta["categories"][0]["id"]
    units = {u["symbol"]: u["id"] for u in inv_meta["units"]}

    for name, u_sym, stock in [
        ("Paneer", "g", 5000.0),
        ("Onion", "g", 15000.0),
        ("Tomato", "g", 12000.0),
        ("Oil", "ml", 10000.0),
        ("Spices", "g", 3000.0),
    ]:
        r = client.post(
            "/api/admin/inventory/ingredients",
            headers=admin_hdr,
            json={
                "name": name,
                "category_id": cat_id,
                "unit_id": units[u_sym],
                "opening_stock": stock,
                "minimum_stock": 100.0,
                "cost_per_unit": 0.5,
            },
        )
        assert r.status_code == 200, r.text

    ings_map = {i["name"]: i["id"] for i in client.get("/api/admin/inventory/ingredients", headers=admin_hdr).json()}
    dish_resp = client.post(
        "/api/admin/menu",
        headers=admin_hdr,
        json={
            "name": "Paneer Ki Sabji",
            "category": "Main Course",
            "dish_type": "veg",
            "price": 420.0,
            "ingredients": [
                {"ingredient_id": ings_map["Paneer"], "quantity": 200.0, "unit_id": units["g"]},
                {"ingredient_id": ings_map["Onion"], "quantity": 100.0, "unit_id": units["g"]},
                {"ingredient_id": ings_map["Tomato"], "quantity": 100.0, "unit_id": units["g"]},
                {"ingredient_id": ings_map["Oil"], "quantity": 20.0, "unit_id": units["ml"]},
                {"ingredient_id": ings_map["Spices"], "quantity": 10.0, "unit_id": units["g"]},
            ],
        },
    )
    assert dish_resp.status_code == 200, dish_resp.text

    menu = client.get("/api/admin/menu", headers=kitchen_hdr).json()
    paneer_dish = next(m for m in menu if m["name"] == "Paneer Ki Sabji")

    ings_before = {i["name"]: i["current_stock"] for i in client.get("/api/admin/inventory/ingredients", headers=kitchen_hdr).json()}

    # Place 5 orders of Paneer Ki Sabji (5 * 200g Paneer = 1000g, 5 * 100g Onion = 500g, etc.)
    order_resp = client.post(
        "/api/admin/food-orders",
        headers=kitchen_hdr,
        json={
            "guest_name": "Test Guest",
            "room_number": "T-101",
            "guest_type": "in_house",
            "confirm_immediately": True,
            "items": [{"menu_item_id": paneer_dish["id"], "quantity": 5}],
        },
    )
    assert order_resp.status_code == 200, order_resp.text
    order_data = order_resp.json()
    assert order_data["inventory_deducted"] is True
    assert order_data["ingredients_deducted_count"] == 5
    order_id = order_data["id"]

    ings_after = {i["name"]: i["current_stock"] for i in client.get("/api/admin/inventory/ingredients", headers=kitchen_hdr).json()}
    assert ings_after["Paneer"] == ings_before["Paneer"] - 1000.0
    assert ings_after["Onion"] == ings_before["Onion"] - 500.0
    assert ings_after["Tomato"] == ings_before["Tomato"] - 500.0
    assert ings_after["Oil"] == ings_before["Oil"] - 100.0
    assert ings_after["Spices"] == ings_before["Spices"] - 50.0

    # Confirming again must NEVER deduct twice
    reconfirm = client.patch(f"/api/admin/food-orders/{order_id}/status", headers=kitchen_hdr, json={"status": "preparing"})
    assert reconfirm.status_code == 200
    ings_reconfirm = {i["name"]: i["current_stock"] for i in client.get("/api/admin/inventory/ingredients", headers=kitchen_hdr).json()}
    assert ings_reconfirm["Paneer"] == ings_after["Paneer"]

    # Partial update: reduce quantity from 5 -> 3 (should restore 2x = 400g Paneer)
    partial_resp = client.patch(
        f"/api/admin/food-orders/{order_id}/items",
        headers=kitchen_hdr,
        json=[{"menu_item_id": paneer_dish["id"], "quantity": 3}],
    )
    assert partial_resp.status_code == 200
    ings_partial = {i["name"]: i["current_stock"] for i in client.get("/api/admin/inventory/ingredients", headers=kitchen_hdr).json()}
    assert ings_partial["Paneer"] == ings_before["Paneer"] - 600.0

    # Cancel order: should reverse remaining 3x (600g Paneer) back to original!
    cancel_resp = client.patch(
        f"/api/admin/food-orders/{order_id}/status",
        headers=kitchen_hdr,
        json={"status": "cancelled", "reason": "Guest changed mind"},
    )
    assert cancel_resp.status_code == 200
    assert cancel_resp.json()["inventory_deducted"] is False

    ings_final = {i["name"]: i["current_stock"] for i in client.get("/api/admin/inventory/ingredients", headers=kitchen_hdr).json()}
    assert ings_final["Paneer"] == ings_before["Paneer"]
    assert ings_final["Onion"] == ings_before["Onion"]
    assert ings_final["Oil"] == ings_before["Oil"]


def test_department_ledger_double_entry_and_po_approval():
    kitchen_hdr = login_as("kitchen", "Kitchen@123")
    acct_hdr = login_as("accountant", "Accounts@123")
    admin_hdr = login_as("admin", "Admin@123")

    meta = client.get("/api/admin/finance/meta", headers=acct_hdr).json()
    kitchen_dept = next(d for d in meta["departments"] if d["code"] == "KITCHEN")
    cash_pm = next(p for p in meta["payment_methods"] if p["account_type"] == "cash")
    cat = meta["expense_categories"][0]

    # Kitchen staff creates pending expense
    create_resp = client.post(
        "/api/admin/ledger",
        headers=kitchen_hdr,
        json={
            "transaction_date": "2026-12-01",
            "department_id": kitchen_dept["id"],
            "entry_type": "petty_cash",
            "debit_credit": "debit",
            "category_id": cat["id"],
            "payment_method_id": cash_pm["id"],
            "description": "Fresh herbs from local market",
            "amount": 450.0,
            "invoice_number": "BILL-001",
        },
    )
    assert create_resp.status_code == 200
    entry_id = create_resp.json()["id"]
    assert create_resp.json()["approval_status"] == "pending"

    # Accountant approves it
    app_resp = client.post(f"/api/admin/ledger/{entry_id}/approve", headers=acct_hdr)
    assert app_resp.status_code == 200
    assert app_resp.json()["running_balance"] == -450.0

    # Verify balanced double-entry journal lines
    db = TestingSessionLocal()
    lines = db.query(AccountingJournalLine).filter(AccountingJournalLine.ledger_entry_id == entry_id).all()
    assert len(lines) == 2
    assert sum(l.debit for l in lines) == sum(l.credit for l in lines) == 450.0
    db.close()

    # Create Supplier & Purchase Order, then approve it -> updates stock & ledger once
    sup_resp = client.post(
        "/api/admin/suppliers",
        headers=admin_hdr,
        json={"name": "Jawai Dairy Farms", "category": "grocery", "mobile": "9829099887"},
    )
    assert sup_resp.status_code == 200
    sup_id = sup_resp.json()["id"]

    ings = client.get("/api/admin/inventory/ingredients", headers=admin_hdr).json()
    paneer = next(i for i in ings if i["name"] == "Paneer")
    inv_meta = client.get("/api/admin/inventory/meta", headers=admin_hdr).json()
    kg_unit = next(u for u in inv_meta["units"] if u["symbol"] == "kg")

    po_resp = client.post(
        "/api/admin/purchase-orders",
        headers=admin_hdr,
        json={
            "supplier_id": sup_id,
            "department_id": kitchen_dept["id"],
            "invoice_number": "JDF-889",
            "purchase_date": "2026-12-01",
            "items": [
                {
                    "ingredient_id": paneer["id"],
                    "item_name": "Fresh Paneer",
                    "quantity": 2.0,
                    "unit_id": kg_unit["id"],  # 2 kg -> 2000 g!
                    "unit_price": 400.0,
                }
            ],
        },
    )
    assert po_resp.status_code == 200
    po_id = po_resp.json()["id"]

    po_app = client.post(f"/api/admin/purchase-orders/{po_id}/approve", headers=acct_hdr, json={})
    assert po_app.status_code == 200

    # Verify Paneer stock increased by 2000g (from 2 kg)
    ings_after_po = client.get("/api/admin/inventory/ingredients", headers=admin_hdr).json()
    paneer_after = next(i for i in ings_after_po if i["name"] == "Paneer")
    assert paneer_after["current_stock"] == paneer["current_stock"] + 2000.0

    # Approving PO again must NOT double-post stock or ledger
    po_app2 = client.post(f"/api/admin/purchase-orders/{po_id}/approve", headers=acct_hdr, json={})
    assert po_app2.status_code == 200
    ings_after_po2 = client.get("/api/admin/inventory/ingredients", headers=admin_hdr).json()
    paneer_after2 = next(i for i in ings_after_po2 if i["name"] == "Paneer")
    assert paneer_after2["current_stock"] == paneer_after["current_stock"]
