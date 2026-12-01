"""
app/db/firestore_sync.py — Real-Time Cloud Firestore Persistence for Bagheera's Camp ERP
- Every SQLAlchemy commit automatically syncs inserted/updated/deleted rows to Cloud Firestore.
- On container startup (e.g. Render redeploy), if local SQLite is empty, all tables are restored from Cloud Firestore.
"""
from __future__ import annotations

import logging
from datetime import date, datetime
from typing import Any

from sqlalchemy import event, inspect, text
from sqlalchemy.orm import Session

from app.config import get_settings

logger = logging.getLogger(__name__)

_fs_client: Any = None
_sync_paused: bool = False


def init_firestore() -> Any | None:
    """Initialize Firebase Admin SDK & Firestore client if credentials are configured."""
    global _fs_client
    if _fs_client is not None:
        return _fs_client

    settings = get_settings()
    cred_dict = settings.firebase_credentials
    if not cred_dict:
        logger.info("No Firebase service account configured; running with local DB only.")
        return None

    try:
        import firebase_admin
        from firebase_admin import credentials, firestore

        if firebase_admin._DEFAULT_APP_NAME not in firebase_admin._apps:
            cred = credentials.Certificate(cred_dict)
            firebase_admin.initialize_app(cred)
        _fs_client = firestore.client()
        logger.info("Cloud Firestore persistence connected (project=%s).", cred_dict.get("project_id"))
        return _fs_client
    except Exception as exc:
        logger.error("Failed to initialize Firestore: %s", exc)
        return None


def _encode_value(val: Any) -> Any:
    if isinstance(val, datetime):
        return {"kind": "datetime", "v": val.isoformat()}
    if isinstance(val, date):
        return {"kind": "date", "v": val.isoformat()}
    return val


def _decode_value(val: Any) -> Any:
    if isinstance(val, dict) and "kind" in val and "v" in val:
        if val["kind"] == "datetime":
            return datetime.fromisoformat(val["v"])
        if val["kind"] == "date":
            return date.fromisoformat(val["v"])
    return val


def _row_to_dict(obj: Any) -> dict:
    mapper = inspect(type(obj))
    data = {}
    for col in mapper.column_attrs:
        data[col.key] = _encode_value(getattr(obj, col.key))
    return data


def _push_changes_to_firestore(ops: list[tuple[str, str, str, dict | None]]) -> None:
    fs = init_firestore()
    if not fs or not ops:
        return

    try:
        batch = fs.batch()
        count = 0
        for table_name, doc_id, action, data in ops:
            ref = fs.collection(f"erp_{table_name}").document(str(doc_id))
            if action == "delete":
                batch.delete(ref)
            else:
                batch.set(ref, data)
            count += 1
            if count >= 400:
                batch.commit()
                batch = fs.batch()
                count = 0
        if count > 0:
            batch.commit()
    except Exception as exc:
        logger.error("Firestore sync error: %s", exc)


def attach_firestore_sync(session_factory) -> None:
    """Attach SQLAlchemy session lifecycle listeners to sync every commit to Cloud Firestore."""

    @event.listens_for(session_factory, "after_flush")
    def _collect_changes(session: Session, flush_context) -> None:
        if _sync_paused:
            return
        pending = session.info.setdefault("_fs_ops", [])
        for obj in session.new:
            pk = getattr(obj, "id", None)
            if pk is not None:
                pending.append((obj.__tablename__, str(pk), "upsert", _row_to_dict(obj)))
        for obj in session.dirty:
            if session.is_modified(obj, include_collections=False):
                pk = getattr(obj, "id", None)
                if pk is not None:
                    pending.append((obj.__tablename__, str(pk), "upsert", _row_to_dict(obj)))
        for obj in session.deleted:
            pk = getattr(obj, "id", None)
            if pk is not None:
                pending.append((obj.__tablename__, str(pk), "delete", None))

    @event.listens_for(session_factory, "after_commit")
    def _flush_to_firestore(session: Session) -> None:
        ops = session.info.pop("_fs_ops", [])
        if ops and not _sync_paused:
            _push_changes_to_firestore(ops)

    @event.listens_for(session_factory, "after_rollback")
    def _clear_on_rollback(session: Session) -> None:
        session.info.pop("_fs_ops", None)


def sync_all_tables_to_firestore(db: Session, base_metadata) -> int:
    """Full one-time/seed push of all local tables to Cloud Firestore."""
    fs = init_firestore()
    if not fs:
        return 0
    ops = []
    for table in base_metadata.sorted_tables:
        rows = db.execute(table.select()).mappings().all()
        for r in rows:
            doc_id = str(r["id"]) if "id" in r else "_".join(str(v) for v in r.values())
            encoded = {k: _encode_value(v) for k, v in r.items()}
            ops.append((table.name, doc_id, "upsert", encoded))
    _push_changes_to_firestore(ops)
    return len(ops)


def restore_from_firestore(db: Session, base_metadata) -> bool:
    """
    Restores all ERP tables from Cloud Firestore into the local SQLite database
    if the local database is empty (e.g. after a Render redeploy).
    Returns True if data was restored from Firestore.
    """
    global _sync_paused
    fs = init_firestore()
    if not fs:
        return False

    # Check if Firestore already has employees
    emp_docs = list(fs.collection("erp_employees").limit(1).stream())
    if not emp_docs:
        logger.info("Firestore has no existing ERP snapshot yet; will seed fresh and upload.")
        return False

    # Check if local DB already has employees
    local_count = db.execute(text("SELECT COUNT(*) FROM employees")).scalar() or 0
    if local_count > 0:
        return False

    logger.info("Restoring Bagheera's Camp ERP database from Cloud Firestore...")
    _sync_paused = True
    try:
        for table in base_metadata.sorted_tables:
            docs = list(fs.collection(f"erp_{table.name}").stream())
            if not docs:
                continue
            rows_to_insert = []
            valid_cols = {c.name for c in table.columns}
            for doc in docs:
                raw = doc.to_dict() or {}
                row = {k: _decode_value(v) for k, v in raw.items() if k in valid_cols}
                if row:
                    rows_to_insert.append(row)
            if rows_to_insert:
                db.execute(table.insert(), rows_to_insert)
        db.commit()
        logger.info("Successfully restored all tables from Cloud Firestore!")
        return True
    except Exception as exc:
        db.rollback()
        logger.error("Firestore restore failed: %s", exc)
        return False
    finally:
        _sync_paused = False
