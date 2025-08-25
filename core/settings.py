# ─────────────────────────────────────────────────────────────────────────────
# FILE: core/settings.py
# ─────────────────────────────────────────────────────────────────────────────
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict
from PyQt6.QtCore import QSettings

APP_ORG = "ScholarSummit"
APP_NAME = "SS_Scraper_RevB"

def settings() -> QSettings:
    # ANCHOR: SETTINGS_LOADER
    s = QSettings(APP_ORG, APP_NAME)
    return s

def project_root() -> Path:
    return Path(__file__).resolve().parents[1]

def assets_dir() -> Path:
    return project_root() / "assets"

def styles_dir() -> Path:
    return project_root() / "styles"

def load_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)

def save_json(path: Path, data: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)