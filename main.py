#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Scholar Summit Email Scraper — Rev‑B (Locked 2025‑08‑24)
Cue: SS_RevB_UI_Lock_0824

Single‑file, asset‑driven PyQt6 app with:
- 3‑panel layout (Left URL list, Middle web view, Right data+stats)
- Two‑line middle header: Row1 (Address + Go + Settings ⚙), Row2 (Rule, Site, Open ▾, Detect Count, N, Collect Links)
- Left top: Paste menu + Prefix (50/50 width). Bottom toolbar with exactly 6 buttons: Clear, Load, Next, Previous, Save, Scrape
- Right: “Collected Data”, Data Options ▾ (Export CSV/Excel/Copy), Clear, and Stats block
- Settings (⚙) menu: Theme picker, Admin Panel…, Clear cache, Reload assets, Reset layout, About
- Admin Panel (in‑app dialog) with tabs: Theme, Preferences, Assets & Paths, Diagnostics, About
- Assets: rules/sites and themes are loaded from external JSON files if available, with safe in‑code fallbacks
- Splitter default sizes [320, 900, 360], persisted via QSettings along with Rule/Site/N and preferences
- Link collection is domain‑filtered to selected Site host; enqueues up to N links, with popup count
- Detect Count runs only on listing/TOC pages (site adapters for ScienceDirect + SpringerLink included). Fallback counts filtered links.
- Navigation ALWAYS uses QUrl.fromUserInput via to_qurl(); no raw strings passed to WebEngine

Known constraints
- Email scraping present (regex + mailto), but **phase‑pivot focus** is Detect Count + Collect/Enqueue. Adapters exist for 2/11 sites as a scaffold.
- Themes: uses external styles/themes.qss if provided; otherwise a built‑in dark QSS is applied.

Anchors for future patches (search by name):
  [ANCHOR] IMPORTS
  [ANCHOR] DEFAULTS_RULES_SITES
  [ANCHOR] DEFAULTS_THEMES
  [ANCHOR] DEFAULTS_QSS
  [ANCHOR] HELPERS
  [ANCHOR] SITE_ADAPTERS
  [ANCHOR] URL_LIST_WIDGET
  [ANCHOR] RIGHT_PANEL
  [ANCHOR] ADMIN_PANEL
  [ANCHOR] MAIN_WINDOW
  [ANCHOR] SIGNALS_TOP
  [ANCHOR] SIGNALS_FOOTER
  [ANCHOR] DETECT_COUNT
  [ANCHOR] COLLECT_LINKS
  [ANCHOR] EMAIL_REGEX
  [ANCHOR] APPLY_THEME
  [ANCHOR] ENTRY_POINT
"""

# [ANCHOR] IMPORTS
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import json
import os
import re
import sys
from typing import Dict, List, Optional, Tuple
from core.helpers import to_qurl, EMAIL_REGEX, host_norm, same_host, utc_timestamp   # ANCHOR: HELPERS
from core.settings import settings as app_settings, assets_dir, styles_dir           # ANCHOR: SETTINGS_LOADER
from core.sites import load_rules_sites                                              # ANCHOR: RULES_SITES_LOADER

from PyQt6.QtCore import Qt, QUrl, QSettings, QSize, QTimer
from PyQt6.QtWidgets import (
    QApplication, QWidget, QMainWindow, QSplitter, QListWidget, QListWidgetItem,
    QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QToolButton, QMenu,
    QFileDialog, QMessageBox, QSpinBox, QComboBox, QGroupBox, QTextEdit, QTabWidget,
    QFormLayout, QCheckBox, QGridLayout, QSizePolicy
)
from PyQt6.QtWebEngineWidgets import QWebEngineView


APP_ORG = "ScholarSummit"
APP_NAME = "SS_RevB"
CUE_NAME = "SS_RevB_UI_Lock_0824"

BASE_DIR = Path(getattr(sys, '_MEIPASS', os.getcwd()))  # works with PyInstaller too
ASSETS_DIR = BASE_DIR / "assets"
STYLES_DIR = BASE_DIR / "styles"
RULES_SITES_JSON = ASSETS_DIR / "rules_sites.json"
THEMES_JSON = ASSETS_DIR / "themes.json"
THEMES_QSS = STYLES_DIR / "themes.qss"


# [ANCHOR] DEFAULTS_RULES_SITES
_DEFAULT_RULES_SITES = {
    "rules": {
        "Popular": [
            {"label": "ScienceDirect", "host": "sciencedirect.com", "base_url": "https://www.sciencedirect.com/", "journal_url": "https://www.sciencedirect.com/journal/"},
            {"label": "SpringerLink", "host": "link.springer.com", "base_url": "https://link.springer.com/", "journal_url": "https://link.springer.com/journals"},
            {"label": "Wiley", "host": "onlinelibrary.wiley.com", "base_url": "https://onlinelibrary.wiley.com/", "journal_url": "https://onlinelibrary.wiley.com/journal"},
            {"label": "Taylor & Francis", "host": "tandfonline.com", "base_url": "https://www.tandfonline.com/", "journal_url": "https://www.tandfonline.com/action/showPublications"},
            {"label": "PLOS ONE", "host": "journals.plos.org", "base_url": "https://journals.plos.org/plosone/", "journal_url": "https://journals.plos.org/plosone/browse"},
            {"label": "SAGE Journals", "host": "journals.sagepub.com", "base_url": "https://journals.sagepub.com/", "journal_url": "https://journals.sagepub.com/action/showPublications"},
            {"label": "Oxford Academic", "host": "academic.oup.com", "base_url": "https://academic.oup.com/", "journal_url": "https://academic.oup.com/journals"},
            {"label": "Research Square", "host": "researchsquare.com", "base_url": "https://www.researchsquare.com/", "journal_url": "https://www.researchsquare.com/browse"},
            {"label": "Hindawi", "host": "hindawi.com", "base_url": "https://www.hindawi.com/", "journal_url": "https://www.hindawi.com/journals/"},
            {"label": "ACS Publications", "host": "pubs.acs.org", "base_url": "https://pubs.acs.org/", "journal_url": "https://pubs.acs.org/action/showPublications"},
            {"label": "Cureus", "host": "cureus.com", "base_url": "https://www.cureus.com/", "journal_url": "https://www.cureus.com/journals"}
        ],
        "Aggregators": [
            {"label": "PubMed", "host": "pubmed.ncbi.nlm.nih.gov", "base_url": "https://pubmed.ncbi.nlm.nih.gov/", "journal_url": "https://pubmed.ncbi.nlm.nih.gov/"}
        ]
    }
}


# [ANCHOR] DEFAULTS_THEMES
_DEFAULT_THEMES = {
    "themes": [
        {"name": "Dark", "key": "dark"},
        {"name": "Light", "key": "light"}
    ],
    "default": "dark"
}


# [ANCHOR] DEFAULTS_QSS
_DEFAULT_DARK_QSS = """
/* Minimal dark theme fallback */
QWidget { background: #101317; color: #E6EAF2; font-size: 13px; }
QLineEdit, QTextEdit, QSpinBox, QComboBox, QListWidget, QGroupBox { background: #171B21; border: 1px solid #2A2F38; border-radius: 8px; padding: 6px; }
QToolButton, QPushButton { background: #1C2128; border: 1px solid #2A2F38; border-radius: 10px; padding: 6px 10px; }
QToolButton::menu-indicator { image: none; } /* remove duplicate arrows */
QPushButton:disabled, QToolButton:disabled { background: #15181D; color: #6A737D; border-color: #232830; }
QListWidget::item { padding: 4px 6px; }
QListWidget::item:selected { background: #273040; }
QGroupBox { margin-top: 12px; padding-top: 10px; }
QHeaderView::section { background: #171B21; }
"""


# [ANCHOR] HELPERS
EMAIL_PATTERN = r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"

def to_qurl(url: str) -> QUrl:
    return QUrl.fromUserInput(url or "")

def norm_host(h: str) -> str:
    h = (h or "").lower().strip()
    return h[4:] if h.startswith("www.") else h

@dataclass
class Site:
    label: str
    host: str
    base_url: str
    journal_url: str


def load_json_with_fallback(path: Path, fallback: dict) -> dict:
    try:
        if path.exists():
            with path.open("r", encoding="utf-8") as f:
                return json.load(f)
    except Exception:
        pass
    return json.loads(json.dumps(fallback))


def safe_apply_qss(app: QApplication, themes_meta: dict) -> None:
    # Try external QSS, else fallback to built‑in dark theme
    if THEMES_QSS.exists():
        try:
            qss = THEMES_QSS.read_text(encoding="utf-8")
            app.setStyleSheet(qss)
            return
        except Exception:
            pass
    app.setStyleSheet(_DEFAULT_DARK_QSS)


# [ANCHOR] SITE_ADAPTERS
class SiteAdapter:
    """Base adapter: override for per‑site logic."""
    key = "generic"

    def is_listing_url(self, url: str) -> bool:
        return True  # assume listing unless overridden

    def is_article_url(self, url: str) -> bool:
        return False

    def is_journal_url(self, url: str) -> bool:
        return False

    def detect_page_size_js(self) -> str:
        # return JS that tries to read visible page size controls (25/50/100)
        return (
            "(() => {\n"
            "  const txt = document.body.innerText || '';\n"
            "  const sizes = [100, 50, 25];\n"
            "  for (const s of sizes){ if (txt.includes(String(s))) return s; }\n"
            "  return 0;\n"
            "})()"
        )

    def listing_links_js(self) -> str:
        # generic: return all hrefs on page
        return (
            "(() => {\n"
            "  const a = Array.from(document.querySelectorAll('a[href]')).map(x => x.href);\n"
            "  return Array.from(new Set(a));\n"
            "})()"
        )


class ScienceDirectAdapter(SiteAdapter):
    key = "sciencedirect.com"

    def is_listing_url(self, url: str) -> bool:
        # Treat search and topic listings as listing; article pages include '/science/article/'
        return "/science/article/" not in url

    def is_article_url(self, url: str) -> bool:
        return "/science/article/" in url

    def is_journal_url(self, url: str) -> bool:
        return "/journal/" in url

    def listing_links_js(self) -> str:
        return (
            "(() => {\n"
            "  const sel = [\n"
            "    'a.result-list-title-link',\n"
            "    'a[href*="/science/article/"]',\n"
            "    'a[href*="/journal/"]'\n"
            "  ];\n"
            "  const s = sel.map(q => Array.from(document.querySelectorAll(q))).flat();\n"
            "  const hrefs = s.map(x => x.href);\n"
            "  if (hrefs.length) return Array.from(new Set(hrefs));\n"
            "  return Array.from(new Set(Array.from(document.querySelectorAll('a[href]')).map(a=>a.href)));\n"
            "})()"
        )


class SpringerAdapter(SiteAdapter):
    key = "link.springer.com"

    def is_listing_url(self, url: str) -> bool:
        return "/article/" not in url

    def is_article_url(self, url: str) -> bool:
        return "/article/" in url

    def is_journal_url(self, url: str) -> bool:
        return "/journal/" in url or "/journals" in url

    def listing_links_js(self) -> str:
        return (
            "(() => {\n"
            "  const sel = [\n"
            "    'ol#results-list a.title',\n"
            "    'a[href*="/article/"]',\n"
            "    'a[href*="/journal/"]'\n"
            "  ];\n"
            "  const s = sel.map(q => Array.from(document.querySelectorAll(q))).flat();\n"
            "  const hrefs = s.map(x => x.href);\n"
            "  if (hrefs.length) return Array.from(new Set(hrefs));\n"
            "  return Array.from(new Set(Array.from(document.querySelectorAll('a[href]')).map(a=>a.href)));\n"
            "})()"
        )


ADAPTERS: Dict[str, SiteAdapter] = {
    ScienceDirectAdapter.key: ScienceDirectAdapter(),
    SpringerAdapter.key: SpringerAdapter(),
}


def get_adapter_for_host(host: str) -> SiteAdapter:
    host = norm_host(host)
    for key, adapter in ADAPTERS.items():
        if host.endswith(key):
            return adapter
    return SiteAdapter()


# [ANCHOR] URL_LIST_WIDGET
class URLListWidget(QListWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self._show_ctx)

    def _show_ctx(self, pos):
        menu = QMenu(self)
        act_open = menu.addAction("Open")
        act_copy = menu.addAction("Copy")
        act_remove = menu.addAction("Remove")
        act_remove_all = menu.addAction("Remove All")
        action = menu.exec(self.mapToGlobal(pos))
        if not action:
            return
        if action == act_open:
            self.parent().open_selected_or_first()
        elif action == act_copy:
            items = [i.text() for i in self.selectedItems()] or [self.currentItem().text()] if self.currentItem() else []
            QApplication.clipboard().setText("\n".join(items))
        elif action == act_remove:
            for i in self.selectedItems():
                self.takeItem(self.row(i))
        elif action == act_remove_all:
            self.clear()

    # utilities
    def add_urls(self, urls: List[str]):
        existing = {self.item(i).text().strip() for i in range(self.count())}
        for u in urls:
            su = u.strip()
            if su and su.lower() not in {e.lower() for e in existing}:
                self.addItem(QListWidgetItem(su))
                existing.add(su)

    def to_list(self) -> List[str]:
        return [self.item(i).text().strip() for i in range(self.count())]


# [ANCHOR] RIGHT_PANEL
class RightPanel(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        v = QVBoxLayout(self)
        title = QLabel("Collected Data")
        title.setStyleSheet("font-weight: 600; font-size: 14px;")
        v.addWidget(title)

        # Data list
        self.data_list = QListWidget()
        v.addWidget(self.data_list, 1)

        # Data Options + Clear
        h = QHBoxLayout()
        self.data_opts = QToolButton(text="Data Options")
        self.data_opts.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.data_menu = QMenu(self)
        self.act_export_csv = self.data_menu.addAction("Export CSV…")
        self.act_export_xlsx = self.data_menu.addAction("Export Excel…")
        self.act_copy = self.data_menu.addAction("Copy")
        self.data_opts.setMenu(self.data_menu)

        self.btn_clear = QPushButton("Clear")
        self.btn_clear.clicked.connect(self.data_list.clear)

        h.addWidget(self.data_opts)
        h.addWidget(self.btn_clear)
        h.addStretch(1)
        v.addLayout(h)

        # Stats group
        g = QGroupBox("Stats")
        f = QFormLayout(g)
        self.lbl_data_today = QLabel("0")
        self.lbl_data_session = QLabel("0")
        self.lbl_pages_today = QLabel("0")
        self.lbl_pages_session = QLabel("0")
        f.addRow("Data Collected (Today)", self.lbl_data_today)
        f.addRow("Data Collected (Session)", self.lbl_data_session)
        f.addRow("Pages Visited (Today)", self.lbl_pages_today)
        f.addRow("Pages Visited (Session)", self.lbl_pages_session)
        v.addWidget(g)

        # wire exports
        self.act_copy.triggered.connect(self._copy)
        self.act_export_csv.triggered.connect(self._export_csv)
        self.act_export_xlsx.triggered.connect(self._export_xlsx)

    def add_emails(self, emails: List[str]):
        existed = {self.data_list.item(i).text().strip().lower() for i in range(self.data_list.count())}
        new = 0
        for e in emails:
            se = e.strip()
            if se and se.lower() not in existed:
                self.data_list.addItem(se)
                existed.add(se.lower())
                new += 1
        if new:
            self._inc_stat(self.lbl_data_today, new)
            self._inc_stat(self.lbl_data_session, new)

    def _inc_stat(self, label: QLabel, inc: int):
        try:
            cur = int(label.text())
        except Exception:
            cur = 0
        label.setText(str(cur + inc))

    def inc_pages(self, inc=1):
        self._inc_stat(self.lbl_pages_today, inc)
        self._inc_stat(self.lbl_pages_session, inc)

    def _copy(self):
        items = [self.data_list.item(i).text() for i in range(self.data_list.count())]
        QApplication.clipboard().setText("\n".join(items))

    def _export_csv(self):
        path, _ = QFileDialog.getSaveFileName(self, "Export CSV", "emails.csv", "CSV Files (*.csv)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            f.write("email\n")
            for i in range(self.data_list.count()):
                f.write(self.data_list.item(i).text() + "\n")
        QMessageBox.information(self, "Export", f"Saved {self.data_list.count()} rows to {path}")

    def _export_xlsx(self):
        try:
            import xlsxwriter  # optional
        except Exception:
            QMessageBox.warning(self, "Export Excel", "xlsxwriter not installed. Run: pip install xlsxwriter")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export Excel", "emails.xlsx", "Excel Files (*.xlsx)")
        if not path:
            return
        wb = xlsxwriter.Workbook(path)
        ws = wb.add_worksheet("emails")
        ws.write(0, 0, "email")
        for i in range(self.data_list.count()):
            ws.write(i+1, 0, self.data_list.item(i).text())
        wb.close()
        QMessageBox.information(self, "Export", f"Saved {self.data_list.count()} rows to {path}")


# [ANCHOR] ADMIN_PANEL
class AdminPanel(QTabWidget):
    def __init__(self, main: 'MainWindow'):
        super().__init__(main)
        self.main = main
        self.setWindowTitle("Admin Panel — Scholar Summit")
        self.setMinimumSize(QSize(720, 520))

        # Tabs
        self._tab_theme = QWidget(); self.addTab(self._tab_theme, "Theme")
        self._tab_prefs = QWidget(); self.addTab(self._tab_prefs, "Preferences")
        self._tab_assets = QWidget(); self.addTab(self._tab_assets, "Assets & Paths")
        self._tab_diag = QWidget(); self.addTab(self._tab_diag, "Diagnostics")
        self._tab_about = QWidget(); self.addTab(self._tab_about, "About")

        self._build_theme_tab()
        self._build_prefs_tab()
        self._build_assets_tab()
        self._build_diag_tab()
        self._build_about_tab()

    def _build_theme_tab(self):
        v = QVBoxLayout(self._tab_theme)
        info = QLabel("Select a theme and apply. External styles/themes.qss overrides fallback dark theme.")
        v.addWidget(info)
        h = QHBoxLayout()
        self.cmb_theme = QComboBox()
        for t in self.main.themes_meta.get("themes", []):
            self.cmb_theme.addItem(t.get("name", "?"), t)
        # default selection
        def_key = self.main.themes_meta.get("default", "dark")
        idx = 0
        for i in range(self.cmb_theme.count()):
            if self.cmb_theme.itemData(i).get("key") == def_key:
                idx = i; break
        self.cmb_theme.setCurrentIndex(idx)
        btn_apply = QPushButton("Apply Theme")
        btn_apply.clicked.connect(lambda: self.main.apply_theme(self.cmb_theme.currentData().get("key")))
        h.addWidget(QLabel("Theme:"))
        h.addWidget(self.cmb_theme)
        h.addWidget(btn_apply)
        h.addStretch(1)
        v.addLayout(h)

    def _build_prefs_tab(self):
        v = QVBoxLayout(self._tab_prefs)
        form = QFormLayout()
        self.chk_emails_only = QCheckBox("Show emails‑only in right panel (exports still include all fields in future)")
        self.chk_same_host = QCheckBox("Domain‑filter collected links to selected Site host")
        self.chk_enqueue_prompt = QCheckBox("Show popup after enqueue")
        self.spn_default_n = QSpinBox(); self.spn_default_n.setRange(1, 5000); self.spn_default_n.setValue(50)
        self.cmb_link_mode = QComboBox(); self.cmb_link_mode.addItems(["Articles", "Journals", "Both"])  # future use
        form.addRow(self.chk_emails_only)
        form.addRow(self.chk_same_host)
        form.addRow(self.chk_enqueue_prompt)
        form.addRow("Default N:", self.spn_default_n)
        form.addRow("Collect Mode:", self.cmb_link_mode)
        v.addLayout(form)
        # load settings
        s = self.main.settings
        self.chk_emails_only.setChecked(s.value("pref/emails_only", True, bool))
        self.chk_same_host.setChecked(s.value("pref/same_host", True, bool))
        self.chk_enqueue_prompt.setChecked(s.value("pref/enqueue_prompt", True, bool))
        self.spn_default_n.setValue(int(s.value("pref/default_n", 50)))
        self.cmb_link_mode.setCurrentText(s.value("pref/link_mode", "Both"))

        h = QHBoxLayout()
        btn_save = QPushButton("Save Preferences")
        btn_save.clicked.connect(self._save_prefs)
        h.addStretch(1)
        h.addWidget(btn_save)
        v.addLayout(h)

    def _save_prefs(self):
        s = self.main.settings
        s.setValue("pref/emails_only", self.chk_emails_only.isChecked())
        s.setValue("pref/same_host", self.chk_same_host.isChecked())
        s.setValue("pref/enqueue_prompt", self.chk_enqueue_prompt.isChecked())
        s.setValue("pref/default_n", self.spn_default_n.value())
        s.setValue("pref/link_mode", self.cmb_link_mode.currentText())
        QMessageBox.information(self, "Preferences", "Saved.")

    def _build_assets_tab(self):
        v = QVBoxLayout(self._tab_assets)
        v.addWidget(QLabel("External asset paths. If present, they override built‑in fallbacks."))
        form = QFormLayout()
        form.addRow("rules_sites.json", QLabel(str(RULES_SITES_JSON)))
        form.addRow("themes.json", QLabel(str(THEMES_JSON)))
        form.addRow("themes.qss", QLabel(str(THEMES_QSS)))
        v.addLayout(form)
        self.txt_rules_preview = QTextEdit(); self.txt_rules_preview.setReadOnly(True)
        self.txt_rules_preview.setPlaceholderText("Rules/Sites preview…")
        v.addWidget(self.txt_rules_preview, 1)
        # Load preview
        try:
            pretty = json.dumps(self.main.rules_sites, indent=2)
        except Exception:
            pretty = "{}"
        self.txt_rules_preview.setPlainText(pretty)

    def _build_diag_tab(self):
        v = QVBoxLayout(self._tab_diag)
        self.txt_diag = QTextEdit(); self.txt_diag.setReadOnly(True)
        v.addWidget(self.txt_diag, 1)
        self._log_diag("Cue: " + CUE_NAME)
        self._log_diag("Adapters: " + ", ".join(sorted(ADAPTERS.keys())))

    def _build_about_tab(self):
        v = QVBoxLayout(self._tab_about)
        v.addWidget(QLabel(f"Scholar Summit Email Scraper\nRev‑B UI ({CUE_NAME})\n© 2025"))
        v.addStretch(1)

    def _log_diag(self, msg: str):
        self.txt_diag.append(msg)


# [ANCHOR] MAIN_WINDOW
class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"Scholar Summit Email Scraper — Rev‑B ({CUE_NAME})")
        self.settings = QSettings(APP_ORG, APP_NAME)

        # Load assets
        self.rules_sites = load_json_with_fallback(RULES_SITES_JSON, _DEFAULT_RULES_SITES)
        self.themes_meta = load_json_with_fallback(THEMES_JSON, _DEFAULT_THEMES)

        # central splitter
        central = QWidget(self)
        self.setCentralWidget(central)
        vmain = QVBoxLayout(central)

        # Row 1: Address + Go + Settings (gear at top‑right, single‑line)
        h1 = QHBoxLayout()
        self.txt_address = QLineEdit(); self.txt_address.setPlaceholderText("Enter URL and press Go…")
        self.btn_go = QPushButton("Go")
        self.btn_go.setMinimumWidth(60)
        h1.addWidget(self.txt_address, 1)
        h1.addWidget(self.btn_go)
        # spacer and settings gear aligned right
        h1.addStretch(1)
        self.btn_settings = QToolButton(text="⚙")  # no wrapping label
        self.btn_settings.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.menu_settings = QMenu(self)
        # Theme submenu
        theme_menu = self.menu_settings.addMenu("Theme")
        for t in self.themes_meta.get("themes", []):
            act = theme_menu.addAction(t.get("name", "?"))
            act.triggered.connect(lambda _=False, key=t.get("key"): self.apply_theme(key))
        self.menu_settings.addSeparator()
        self.act_admin_panel = self.menu_settings.addAction("Admin Panel…")
        self.menu_settings.addSeparator()
        self.act_clear_cache = self.menu_settings.addAction("Clear cache")
        self.act_reload_assets = self.menu_settings.addAction("Reload assets")
        self.act_reset_layout = self.menu_settings.addAction("Reset layout")
        self.menu_settings.addSeparator()
        self.act_about = self.menu_settings.addAction("About")
        self.btn_settings.setMenu(self.menu_settings)
        h1.addWidget(self.btn_settings)

        vmain.addLayout(h1)

        # Row 2: Rule, Site, Open ▾, Detect Count, N, Collect Links
        h2 = QHBoxLayout()
        self.cmb_rule = QComboBox(); self.cmb_site = QComboBox()
        self.cmb_rule.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.cmb_site.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        h2.addWidget(QLabel("Rule:"))
        h2.addWidget(self.cmb_rule)
        h2.addWidget(QLabel("Site:"))
        h2.addWidget(self.cmb_site)

        self.btn_open = QToolButton(text="Open")
        self.btn_open.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.menu_open = QMenu(self)
        self.act_open_page = self.menu_open.addAction("Open Page")
        self.act_open_journal = self.menu_open.addAction("Open Journal")
        self.btn_open.setMenu(self.menu_open)
        h2.addWidget(self.btn_open)

        self.btn_detect = QPushButton("Detect Count")
        h2.addWidget(self.btn_detect)

        h2.addWidget(QLabel("N:"))
        self.spn_n = QSpinBox(); self.spn_n.setRange(1, 5000); self.spn_n.setValue(int(self.settings.value("pref/default_n", 50)))
        h2.addWidget(self.spn_n)

        self.btn_collect = QPushButton("Collect Links")
        h2.addWidget(self.btn_collect)
        h2.addStretch(1)

        vmain.addLayout(h2)

        # Body: 3‑panel splitter
        self.split = QSplitter(Qt.Orientation.Horizontal)
        self.split.setChildrenCollapsible(False)
        vmain.addWidget(self.split, 1)

        # Left panel
        left = QWidget(); vl = QVBoxLayout(left)
        # top toolbar: Paste (menu) + Prefix (50/50)
        row = QHBoxLayout()
        self.btn_paste = QToolButton(text="Paste")
        self.btn_paste.setPopupMode(QToolButton.ToolButtonPopupMode.MenuButtonPopup)
        self.menu_paste = QMenu(self)
        self.act_paste_clip = self.menu_paste.addAction("Paste")
        self.act_split_lines = self.menu_paste.addAction("Split clipboard → lines")
        self.act_dedup = self.menu_paste.addAction("De‑dup list")
        self.act_import = self.menu_paste.addAction("Import URLs from file…")
        self.btn_paste.setMenu(self.menu_paste)
        row.addWidget(self.btn_paste, 1)
        self.txt_prefix = QLineEdit(); self.txt_prefix.setPlaceholderText("(optional prefix)")
        row.addWidget(self.txt_prefix, 1)
        vl.addLayout(row)

        vl.addWidget(QLabel("URL List"))
        self.list_urls = URLListWidget()
        vl.addWidget(self.list_urls, 1)

        # bottom toolbar: exactly 6 buttons in two lines (grid 2x3)
        grid = QGridLayout()
        self.btn_clear = QPushButton("Clear")
        self.btn_load = QPushButton("Load")  # open selected/first URL in webview
        self.btn_next = QPushButton("Next")
        self.btn_prev = QPushButton("Previous")
        self.btn_save_list = QPushButton("Save")  # save URL list to file
        self.btn_scrape = QPushButton("Scrape")   # scrape emails from current page
        for b in [self.btn_clear, self.btn_load, self.btn_next, self.btn_prev, self.btn_save_list, self.btn_scrape]:
            b.setMinimumHeight(28)
        grid.addWidget(self.btn_clear, 0, 0)
        grid.addWidget(self.btn_load, 0, 1)
        grid.addWidget(self.btn_next, 0, 2)
        grid.addWidget(self.btn_prev, 1, 0)
        grid.addWidget(self.btn_save_list, 1, 1)
        grid.addWidget(self.btn_scrape, 1, 2)
        vl.addLayout(grid)

        self.split.addWidget(left)

        # Middle panel: web view
        mid = QWidget(); vm = QVBoxLayout(mid)
        self.web = QWebEngineView()
        vm.addWidget(self.web, 1)
        self.split.addWidget(mid)

        # Right panel
        self.right = RightPanel()
        self.split.addWidget(self.right)

        # splitter default sizes and restore
        def_sizes = [320, 900, 360]
        self.split.setSizes(self._restore_sizes(def_sizes))

        # populate rules/sites
        self._populate_rules_and_sites()
        self._restore_rule_site_selection()

        # Signals
        self._wire_signals()

        # initial page
        self.navigate("https://www.google.com/")

        # counters
        self._pages_today = 0
        self._pages_session = int(self.right.lbl_pages_session.text())

    def _restore_sizes(self, default_sizes: List[int]) -> List[int]:
        stored = self.settings.value("ui/split_sizes")
        if isinstance(stored, list) and len(stored) == 3:
            try:
                return [int(x) for x in stored]
            except Exception:
                pass
        return default_sizes

    def closeEvent(self, event):
        self.settings.setValue("ui/split_sizes", self.split.sizes())
        self.settings.setValue("ui/rule", self.cmb_rule.currentText())
        self.settings.setValue("ui/site", self.cmb_site.currentText())
        self.settings.setValue("ui/n", self.spn_n.value())
        super().closeEvent(event)

    def _populate_rules_and_sites(self):
        self.cmb_rule.clear()
        for rule in self.rules_sites.get("rules", {}).keys():
            self.cmb_rule.addItem(rule)
        self._populate_sites_for_rule(self.cmb_rule.currentText())

    def _populate_sites_for_rule(self, rule: str):
        self.cmb_site.clear()
        sites = self.rules_sites.get("rules", {}).get(rule, [])
        for s in sites:
            self.cmb_site.addItem(s.get("label", "?"), s)

    def _restore_rule_site_selection(self):
        rule = self.settings.value("ui/rule", "Popular")
        i = self.cmb_rule.findText(rule)
        if i >= 0:
            self.cmb_rule.setCurrentIndex(i)
        self._populate_sites_for_rule(self.cmb_rule.currentText())
        site_label = self.settings.value("ui/site", None)
        if site_label:
            j = self.cmb_site.findText(site_label)
            if j >= 0:
                self.cmb_site.setCurrentIndex(j)
        # N
        try:
            self.spn_n.setValue(int(self.settings.value("ui/n", self.spn_n.value())))
        except Exception:
            pass
        self._update_open_menu()

    def _wire_signals(self):
        # [ANCHOR] SIGNALS_TOP
        self.btn_go.clicked.connect(lambda: self.navigate(self.txt_address.text()))
        self.txt_address.returnPressed.connect(lambda: self.navigate(self.txt_address.text()))
        self.cmb_rule.currentTextChanged.connect(self._on_rule_changed)
        self.cmb_site.currentIndexChanged.connect(lambda _: self._update_open_menu())
        self.act_open_page.triggered.connect(self._open_page)
        self.act_open_journal.triggered.connect(self._open_journal)
        self.btn_detect.clicked.connect(self._detect_count)
        self.btn_collect.clicked.connect(self._collect_links)
        self.web.loadFinished.connect(self._on_load_finished)

        # Settings menu
        self.act_admin_panel.triggered.connect(self._open_admin_panel)
        self.act_clear_cache.triggered.connect(self._clear_cache)
        self.act_reload_assets.triggered.connect(self._reload_assets)
        self.act_reset_layout.triggered.connect(self._reset_layout)
        self.act_about.triggered.connect(lambda: QMessageBox.information(self, "About", f"{CUE_NAME}\nRev‑B UI shell with Admin Panel and assets.\nAdapters: {', '.join(sorted(ADAPTERS.keys()))}"))

        # Left panel
        # [ANCHOR] SIGNALS_FOOTER
        self.btn_clear.clicked.connect(self.list_urls.clear)
        self.btn_load.clicked.connect(self.open_selected_or_first)
        self.btn_next.clicked.connect(self.go_next_in_list)
        self.btn_prev.clicked.connect(self.go_prev_in_list)
        self.btn_save_list.clicked.connect(self._save_url_list)
        self.btn_scrape.clicked.connect(self._scrape_current_page_emails)

        # Paste menu
        self.act_paste_clip.triggered.connect(self._paste_clipboard)
        self.act_split_lines.triggered.connect(self._split_clipboard_lines)
        self.act_dedup.triggered.connect(self._dedup_list)
        self.act_import.triggered.connect(self._import_urls)

    def navigate(self, url: str):
        q = to_qurl(url)
        if q.isEmpty():
            return
        self.web.load(q)
        self.txt_address.setText(q.toString())

    def _on_rule_changed(self, rule: str):
        self._populate_sites_for_rule(rule)
        self._update_open_menu()

    def _update_open_menu(self):
        data = self.cmb_site.currentData()
        if not data:
            return
        self.act_open_page.setText(f"Open {data.get('label', 'Page')}")
        self.act_open_journal.setText("Open Journal")

    def _open_page(self):
        data = self.cmb_site.currentData() or {}
        self.navigate(data.get("base_url", "https://www.google.com/"))

    def _open_journal(self):
        data = self.cmb_site.currentData() or {}
        j = data.get("journal_url") or data.get("base_url")
        self.navigate(j)

    def _clear_cache(self):
        try:
            self.web.page().profile().clearHttpCache()
            QMessageBox.information(self, "Cache", "HTTP cache cleared.")
        except Exception as e:
            QMessageBox.warning(self, "Cache", f"Unable to clear cache: {e}")

    def _reload_assets(self):
        self.rules_sites = load_json_with_fallback(RULES_SITES_JSON, _DEFAULT_RULES_SITES)
        self.themes_meta = load_json_with_fallback(THEMES_JSON, _DEFAULT_THEMES)
        self._populate_rules_and_sites()
        self._restore_rule_site_selection()
        QMessageBox.information(self, "Assets", "Reloaded rules/sites & themes metadata.")

    def _reset_layout(self):
        self.split.setSizes([320, 900, 360])
        QMessageBox.information(self, "Layout", "Splitter layout reset.")

    def _open_admin_panel(self):
        dlg = AdminPanel(self)
        dlg.show()
        dlg.raise_(); dlg.activateWindow()

    def _on_load_finished(self, ok: bool):
        if ok:
            self.right.inc_pages(1)

    # Footer actions
    def open_selected_or_first(self):
        item = self.list_urls.currentItem() or (self.list_urls.item(0) if self.list_urls.count() else None)
        if not item:
            return
        self.navigate(item.text())

    def go_next_in_list(self):
        row = self.list_urls.currentRow()
        if row < 0 and self.list_urls.count():
            self.list_urls.setCurrentRow(0)
            self.open_selected_or_first(); return
        if row + 1 < self.list_urls.count():
            self.list_urls.setCurrentRow(row + 1)
            self.open_selected_or_first()

    def go_prev_in_list(self):
        row = self.list_urls.currentRow()
        if row > 0:
            self.list_urls.setCurrentRow(row - 1)
            self.open_selected_or_first()

    def _save_url_list(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save URL List", "urls.txt", "Text Files (*.txt)")
        if not path:
            return
        with open(path, "w", encoding="utf-8") as f:
            for u in self.list_urls.to_list():
                f.write(u + "\n")
        QMessageBox.information(self, "Save", f"Saved {self.list_urls.count()} URLs to {path}")

    def _paste_clipboard(self):
        text = QApplication.clipboard().text()
        if not text:
            return
        prefix = self.txt_prefix.text().strip()
        urls = []
        for line in text.splitlines():
            s = (prefix + line.strip()) if prefix else line.strip()
            if s:
                urls.append(s)
        self.list_urls.add_urls(urls)

    def _split_clipboard_lines(self):
        text = QApplication.clipboard().text()
        if not text:
            return
        urls = [x.strip() for x in re.split(r"[\s,]+", text) if x.strip().startswith("http")]
        self.list_urls.add_urls(urls)

    def _dedup_list(self):
        uniq = []
        seen = set()
        for u in self.list_urls.to_list():
            k = u.strip().lower()
            if k not in seen:
                uniq.append(u); seen.add(k)
        self.list_urls.clear(); self.list_urls.add_urls(uniq)

    def _import_urls(self):
        path, _ = QFileDialog.getOpenFileName(self, "Import URLs", "", "Text Files (*.txt)")
        if not path:
            return
        try:
            with open(path, "r", encoding="utf-8") as f:
                lines = [x.strip() for x in f if x.strip()]
            self.list_urls.add_urls(lines)
        except Exception as e:
            QMessageBox.warning(self, "Import", f"Failed: {e}")

    # [ANCHOR] DETECT_COUNT
    def _detect_count(self):
        """Runs site adapter JS if listing page; updates N. Fallback: count filtered links."""
        data = self.cmb_site.currentData() or {}
        host = norm_host(data.get("host", ""))
        adapter = get_adapter_for_host(host)
        cur_url = self.web.url().toString()
        if not adapter.is_listing_url(cur_url):
            QMessageBox.information(self, "Detect Count", "This looks like an article page. Detection runs only on listing pages.")
            return

        js = adapter.detect_page_size_js()
        def after_js(val):
            try:
                n = int(val)
            except Exception:
                n = 0
            if n > 0:
                self.spn_n.setValue(n)
            else:
                # Fallback: count domain‑filtered links on page
                self._collect_links(detect_only=True)
        self.web.page().runJavaScript(js, after_js)

    # [ANCHOR] COLLECT_LINKS
    def _collect_links(self, detect_only: bool=False):
        data = self.cmb_site.currentData() or {}
        host = norm_host(data.get("host", ""))
        adapter = get_adapter_for_host(host)
        js = adapter.listing_links_js()
        
        def after_js(result):
            hrefs = result or []
            # domain filter
            same_host_only = self.settings.value("pref/same_host", True, bool)
            filtered = []
            for h in hrefs:
                try:
                    q = QUrl(h)
                    hhost = norm_host(q.host())
                    if (not same_host_only) or hhost.endswith(host):
                        filtered.append(q.toString())
                except Exception:
                    pass

            # Tag [A]/[J]
            tagged = []
            for u in filtered:
                tag = ""
                if adapter.is_article_url(u): tag = "[A] "
                elif adapter.is_journal_url(u): tag = "[J] "
                tagged.append(tag + u)

            # Enqueue up to N
            n = self.spn_n.value()
            to_add = tagged[:n] if not detect_only else tagged
            if detect_only:
                self.spn_n.setValue(max(1, min(5000, len(to_add))))
                QMessageBox.information(self, "Detect Count", f"Visible filtered links: {len(to_add)}")
                return

            before = self.list_urls.count()
            self.list_urls.add_urls(to_add)
            added = self.list_urls.count() - before
            if self.settings.value("pref/enqueue_prompt", True, bool):
                QMessageBox.information(self, "Collect Links", f"Added {added} / {len(tagged)} links (domain‑filtered to {host}).")

        self.web.page().runJavaScript(js, after_js)

    # Email scrape (basic regex over page)
    def _scrape_current_page_emails(self):
        # [ANCHOR] EMAIL_REGEX
        js = """
        (() => {
          const mailtos = Array.from(document.querySelectorAll('a[href^="mailto:"]')).map(a => a.getAttribute('href').replace(/^mailto:/i,''));
          const txt = document.documentElement.innerText || '';
          return { mailtos, txt };
        })()
        """
        def after_js(obj):
            mailtos = obj.get('mailtos', []) if isinstance(obj, dict) else []
            txt = obj.get('txt', '') if isinstance(obj, dict) else ''
            regex = re.compile(EMAIL_PATTERN)
            found = set()
            for m in mailtos:
                m = m.strip()
                if m:
                    found.add(m)
            for m in regex.findall(txt):
                found.add(m)
            emails = sorted(found)
            if emails:
                self.right.add_emails(emails)
                QMessageBox.information(self, "Scrape", f"Found {len(emails)} emails on this page.")
            else:
                QMessageBox.information(self, "Scrape", "No emails found on this page.")
        self.web.page().runJavaScript(js, after_js)

    # Theme
    def apply_theme(self, key: str):
        # [ANCHOR] APPLY_THEME
        # Persist chosen theme key
        self.settings.setValue("theme/key", key)
        safe_apply_qss(QApplication.instance(), self.themes_meta)


# [ANCHOR] ENTRY_POINT
def main():
    app = QApplication(sys.argv)
    # Apply theme early
    themes_meta = load_json_with_fallback(THEMES_JSON, _DEFAULT_THEMES)
    safe_apply_qss(app, themes_meta)

    w = MainWindow()
    w.resize(1440, 860)
    w.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
