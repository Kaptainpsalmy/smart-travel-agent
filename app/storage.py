from __future__ import annotations

import hashlib
import json
import re
import secrets
import string
from pathlib import Path
from typing import Any


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_ROOT = PROJECT_ROOT
MONITORS_DIR = DATA_ROOT / "monitors"
UPLOADS_DIR = DATA_ROOT / "uploaded_docs"
VECTOR_DB_DIR = DATA_ROOT / "vector_memory" / "chroma_data"
MEMORY_DIR = DATA_ROOT / "memory"
PROFILES_DIR = MEMORY_DIR / "profiles"
SUMMARIES_DIR = MEMORY_DIR / "summaries"
BOOKINGS_DIR = MEMORY_DIR / "bookings"
ASSETS_DIR = DATA_ROOT / "assets"


def ensure_data_directories() -> None:
    for path in (
        MONITORS_DIR,
        UPLOADS_DIR,
        VECTOR_DB_DIR,
        PROFILES_DIR,
        SUMMARIES_DIR,
        BOOKINGS_DIR,
        ASSETS_DIR,
    ):
        path.mkdir(parents=True, exist_ok=True)


def sanitize_token(value: str | None, default: str = "default") -> str:
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "-", (value or "").strip())
    cleaned = cleaned.strip("._-")
    return cleaned[:80] or default


def build_collection_name(prefix: str, user_id: str) -> str:
    safe_prefix = sanitize_token(prefix, default="collection")
    safe_user = sanitize_token(user_id, default="traveler")
    return f"{safe_prefix}_{safe_user}"


def generate_reference(prefix: str = "BK", length: int = 6) -> str:
    alphabet = string.ascii_uppercase + string.digits
    token = "".join(secrets.choice(alphabet) for _ in range(length))
    return f"{prefix}{token}"


def build_monitor_path(booking_reference: str) -> Path:
    safe_reference = sanitize_token(booking_reference, default="booking")
    return MONITORS_DIR / f"{safe_reference}.json"


def build_booking_history_path(user_id: str) -> Path:
    safe_user = sanitize_token(user_id, default="traveler")
    return BOOKINGS_DIR / f"{safe_user}.json"


def safe_pdf_filename(filename: str, content: bytes) -> str:
    original = Path(filename or "document.pdf").name
    stem = sanitize_token(Path(original).stem, default="document")
    suffix = Path(original).suffix.lower()
    suffix = ".pdf" if suffix != ".pdf" else suffix
    digest = hashlib.sha256(content).hexdigest()[:12]
    return f"{stem}-{digest}{suffix}"


def write_json_file(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as file:
        json.dump(payload, file, indent=2)


def read_json_file(path: Path, default: Any = None) -> Any:
    if not path.exists():
        return default
    with path.open("r", encoding="utf-8") as file:
        return json.load(file)


def list_json_files(directory: Path) -> list[Path]:
    if not directory.exists():
        return []
    return sorted(
        (path for path in directory.iterdir() if path.suffix.lower() == ".json"),
        key=lambda path: path.name.lower(),
    )


ensure_data_directories()
