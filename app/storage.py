import copy
import json
import os
import threading
from pathlib import Path

from app.config import DATA_DIR, STORE_FILE, DEFAULT_APP_CONFIG
from app.seed_data import DEFAULT_JD, DEFAULT_CANDIDATES

_store_lock = threading.Lock()


def _ensure_data_dir() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)


def default_store() -> dict:
    return {
        "store_revision": 1,
        "candidates": copy.deepcopy(DEFAULT_CANDIDATES),
        "active_jd": copy.deepcopy(DEFAULT_JD),
        "app_config": copy.deepcopy(DEFAULT_APP_CONFIG),
        "onboarding": {},
    }


def load_store() -> dict:
    _ensure_data_dir()
    with _store_lock:
        if not STORE_FILE.exists():
            store = default_store()
            _write_store_unlocked(store)
            return copy.deepcopy(store)
        with STORE_FILE.open(encoding="utf-8") as f:
            data = json.load(f)
        base = default_store()
        base.update(data)
        if "store_revision" not in base:
            base["store_revision"] = 1
        return copy.deepcopy(base)


def _write_store_unlocked(store: dict) -> None:
    _ensure_data_dir()
    tmp = STORE_FILE.with_suffix(".json.tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(store, f, indent=2)
    os.replace(tmp, STORE_FILE)


def save_store(store: dict) -> None:
    with _store_lock:
        _write_store_unlocked(store)


def reset_store() -> dict:
    with _store_lock:
        revision = 1
        if STORE_FILE.exists():
            try:
                with STORE_FILE.open(encoding="utf-8") as f:
                    revision = int(json.load(f).get("store_revision", 0)) + 1
            except (json.JSONDecodeError, OSError, TypeError, ValueError):
                revision = 1
        store = default_store()
        store["store_revision"] = revision
        _write_store_unlocked(store)
        return copy.deepcopy(store)


def get_onboarding(store: dict, email: str) -> dict:
    key = email.lower()
    if key not in store["onboarding"]:
        store["onboarding"][key] = {
            "tasks": [
                {"id": 1, "label": "Sign Offer Agreement Letter", "checked": True},
                {"id": 2, "label": "Upload Digital Government ID Card", "checked": False},
                {"id": 3, "label": "Review Code of Conduct Handbook", "checked": False},
                {"id": 4, "label": "Complete Bank Direct Deposit Details", "checked": False},
            ],
            "documents": [
                {
                    "name": "Signed_Offer_Letter.pdf",
                    "size": "1.2 MB",
                    "date": "2026-06-05",
                    "status": "Approved",
                }
            ],
        }
        save_store(store)
    return store["onboarding"][key]
