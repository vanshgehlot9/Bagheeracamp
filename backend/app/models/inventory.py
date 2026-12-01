"""
app/models/inventory.py — Smart Grocery Inventory, Units, Recipes, Food Orders & Stock Transactions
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


class InventoryCategory(Base):
    __tablename__ = "inventory_categories"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(80), unique=True, nullable=False)
    description = Column(Text, default="")

    ingredients = relationship("Ingredient", back_populates="category")


class IngredientUnit(Base):
    __tablename__ = "ingredient_units"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(40), unique=True, nullable=False)       # e.g. Kilogram, Gram, Litre, Millilitre, Pieces
    symbol = Column(String(20), unique=True, nullable=False)     # e.g. kg, g, litre, ml, pieces
    base_unit = Column(String(20), nullable=False)               # g | ml | pieces
    conversion_to_base = Column(Float, nullable=False, default=1.0)  # kg -> 1000.0, g -> 1.0, litre -> 1000.0


class Ingredient(Base):
    __tablename__ = "ingredients"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False, index=True)
    sku = Column(String(40), unique=True, nullable=True)
    category_id = Column(Integer, ForeignKey("inventory_categories.id"), nullable=False)
    unit_id = Column(Integer, ForeignKey("ingredient_units.id"), nullable=False)
    opening_stock = Column(Float, nullable=False, default=0.0)
    current_stock = Column(Float, nullable=False, default=0.0)
    minimum_stock = Column(Float, nullable=False, default=0.0)
    cost_per_unit = Column(Float, nullable=False, default=0.0)
    expiry_date = Column(Date, nullable=True)
    storage_location = Column(String(80), default="Main Kitchen Store")
    allow_negative_stock = Column(Boolean, default=False)
    is_active = Column(Boolean, default=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    category = relationship("InventoryCategory", back_populates="ingredients", lazy="selectin")
    unit = relationship("IngredientUnit", lazy="selectin")
    transactions = relationship("InventoryTransaction", back_populates="ingredient")


class MenuItem(Base):
    __tablename__ = "menu_items"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(120), unique=True, nullable=False, index=True)
    category = Column(String(80), nullable=False)
    dish_type = Column(String(20), default="veg")  # veg | non-veg | vegan | beverage
    price = Column(Float, nullable=False, default=0.0)
    description = Column(Text, default="")
    available = Column(Boolean, default=True)
    prep_time_mins = Column(Integer, default=20)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    recipe = relationship("Recipe", back_populates="menu_item", uselist=False, cascade="all, delete-orphan")


class Recipe(Base):
    __tablename__ = "recipes"

    id = Column(Integer, primary_key=True, index=True)
    menu_item_id = Column(Integer, ForeignKey("menu_items.id", ondelete="CASCADE"), unique=True, nullable=False)
    serving_size = Column(String(50), default="1 Portion")
    instructions = Column(Text, default="")
    estimated_cost = Column(Float, default=0.0)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    menu_item = relationship("MenuItem", back_populates="recipe")
    ingredients = relationship("RecipeIngredient", back_populates="recipe", cascade="all, delete-orphan", lazy="selectin")


class RecipeIngredient(Base):
    __tablename__ = "recipe_ingredients"

    id = Column(Integer, primary_key=True, index=True)
    recipe_id = Column(Integer, ForeignKey("recipes.id", ondelete="CASCADE"), nullable=False)
    ingredient_id = Column(Integer, ForeignKey("ingredients.id"), nullable=False)
    quantity = Column(Float, nullable=False)
    unit_id = Column(Integer, ForeignKey("ingredient_units.id"), nullable=False)

    recipe = relationship("Recipe", back_populates="ingredients")
    ingredient = relationship("Ingredient", lazy="selectin")
    unit = relationship("IngredientUnit", lazy="selectin")


class FoodOrder(Base):
    __tablename__ = "food_orders"

    id = Column(Integer, primary_key=True, index=True)
    order_number = Column(String(30), unique=True, nullable=False, index=True)
    reservation_id = Column(Integer, ForeignKey("reservations.id"), nullable=True)
    guest_id = Column(Integer, ForeignKey("guests.id"), nullable=True)
    room_number = Column(String(60), nullable=True)
    guest_name = Column(String(120), nullable=False)
    guest_phone = Column(String(24), default="")
    guest_type = Column(String(30), default="in_house")  # in_house | restaurant_visitor
    status = Column(String(30), default="pending")  # pending | confirmed | preparing | delivered | cancelled
    inventory_deducted = Column(Boolean, default=False, nullable=False)
    total_price = Column(Float, nullable=False, default=0.0)
    payment_status = Column(String(20), default="unpaid")
    notes = Column(Text, default="")
    created_by_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    items = relationship("FoodOrderItem", back_populates="food_order", cascade="all, delete-orphan", lazy="selectin")


class FoodOrderItem(Base):
    __tablename__ = "food_order_items"

    id = Column(Integer, primary_key=True, index=True)
    food_order_id = Column(Integer, ForeignKey("food_orders.id", ondelete="CASCADE"), nullable=False)
    menu_item_id = Column(Integer, ForeignKey("menu_items.id"), nullable=True)
    item_name = Column(String(120), nullable=False)
    quantity = Column(Integer, nullable=False, default=1)
    unit_price = Column(Float, nullable=False, default=0.0)
    subtotal = Column(Float, nullable=False, default=0.0)

    food_order = relationship("FoodOrder", back_populates="items")
    menu_item = relationship("MenuItem", lazy="selectin")


class InventoryTransaction(Base):
    __tablename__ = "inventory_transactions"

    id = Column(Integer, primary_key=True, index=True)
    ingredient_id = Column(Integer, ForeignKey("ingredients.id"), nullable=False, index=True)
    transaction_type = Column(String(30), nullable=False)  # opening | purchase | consumption | reversal | wastage | adjustment
    quantity_change = Column(Float, nullable=False)        # positive for increase, negative for deduction
    previous_stock = Column(Float, nullable=False)
    new_stock = Column(Float, nullable=False)
    unit_cost = Column(Float, default=0.0)
    total_cost = Column(Float, default=0.0)
    reference_type = Column(String(40), nullable=True)     # food_order | purchase_order | manual_adjustment | wastage
    reference_id = Column(String(64), nullable=True, index=True)
    notes = Column(Text, default="")
    created_by_id = Column(Integer, ForeignKey("employees.id"), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    ingredient = relationship("Ingredient", back_populates="transactions", lazy="selectin")
