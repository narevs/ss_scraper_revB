# ─────────────────────────────────────────────────────────────────────────────
# FILE: core/sites.py
# ─────────────────────────────────────────────────────────────────────────────
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List, Any
from .settings import assets_dir, load_json

@dataclass
class SiteEntry:
    label: str
    host: str
    base_url: str
    journal_url: str | None = None
    notes: str | None = None

@dataclass
class RuleGroup:
    name: str
    sites: List[SiteEntry]

def _fallback_rules() -> Dict[str, Any]:
    # Minimal “Popular” fallback with our 11 targets
    return {
        "rules": {
            "Popular": [
                {"label":"ScienceDirect","host":"sciencedirect.com","base_url":"https://www.sciencedirect.com/","journal_url":"https://www.sciencedirect.com/journal/"},
                {"label":"SpringerLink","host":"link.springer.com","base_url":"https://link.springer.com/","journal_url":"https://link.springer.com/journals"},
                {"label":"Wiley","host":"onlinelibrary.wiley.com","base_url":"https://onlinelibrary.wiley.com/"},
                {"label":"Taylor & Francis","host":"tandfonline.com","base_url":"https://www.tandfonline.com/"},
                {"label":"PLOS ONE","host":"journals.plos.org","base_url":"https://journals.plos.org/plosone/"},
                {"label":"SAGE Journals","host":"journals.sagepub.com","base_url":"https://journals.sagepub.com/"},
                {"label":"Oxford Academic","host":"academic.oup.com","base_url":"https://academic.oup.com/"},
                {"label":"Research Square","host":"researchsquare.com","base_url":"https://www.researchsquare.com/"},
                {"label":"Hindawi","host":"hindawi.com","base_url":"https://www.hindawi.com/"},
                {"label":"ACS Publications","host":"pubs.acs.org","base_url":"https://pubs.acs.org/"},
                {"label":"Cureus","host":"cureus.com","base_url":"https://www.cureus.com/"},
            ]
        }
    }

def load_rules_sites() -> List[RuleGroup]:
    # ANCHOR: RULES_SITES_LOADER
    path = assets_dir() / "rules_sites.json"
    data = load_json(path) or _fallback_rules()
    groups: List[RuleGroup] = []
    for group_name, items in data.get("rules", {}).items():
        sites = [SiteEntry(**i) for i in items]
        groups.append(RuleGroup(name=group_name, sites=sites))
    return groups