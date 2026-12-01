"""
app/main.py — FastAPI application entry point for Bagheera's Camp ERP
"""
from __future__ import annotations

import logging
import os
import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from app.config import get_settings
from app.db.database import Base, engine, SessionLocal
from app.db.seed import seed_database
from app.api.auth import router as auth_router
from app.api.dashboard import router as dashboard_router
from app.api.hotel import router as hotel_router
from app.api.kitchen_inventory import router as kitchen_inventory_router
from app.api.finance import router as finance_router
from app.api.rbac_whatsapp import router as rbac_whatsapp_router

settings = get_settings()
logging.basicConfig(
    level=getattr(logging, settings.log_level.upper(), logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    handlers=[logging.StreamHandler(sys.stdout)],
)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Bagheera's Camp — Complete ERP & Admin Management System",
    version="1.0.0",
    description="Hospitality ERP with Reservations, Smart Recipe-Based Grocery Deduction, Double-Entry Departmental Ledger, RBAC & WhatsApp Integration.",
)

app.add_middleware(GZipMiddleware, minimum_size=500)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000", "http://127.0.0.1:3000", "*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth_router)
app.include_router(dashboard_router)
app.include_router(hotel_router)
app.include_router(kitchen_inventory_router)
app.include_router(finance_router)
app.include_router(rbac_whatsapp_router)

os.makedirs(settings.upload_dir, exist_ok=True)
app.mount("/static", StaticFiles(directory="app/static"), name="static")


@app.on_event("startup")
async def startup():
    logger.info("Initialising Bagheera's Camp ERP database...")
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    logger.info("Bagheera's Camp ERP started successfully.")


@app.api_route("/", methods=["GET", "HEAD"])
async def root():
    return {
        "name": "Bagheera's Camp — ERP & Admin Management System",
        "version": "1.0.0",
        "status": "running",
    }
