# ─────────────────────────────────────────────────────────────────────────────
# FILE: core/helpers.py
# ─────────────────────────────────────────────────────────────────────────────
from __future__ import annotations

import re
from datetime import datetime, timezone
from urllib.parse import urlparse
from PyQt6.QtCore import QUrl

# ANCHOR: EMAIL_REGEX
EMAIL_REGEX = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")

def to_qurl(url: str) -> QUrl:
    """Always convert strings to QUrl safely before WebEngine loads."""
    return QUrl.fromUserInput(url or "")

def utc_timestamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

def host_norm(url: str) -> str:
    """Normalize host for same‑domain checks (strip www.)."""
    try:
        netloc = urlparse(url).netloc.lower()
        return netloc[4:] if netloc.startswith("www.") else netloc
    except Exception:
        return ""

def same_host(a: str, b: str) -> bool:
    return host_norm(a) == host_norm(b)