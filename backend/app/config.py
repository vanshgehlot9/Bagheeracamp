"""
app/config.py — Centralised settings for Bagheera's Camp ERP
"""
from __future__ import annotations

import json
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

    # Firebase Admin (Cloud Firestore Persistence)
    firebase_service_account_path: str = "../bagheera-camp-firebase-adminsdk-fbsvc-31e27c95da.json"
    firebase_service_account_json: str = ""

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

    @property
    def firebase_credentials(self) -> dict | None:
        if self.firebase_service_account_json:
            return json.loads(self.firebase_service_account_json)
        if self.firebase_service_account_path and os.path.exists(self.firebase_service_account_path):
            with open(self.firebase_service_account_path) as f:
                return json.load(f)
        return None


@lru_cache
def get_settings() -> Settings:
    return Settings()
