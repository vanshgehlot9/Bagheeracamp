"""
app/api/kitchen_inventory.py — Smart Grocery Inventory, Recipes & Automated Food Order Deduction
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.auth import get_employee_permissions, require_permission
from app.core.audit import record_audit
from app.db.database import get_db
from app.models import (
    Employee, InventoryCategory, IngredientUnit, Ingredient,
    MenuItem, Recipe, RecipeIngredient, FoodOrder, FoodOrderItem,
    InventoryTransaction, FolioCharge, Reservation, Room, PurchaseOrderItem,
)
from app.services.inventory_service import (
    _convert_qty,
    deduct_inventory_for_order,
    reverse_inventory_for_order,
    adjust_inventory_for_order_update,
)

router = APIRouter(prefix="/api/admin", tags=["kitchen-inventory"])


# ── Inventory Categories, Units & Ingredients ─────────────────────────────────

@router.get("/inventory/meta")
async def get_inventory_meta(
    db: Session = Depends(get_db),
    _=Depends(require_permission("inventory:view", "menu:view", "recipes:manage")),
):
    return {
        "categories": db.query(InventoryCategory).order_by(InventoryCategory.name).all(),
        "units": db.query(IngredientUnit).order_by(IngredientUnit.id).all(),
    }


@router.get("/inventory/dashboard")
async def get_inventory_dashboard(
    db: Session = Depends(get_db),
    _=Depends(require_permission("inventory:view")),
):
    today = date.today()
    month_start = today.replace(day=1)

    ingredients = db.query(Ingredient).filter(Ingredient.is_active == True).all()
    total_stock_value = round(sum(i.current_stock * i.cost_per_unit for i in ingredients), 2)
    low_stock = [
        {
            "id": i.id,
            "name": i.name,
            "current_stock": i.current_stock,
            "minimum_stock": i.minimum_stock,
            "unit": i.unit.symbol if i.unit else "",
        }
        for i in ingredients if i.current_stock <= i.minimum_stock
    ]
    expiring_soon = [
        {
            "id": i.id,
            "name": i.name,
            "expiry_date": i.expiry_date.isoformat(),
            "current_stock": i.current_stock,
            "unit": i.unit.symbol if i.unit else "",
        }
        for i in ingredients if i.expiry_date and i.expiry_date <= today + timedelta(days=7)
    ]

    txs = db.query(InventoryTransaction).all()
    today_consumption_val = round(
        sum(t.total_cost for t in txs if t.transaction_type == "consumption" and t.created_at and t.created_at.date() == today),
        2,
    )
    month_consumption_val = round(
        sum(t.total_cost for t in txs if t.transaction_type == "consumption" and t.created_at and t.created_at.date() >= month_start),
        2,
    )
    wastage_val = round(
        sum(t.total_cost for t in txs if t.transaction_type == "wastage" and t.created_at and t.created_at.date() >= month_start),
        2,
    )
    purchases_val = round(
        sum(t.total_cost for t in txs if t.transaction_type == "purchase" and t.created_at and t.created_at.date() >= month_start),
        2,
    )

    return {
        "total_stock_value": total_stock_value,
        "total_ingredients": len(ingredients),
        "low_stock_count": len(low_stock),
        "low_stock_items": low_stock,
        "expiring_soon": expiring_soon,
        "today_consumption_value": today_consumption_val,
        "monthly_consumption_value": month_consumption_val,
        "monthly_wastage_value": wastage_val,
        "monthly_purchases_value": purchases_val,
    }


class IngredientCreate(BaseModel):
    name: str
    sku: Optional[str] = None
    category_id: int
    unit_id: int
    opening_stock: float = 0.0
    minimum_stock: float = 0.0
    cost_per_unit: float = 0.0
    expiry_date: Optional[date] = None
    storage_location: str = "Main Kitchen Store"
    allow_negative_stock: bool = False


@router.get("/inventory/ingredients")
async def list_ingredients(
    search: str = "",
    category_id: Optional[int] = None,
    low_stock_only: bool = False,
    db: Session = Depends(get_db),
    _=Depends(require_permission("inventory:view", "recipes:manage", "suppliers:view")),
):
    q = db.query(Ingredient).filter(Ingredient.is_active == True)
    if category_id:
        q = q.filter(Ingredient.category_id == category_id)
    if search:
        q = q.filter(Ingredient.name.ilike(f"%{search}%"))
    items = q.order_by(Ingredient.name).all()
    result = []
    for i in items:
        is_low = i.current_stock <= i.minimum_stock
        if low_stock_only and not is_low:
            continue
        result.append({
            "id": i.id,
            "name": i.name,
            "sku": i.sku,
            "category_id": i.category_id,
            "category_name": i.category.name if i.category else "",
            "unit_id": i.unit_id,
            "unit_symbol": i.unit.symbol if i.unit else "",
            "opening_stock": i.opening_stock,
            "current_stock": i.current_stock,
            "minimum_stock": i.minimum_stock,
            "cost_per_unit": i.cost_per_unit,
            "stock_value": round(i.current_stock * i.cost_per_unit, 2),
            "expiry_date": i.expiry_date.isoformat() if i.expiry_date else None,
            "storage_location": i.storage_location,
            "allow_negative_stock": i.allow_negative_stock,
            "is_low_stock": is_low,
        })
    return result


@router.post("/inventory/ingredients")
async def create_ingredient(
    payload: IngredientCreate,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("inventory:manage")),
):
    if db.query(Ingredient).filter(Ingredient.name == payload.name.strip()).first():
        raise HTTPException(status_code=400, detail="Ingredient already exists")
    ing = Ingredient(
        name=payload.name.strip(),
        sku=payload.sku,
        category_id=payload.category_id,
        unit_id=payload.unit_id,
        opening_stock=payload.opening_stock,
        current_stock=payload.opening_stock,
        minimum_stock=payload.minimum_stock,
        cost_per_unit=payload.cost_per_unit,
        expiry_date=payload.expiry_date,
        storage_location=payload.storage_location,
        allow_negative_stock=payload.allow_negative_stock,
    )
    db.add(ing)
    db.flush()
    if payload.opening_stock > 0:
        db.add(InventoryTransaction(
            ingredient_id=ing.id,
            transaction_type="opening",
            quantity_change=payload.opening_stock,
            previous_stock=0.0,
            new_stock=payload.opening_stock,
            unit_cost=payload.cost_per_unit,
            total_cost=round(payload.opening_stock * payload.cost_per_unit, 2),
            reference_type="manual_adjustment",
            reference_id=str(ing.id),
            notes="Opening stock",
            created_by_id=emp.id,
        ))
    record_audit(db, actor=emp, action="create", module="inventory", entity_type="ingredient", entity_id=ing.id, details=ing.name)
    db.commit()
    return {"id": ing.id, "message": "Ingredient created"}


class IngredientUpdate(BaseModel):
    name: str
    category_id: int
    unit_id: int
    minimum_stock: float = 0.0
    cost_per_unit: float = 0.0
    expiry_date: Optional[date] = None
    storage_location: str = "Main Kitchen Store"
    allow_negative_stock: bool = False


@router.patch("/inventory/ingredients/{ingredient_id}")
async def update_ingredient(
    ingredient_id: int,
    payload: IngredientUpdate,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("inventory:manage")),
):
    ing = db.query(Ingredient).filter(Ingredient.id == ingredient_id, Ingredient.is_active == True).first()
    if not ing:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    new_name = payload.name.strip()
    if new_name != ing.name:
        if db.query(Ingredient).filter(Ingredient.name == new_name, Ingredient.id != ingredient_id).first():
            raise HTTPException(status_code=400, detail="Another ingredient with this name already exists")
    ing.name = new_name
    ing.category_id = payload.category_id
    ing.unit_id = payload.unit_id
    ing.minimum_stock = payload.minimum_stock
    ing.cost_per_unit = payload.cost_per_unit
    ing.expiry_date = payload.expiry_date
    ing.storage_location = payload.storage_location
    ing.allow_negative_stock = payload.allow_negative_stock
    record_audit(db, actor=emp, action="update", module="inventory", entity_type="ingredient", entity_id=ing.id, details=ing.name)
    db.commit()
    return {"message": "Ingredient updated"}


@router.delete("/inventory/ingredients/{ingredient_id}")
async def delete_ingredient(
    ingredient_id: int,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("inventory:manage")),
):
    ing = db.query(Ingredient).filter(Ingredient.id == ingredient_id).first()
    if not ing:
        raise HTTPException(status_code=404, detail="Ingredient not found")
    in_recipe = db.query(RecipeIngredient).filter(RecipeIngredient.ingredient_id == ingredient_id).first()
    in_po = db.query(PurchaseOrderItem).filter(PurchaseOrderItem.ingredient_id == ingredient_id).first()
    if in_recipe or in_po:
        ing.is_active = False
        ing.name = f"{ing.name} (archived-{ing.id})"
    else:
        db.query(InventoryTransaction).filter(InventoryTransaction.ingredient_id == ingredient_id).delete()
        db.delete(ing)
    record_audit(db, actor=emp, action="delete", module="inventory", entity_type="ingredient", entity_id=ingredient_id, details=ing.name)
    db.commit()
    return {"message": "Ingredient deleted"}


class StockAdjustmentPayload(BaseModel):
    ingredient_id: int
    transaction_type: str  # adjustment | wastage | purchase
    quantity_change: float  # positive or negative; for wastage pass positive qty and we negate it
    notes: str = ""


@router.post("/inventory/adjust")
async def adjust_stock(
    payload: StockAdjustmentPayload,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("inventory:manage")),
):
    ing = db.query(Ingredient).filter(Ingredient.id == payload.ingredient_id).with_for_update().first()
    if not ing:
        raise HTTPException(status_code=404, detail="Ingredient not found")

    delta = payload.quantity_change
    if payload.transaction_type == "wastage" and delta > 0:
        delta = -delta

    new_stock = round(ing.current_stock + delta, 4)
    if new_stock < 0 and not ing.allow_negative_stock:
        perms = get_employee_permissions(emp)
        if "*" not in perms and "inventory:allow_negative" not in perms:
            raise HTTPException(status_code=400, detail=f"Stock cannot go negative for {ing.name} (available: {ing.current_stock})")

    prev = ing.current_stock
    ing.current_stock = new_stock
    tx = InventoryTransaction(
        ingredient_id=ing.id,
        transaction_type=payload.transaction_type,
        quantity_change=delta,
        previous_stock=prev,
        new_stock=new_stock,
        unit_cost=ing.cost_per_unit,
        total_cost=round(abs(delta) * ing.cost_per_unit, 2),
        reference_type="wastage" if payload.transaction_type == "wastage" else "manual_adjustment",
        reference_id=str(ing.id),
        notes=payload.notes or f"Manual {payload.transaction_type}",
        created_by_id=emp.id,
    )
    db.add(tx)
    record_audit(db, actor=emp, action=payload.transaction_type, module="inventory", entity_type="ingredient", entity_id=ing.id, details=f"{ing.name}: {delta}")
    db.commit()
    return {"message": "Stock adjusted", "new_stock": new_stock}


@router.get("/inventory/transactions")
async def list_inventory_transactions(
    ingredient_id: Optional[int] = None,
    transaction_type: str = "all",
    limit: int = 100,
    db: Session = Depends(get_db),
    _=Depends(require_permission("inventory:view")),
):
    q = db.query(InventoryTransaction)
    if ingredient_id:
        q = q.filter(InventoryTransaction.ingredient_id == ingredient_id)
    if transaction_type != "all":
        q = q.filter(InventoryTransaction.transaction_type == transaction_type)
    rows = q.order_by(InventoryTransaction.created_at.desc()).limit(limit).all()
    return [
        {
            "id": t.id,
            "ingredient_id": t.ingredient_id,
            "ingredient_name": t.ingredient.name if t.ingredient else "",
            "unit_symbol": t.ingredient.unit.symbol if t.ingredient and t.ingredient.unit else "",
            "transaction_type": t.transaction_type,
            "quantity_change": t.quantity_change,
            "previous_stock": t.previous_stock,
            "new_stock": t.new_stock,
            "total_cost": t.total_cost,
            "reference_type": t.reference_type,
            "reference_id": t.reference_id,
            "notes": t.notes,
            "created_at": t.created_at.isoformat() if t.created_at else "",
        }
        for t in rows
    ]


# ── Menu Items & Recipes ──────────────────────────────────────────────────────

class RecipeIngredientInput(BaseModel):
    ingredient_id: int
    quantity: float
    unit_id: int


class MenuItemPayload(BaseModel):
    name: str
    category: str
    dish_type: str = "veg"
    price: float
    description: str = ""
    available: bool = True
    prep_time_mins: int = 20
    serving_size: str = "1 Portion"
    instructions: str = ""
    ingredients: List[RecipeIngredientInput] = []


def _recalculate_recipe_cost(db: Session, recipe: Recipe) -> float:
    total_cost = 0.0
    for ri in recipe.ingredients:
        ing = db.query(Ingredient).filter(Ingredient.id == ri.ingredient_id).first()
        unit = db.query(IngredientUnit).filter(IngredientUnit.id == ri.unit_id).first()
        if ing and unit and ing.unit:
            qty_in_ing_unit = _convert_qty(ri.quantity, unit.conversion_to_base, ing.unit.conversion_to_base)
            total_cost += qty_in_ing_unit * ing.cost_per_unit
    recipe.estimated_cost = round(total_cost, 2)
    return recipe.estimated_cost


@router.get("/menu")
async def list_menu_with_recipes(
    db: Session = Depends(get_db),
    _=Depends(require_permission("menu:view", "kitchen:view", "recipes:manage")),
):
    items = db.query(MenuItem).order_by(MenuItem.category, MenuItem.name).all()
    out = []
    for m in items:
        rec = m.recipe
        out.append({
            "id": m.id,
            "name": m.name,
            "category": m.category,
            "dish_type": m.dish_type,
            "price": m.price,
            "description": m.description,
            "available": m.available,
            "prep_time_mins": m.prep_time_mins,
            "recipe_id": rec.id if rec else None,
            "serving_size": rec.serving_size if rec else "1 Portion",
            "instructions": rec.instructions if rec else "",
            "estimated_cost": rec.estimated_cost if rec else 0.0,
            "ingredients": [
                {
                    "id": ri.id,
                    "ingredient_id": ri.ingredient_id,
                    "ingredient_name": ri.ingredient.name if ri.ingredient else "",
                    "quantity": ri.quantity,
                    "unit_id": ri.unit_id,
                    "unit_symbol": ri.unit.symbol if ri.unit else "",
                }
                for ri in (rec.ingredients if rec else [])
            ],
        })
    return out


@router.post("/menu")
async def create_menu_item_with_recipe(
    payload: MenuItemPayload,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("menu:manage", "recipes:manage")),
):
    if db.query(MenuItem).filter(MenuItem.name == payload.name.strip()).first():
        raise HTTPException(status_code=400, detail="Menu item already exists")
    mi = MenuItem(
        name=payload.name.strip(),
        category=payload.category,
        dish_type=payload.dish_type,
        price=payload.price,
        description=payload.description,
        available=payload.available,
        prep_time_mins=payload.prep_time_mins,
    )
    db.add(mi)
    db.flush()

    rec = Recipe(menu_item_id=mi.id, serving_size=payload.serving_size, instructions=payload.instructions)
    db.add(rec)
    db.flush()

    for ri_in in payload.ingredients:
        db.add(RecipeIngredient(
            recipe_id=rec.id,
            ingredient_id=ri_in.ingredient_id,
            quantity=ri_in.quantity,
            unit_id=ri_in.unit_id,
        ))
    db.flush()
    db.refresh(rec)
    _recalculate_recipe_cost(db, rec)
    record_audit(db, actor=emp, action="create", module="recipes", entity_type="menu_item", entity_id=mi.id, details=mi.name)
    db.commit()
    return {"id": mi.id, "estimated_cost": rec.estimated_cost, "message": "Menu item & recipe created"}


@router.patch("/menu/{item_id}")
async def update_menu_item_and_recipe(
    item_id: int,
    payload: MenuItemPayload,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("menu:manage", "recipes:manage")),
):
    mi = db.query(MenuItem).filter(MenuItem.id == item_id).first()
    if not mi:
        raise HTTPException(status_code=404, detail="Menu item not found")
    mi.name = payload.name.strip()
    mi.category = payload.category
    mi.dish_type = payload.dish_type
    mi.price = payload.price
    mi.description = payload.description
    mi.available = payload.available
    mi.prep_time_mins = payload.prep_time_mins

    rec = mi.recipe
    if not rec:
        rec = Recipe(menu_item_id=mi.id)
        db.add(rec)
        db.flush()
    rec.serving_size = payload.serving_size
    rec.instructions = payload.instructions

    # Replace recipe ingredients
    db.query(RecipeIngredient).filter(RecipeIngredient.recipe_id == rec.id).delete()
    for ri_in in payload.ingredients:
        db.add(RecipeIngredient(
            recipe_id=rec.id,
            ingredient_id=ri_in.ingredient_id,
            quantity=ri_in.quantity,
            unit_id=ri_in.unit_id,
        ))
    db.flush()
    db.refresh(rec)
    _recalculate_recipe_cost(db, rec)
    record_audit(db, actor=emp, action="update", module="recipes", entity_type="menu_item", entity_id=mi.id, details=mi.name)
    db.commit()
    return {"message": "Menu item & recipe updated", "estimated_cost": rec.estimated_cost}


@router.delete("/menu/{item_id}")
async def delete_menu_item(
    item_id: int,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("menu:manage")),
):
    mi = db.query(MenuItem).filter(MenuItem.id == item_id).first()
    if not mi:
        raise HTTPException(status_code=404, detail="Menu item not found")
    record_audit(db, actor=emp, action="delete", module="recipes", entity_type="menu_item", entity_id=mi.id, details=mi.name)
    db.delete(mi)
    db.commit()
    return {"message": "Menu item deleted"}


# ── Food Orders & Automated Stock Deduction ───────────────────────────────────

class OrderItemInput(BaseModel):
    menu_item_id: int
    quantity: int = 1


class FoodOrderCreate(BaseModel):
    guest_name: str
    guest_phone: str = ""
    room_number: str = ""
    guest_type: str = "in_house"  # in_house | restaurant_visitor
    notes: str = ""
    confirm_immediately: bool = True
    allow_negative_override: bool = False
    items: List[OrderItemInput]


def _serialize_order(o: FoodOrder) -> dict:
    return {
        "id": o.id,
        "order_number": o.order_number,
        "room_number": o.room_number or "Walk-In",
        "guest_name": o.guest_name,
        "guest_phone": o.guest_phone,
        "guest_type": o.guest_type,
        "status": o.status,
        "inventory_deducted": o.inventory_deducted,
        "total_price": o.total_price,
        "payment_status": o.payment_status,
        "notes": o.notes,
        "created_at": o.created_at.isoformat() if o.created_at else "",
        "items": [
            {
                "id": it.id,
                "menu_item_id": it.menu_item_id,
                "item_name": it.item_name,
                "quantity": it.quantity,
                "unit_price": it.unit_price,
                "subtotal": it.subtotal,
            }
            for it in o.items
        ],
    }


@router.get("/food-orders")
async def list_food_orders(
    status: str = "all",
    db: Session = Depends(get_db),
    _=Depends(require_permission("kitchen:view", "kitchen:order")),
):
    q = db.query(FoodOrder)
    if status != "all":
        q = q.filter(FoodOrder.status == status)
    orders = q.order_by(FoodOrder.created_at.desc()).all()
    return [_serialize_order(o) for o in orders]


@router.post("/food-orders")
async def create_food_order(
    payload: FoodOrderCreate,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("kitchen:order")),
):
    if not payload.items:
        raise HTTPException(status_code=400, detail="Order must contain at least one dish")

    count = db.query(FoodOrder).count() + 1
    order_number = f"KOT-{1000 + count}"

    res_id = None
    guest_id = None
    if payload.room_number:
        res = (
            db.query(Reservation)
            .join(Room)
            .filter(Room.room_number == payload.room_number, Reservation.status.in_(["confirmed", "checked_in"]))
            .first()
        )
        if res:
            res_id = res.id
            guest_id = res.guest_id

    order = FoodOrder(
        order_number=order_number,
        reservation_id=res_id,
        guest_id=guest_id,
        room_number=payload.room_number or "Walk-In",
        guest_name=payload.guest_name,
        guest_phone=payload.guest_phone,
        guest_type=payload.guest_type,
        status="confirmed" if payload.confirm_immediately else "pending",
        inventory_deducted=False,
        total_price=0.0,
        notes=payload.notes,
        created_by_id=emp.id,
    )
    db.add(order)
    db.flush()

    total_price = 0.0
    for item_in in payload.items:
        mi = db.query(MenuItem).filter(MenuItem.id == item_in.menu_item_id).first()
        if not mi:
            raise HTTPException(status_code=404, detail=f"Menu item {item_in.menu_item_id} not found")
        sub = round(mi.price * item_in.quantity, 2)
        total_price += sub
        db.add(FoodOrderItem(
            food_order_id=order.id,
            menu_item_id=mi.id,
            item_name=mi.name,
            quantity=item_in.quantity,
            unit_price=mi.price,
            subtotal=sub,
        ))

    order.total_price = round(total_price, 2)
    db.flush()
    db.refresh(order)

    # Automatic Recipe-Based Ingredient Deduction upon Confirmation!
    deducted_count = 0
    if payload.confirm_immediately:
        allow_neg = False
        if payload.allow_negative_override:
            perms = get_employee_permissions(emp)
            allow_neg = ("*" in perms or "inventory:allow_negative" in perms)
        txs = deduct_inventory_for_order(db, order, actor=emp, allow_negative_override=allow_neg)
        deducted_count = len(txs)

    # Post to guest folio if room_number is provided
    if payload.room_number and payload.guest_type == "in_house":
        db.add(FolioCharge(
            reservation_id=res_id,
            guest_id=guest_id,
            room_number=payload.room_number,
            charge_type="food",
            reference_id=str(order.id),
            description=f"Kitchen Order {order_number}: " + ", ".join(f"{i.item_name} x{i.quantity}" for i in order.items),
            amount=order.total_price,
            tax_amount=round(order.total_price * 0.05, 2),
        ))

    db.commit()
    return {
        "id": order.id,
        "order_number": order_number,
        "status": order.status,
        "inventory_deducted": order.inventory_deducted,
        "ingredients_deducted_count": deducted_count,
        "total_price": order.total_price,
    }


@router.patch("/food-orders/{order_id}/items")
async def update_food_order_items(
    order_id: int,
    items: List[OrderItemInput],
    allow_negative_override: bool = False,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("kitchen:order")),
):
    """Supports partial order cancellation & quantity changes with exact stock delta adjustment."""
    order = db.query(FoodOrder).filter(FoodOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    if order.status == "cancelled":
        raise HTTPException(status_code=400, detail="Cannot edit a cancelled order")

    db.query(FoodOrderItem).filter(FoodOrderItem.food_order_id == order.id).delete()
    total_price = 0.0
    for item_in in items:
        if item_in.quantity <= 0:
            continue
        mi = db.query(MenuItem).filter(MenuItem.id == item_in.menu_item_id).first()
        if not mi:
            raise HTTPException(status_code=404, detail=f"Menu item {item_in.menu_item_id} not found")
        sub = round(mi.price * item_in.quantity, 2)
        total_price += sub
        db.add(FoodOrderItem(
            food_order_id=order.id,
            menu_item_id=mi.id,
            item_name=mi.name,
            quantity=item_in.quantity,
            unit_price=mi.price,
            subtotal=sub,
        ))
    order.total_price = round(total_price, 2)
    db.flush()
    db.refresh(order)

    if order.inventory_deducted:
        perms = get_employee_permissions(emp)
        allow_neg = allow_negative_override and ("*" in perms or "inventory:allow_negative" in perms)
        adjust_inventory_for_order_update(db, order, actor=emp, allow_negative_override=allow_neg)

    db.commit()
    return {"message": "Order updated", "total_price": order.total_price}


@router.patch("/food-orders/{order_id}/status")
async def update_food_order_status(
    order_id: int,
    body: dict,
    db: Session = Depends(get_db),
    emp: Employee = Depends(require_permission("kitchen:order", "kitchen:view")),
):
    order = db.query(FoodOrder).filter(FoodOrder.id == order_id).first()
    if not order:
        raise HTTPException(status_code=404, detail="Order not found")
    new_status = body.get("status")
    if new_status not in ("pending", "confirmed", "preparing", "delivered", "cancelled"):
        raise HTTPException(status_code=400, detail="Invalid order status")

    # Deduct when moving from pending -> confirmed/preparing/delivered (only if not yet deducted!)
    if new_status in ("confirmed", "preparing", "delivered") and not order.inventory_deducted:
        allow_neg = bool(body.get("allow_negative_override", False))
        perms = get_employee_permissions(emp)
        allow_neg = allow_neg and ("*" in perms or "inventory:allow_negative" in perms)
        deduct_inventory_for_order(db, order, actor=emp, allow_negative_override=allow_neg)

    # Reverse stock if order is cancelled!
    if new_status == "cancelled" and order.inventory_deducted:
        reverse_inventory_for_order(db, order, actor=emp, reason=body.get("reason", "Order cancelled"))

    order.status = new_status
    db.commit()
    return {
        "message": f"Order marked as {new_status}",
        "inventory_deducted": order.inventory_deducted,
    }
