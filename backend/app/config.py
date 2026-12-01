"""
app/config.py — Centralised settings for Bagheera's Camp ERP
"""
from __future__ import annotations

import os
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Database
    database_url: str = "sqlite:///./bagheera_erp.db"

    # Auth
    secret_key: str = "bagheera-camp-jawai-dev-secret-change-in-production"
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 43200

    # App
    app_name: str = "Bagheera's Camp — ERP & Management Console"
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    log_level: str = "INFO"
    upload_dir: str = "app/static/uploads"

    # Independent WhatsApp Cloud API credentials for Bagheera's Camp
    whatsapp_access_token: str = ""
    whatsapp_phone_number_id: str = ""
    whatsapp_waba_id: str = ""
    whatsapp_verify_token: str = "bagheera_verify_token_2026"

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")


@lru_cache
def get_settings() -> Settings:
    return Settings()
