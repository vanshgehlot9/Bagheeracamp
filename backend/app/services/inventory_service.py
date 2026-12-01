"""
app/services/inventory_service.py — Automated Recipe-Based Grocery Stock Deduction & Reversal
All operations run inside the caller's SQLAlchemy transaction for ACID consistency.
"""
from __future__ import annotations

from collections import defaultdict
from typing import Dict, List, Optional
from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.auth import Employee
from app.models.inventory import (
    Ingredient, Recipe, FoodOrder, FoodOrderItem, InventoryTransaction,
)
from app.core.audit import record_audit


def _convert_qty(qty: float, from_conv: float, to_conv: float) -> float:
    """Convert quantity from recipe/PO unit to ingredient's storage unit."""
    if to_conv <= 0:
        return qty
    return round((qty * from_conv) / to_conv, 4)


def calculate_order_requirements(db: Session, items: List[FoodOrderItem]) -> Dict[int, float]:
    """
    Aggregates total required quantity (in each ingredient's own unit)
    for all dishes in a food order.
    """
    requirements: Dict[int, float] = defaultdict(float)
    for order_item in items:
        if not order_item.menu_item_id or order_item.quantity <= 0:
            continue
        recipe = db.query(Recipe).filter(Recipe.menu_item_id == order_item.menu_item_id).first()
        if not recipe:
            continue
        for ri in recipe.ingredients:
            ing = ri.ingredient
            if not ing:
                continue
            qty_in_ing_unit = _convert_qty(
                ri.quantity * order_item.quantity,
                ri.unit.conversion_to_base,
                ing.unit.conversion_to_base,
            )
            requirements[ing.id] = round(requirements[ing.id] + qty_in_ing_unit, 4)
    return dict(requirements)


def deduct_inventory_for_order(
    db: Session,
    order: FoodOrder,
    actor: Optional[Employee] = None,
    allow_negative_override: bool = False,
) -> List[InventoryTransaction]:
    """
    Atomically deducts recipe ingredients for a confirmed food order.
    - Never deducts twice for the same order (checks order.inventory_deducted).
    - Prevents negative stock unless ingredient.allow_negative_stock or authorized override.
    """
    if order.inventory_deducted:
        return []

    requirements = calculate_order_requirements(db, order.items)
    if not requirements:
        order.inventory_deducted = True
        return []

    # Step 1: Validate availability for all ingredients before mutating any row
    ingredients_by_id: Dict[int, Ingredient] = {}
    shortfalls = []
    for ing_id, req_qty in requirements.items():
        ing = db.query(Ingredient).filter(Ingredient.id == ing_id).with_for_update().first()
        if not ing:
            continue
        ingredients_by_id[ing_id] = ing
        if ing.current_stock < req_qty and not (ing.allow_negative_stock or allow_negative_override):
            shortfalls.append(
                f"{ing.name}: required {req_qty} {ing.unit.symbol}, available {ing.current_stock} {ing.unit.symbol}"
            )

    if shortfalls:
        raise HTTPException(
            status_code=400,
            detail="Insufficient grocery stock for order confirmation: " + "; ".join(shortfalls),
        )

    # Step 2: Deduct and log transactions
    txs: List[InventoryTransaction] = []
    for ing_id, req_qty in requirements.items():
        ing = ingredients_by_id[ing_id]
        prev_stock = ing.current_stock
        new_stock = round(prev_stock - req_qty, 4)
        ing.current_stock = new_stock

        tx = InventoryTransaction(
            ingredient_id=ing.id,
            transaction_type="consumption",
            quantity_change=-req_qty,
            previous_stock=prev_stock,
            new_stock=new_stock,
            unit_cost=ing.cost_per_unit,
            total_cost=round(req_qty * ing.cost_per_unit, 2),
            reference_type="food_order",
            reference_id=str(order.id),
            notes=f"Auto-deduction for Food Order {order.order_number}",
            created_by_id=actor.id if actor else None,
        )
        db.add(tx)
        txs.append(tx)

    order.inventory_deducted = True
    record_audit(
        db,
        actor=actor,
        action="deduct_stock",
        module="inventory",
        entity_type="food_order",
        entity_id=order.id,
        details=f"Deducted {len(txs)} ingredients for order {order.order_number}",
    )
    return txs


def reverse_inventory_for_order(
    db: Session,
    order: FoodOrder,
    actor: Optional[Employee] = None,
    reason: str = "Order cancelled",
) -> List[InventoryTransaction]:
    """
    Reverses previously deducted ingredients when a food order is cancelled.
    Uses actual consumption/reversal ledger for this order so it is exact and idempotent.
    """
    if not order.inventory_deducted:
        return []

    prior_txs = (
        db.query(InventoryTransaction)
        .filter(
            InventoryTransaction.reference_type == "food_order",
            InventoryTransaction.reference_id == str(order.id),
        )
        .all()
    )

    net_by_ing: Dict[int, float] = defaultdict(float)
    for t in prior_txs:
        net_by_ing[t.ingredient_id] += t.quantity_change  # consumption is negative

    reversed_txs: List[InventoryTransaction] = []
    for ing_id, net_change in net_by_ing.items():
        if net_change >= 0:
            continue  # already reversed or zero
        restore_qty = round(-net_change, 4)
        ing = db.query(Ingredient).filter(Ingredient.id == ing_id).with_for_update().first()
        if not ing:
            continue
        prev_stock = ing.current_stock
        new_stock = round(prev_stock + restore_qty, 4)
        ing.current_stock = new_stock

        tx = InventoryTransaction(
            ingredient_id=ing.id,
            transaction_type="reversal",
            quantity_change=restore_qty,
            previous_stock=prev_stock,
            new_stock=new_stock,
            unit_cost=ing.cost_per_unit,
            total_cost=round(restore_qty * ing.cost_per_unit, 2),
            reference_type="food_order",
            reference_id=str(order.id),
            notes=f"Stock reversal for {order.order_number}: {reason}",
            created_by_id=actor.id if actor else None,
        )
        db.add(tx)
        reversed_txs.append(tx)

    order.inventory_deducted = False
    record_audit(
        db,
        actor=actor,
        action="reverse_stock",
        module="inventory",
        entity_type="food_order",
        entity_id=order.id,
        details=f"Reversed {len(reversed_txs)} ingredients for {order.order_number} ({reason})",
    )
    return reversed_txs


def adjust_inventory_for_order_update(
    db: Session,
    order: FoodOrder,
    actor: Optional[Employee] = None,
    allow_negative_override: bool = False,
) -> List[InventoryTransaction]:
    """
    Handles partial order cancellation or item quantity changes on an already-deducted order.
    Compares net previously deducted quantities against the new order items and applies only the delta.
    """
    if not order.inventory_deducted:
        return []

    prior_txs = (
        db.query(InventoryTransaction)
        .filter(
            InventoryTransaction.reference_type == "food_order",
            InventoryTransaction.reference_id == str(order.id),
        )
        .all()
    )
    already_deducted: Dict[int, float] = defaultdict(float)
    for t in prior_txs:
        already_deducted[t.ingredient_id] += -t.quantity_change  # positive = net consumed

    new_reqs = calculate_order_requirements(db, order.items)
    all_ing_ids = set(already_deducted.keys()) | set(new_reqs.keys())

    # Validate any additional deductions first
    deltas: Dict[int, float] = {}
    ingredients_by_id: Dict[int, Ingredient] = {}
    shortfalls = []
    for ing_id in all_ing_ids:
        delta = round(new_reqs.get(ing_id, 0.0) - already_deducted.get(ing_id, 0.0), 4)
        if abs(delta) < 1e-6:
            continue
        ing = db.query(Ingredient).filter(Ingredient.id == ing_id).with_for_update().first()
        if not ing:
            continue
        ingredients_by_id[ing_id] = ing
        deltas[ing_id] = delta
        if delta > 0 and ing.current_stock < delta and not (ing.allow_negative_stock or allow_negative_override):
            shortfalls.append(f"{ing.name}: need {delta} more {ing.unit.symbol}, available {ing.current_stock}")

    if shortfalls:
        raise HTTPException(status_code=400, detail="Insufficient stock for order update: " + "; ".join(shortfalls))

    txs: List[InventoryTransaction] = []
    for ing_id, delta in deltas.items():
        ing = ingredients_by_id[ing_id]
        prev_stock = ing.current_stock
        # If delta > 0, we consume more (-delta). If delta < 0, we reverse (-delta is positive).
        qty_change = round(-delta, 4)
        new_stock = round(prev_stock + qty_change, 4)
        ing.current_stock = new_stock

        tx = InventoryTransaction(
            ingredient_id=ing.id,
            transaction_type="consumption" if delta > 0 else "reversal",
            quantity_change=qty_change,
            previous_stock=prev_stock,
            new_stock=new_stock,
            unit_cost=ing.cost_per_unit,
            total_cost=round(abs(delta) * ing.cost_per_unit, 2),
            reference_type="food_order",
            reference_id=str(order.id),
            notes=f"Partial order quantity adjustment for {order.order_number}",
            created_by_id=actor.id if actor else None,
        )
        db.add(tx)
        txs.append(tx)

    return txs
