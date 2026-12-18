from __future__ import annotations

import csv
from dataclasses import dataclass
import json
import os
from pathlib import Path
import time
from typing import Dict, List, Optional
from urllib.error import URLError
from urllib.request import Request, urlopen

from sim.roster import CSV_COLUMNS


@dataclass
class NewsItem:
    published_utc: str
    category: str
    headline: str
    team: str
    source: str


@dataclass
class CollegeProspect:
    player_id: str
    name: str
    school: str
    conference: str
    role: str
    portal_status: str
    pnr_xppp: float
    turnover_rate: float
    read_accuracy: float
    injury_risk_pct: float


@dataclass
class AcademyProspect:
    prospect_id: str
    name: str
    cohort: str
    role: str
    ovr: float
    potential: float
    read_accuracy: float
    turnover_rate: float
    cleared_for_contact: bool = True


def load_feed_with_cache(
    feed_url: Optional[str],
    cache_path: str | Path = "data/online_cache.json",
    offline_mode: bool = True,
    timeout_sec: float = 4.0,
    auth_token: Optional[str] = None,
    ttl_seconds: int = 900,
) -> Dict[str, object]:
    cache_file = Path(cache_path)
    if not offline_mode and feed_url:
        try:
            token = auth_token or os.environ.get("STRATOS_FEED_TOKEN", "").strip()
            headers = {"Accept": "application/json"}
            if token:
                headers["Authorization"] = f"Bearer {token}"
            req = Request(feed_url, headers=headers)
            with urlopen(req, timeout=timeout_sec) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            cache_file.parent.mkdir(parents=True, exist_ok=True)
            cache_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")
            return {"status": "live", "data": payload}
        except (URLError, TimeoutError, ValueError, OSError) as exc:
            fallback = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
            return {"status": "cached_fallback", "error": str(exc), "data": fallback}

    fallback = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {
        "news": [], "college_rosters": [], "academy": [],
    }
    age_sec = int(time.time() - cache_file.stat().st_mtime) if cache_file.exists() else None
    return {"status": "offline_snapshot", "cache_age_sec": age_sec, "ttl_seconds": ttl_seconds, "data": fallback}


def parse_news_items(payload: Dict[str, object], category: str = "all") -> List[NewsItem]:
    raw_items = payload.get("news", [])
    if not isinstance(raw_items, list):
        return []
    return [
        NewsItem(
            published_utc=str(r.get("published_utc", "")),
            category=str(r.get("category", "news")),
            headline=str(r.get("headline", "")),
            team=str(r.get("team", "")),
            source=str(r.get("source", "")),
        )
        for r in raw_items
        if isinstance(r, dict) and (category == "all" or str(r.get("category", "news")) == category)
    ]


def parse_college_prospects(payload: Dict[str, object]) -> List[CollegeProspect]:
    raw_items = payload.get("college_rosters", [])
    if not isinstance(raw_items, list):
        return []
    return [
        CollegeProspect(
            player_id=str(r.get("player_id", "")),
            name=str(r.get("name", "")),
            school=str(r.get("school", "")),
            conference=str(r.get("conference", "")),
            role=str(r.get("role", "spacer")),
            portal_status=str(r.get("portal_status", "Enrolled")),
            pnr_xppp=float(r.get("pnr_xppp", 1.20)),
            turnover_rate=float(r.get("turnover_rate", 0.12)),
            read_accuracy=float(r.get("read_accuracy", 0.74)),
            injury_risk_pct=float(r.get("injury_risk_pct", 12.0)),
        )
        for r in raw_items if isinstance(r, dict)
    ]


def parse_academy_prospects(payload: Dict[str, object]) -> List[AcademyProspect]:
    raw_items = payload.get("academy", [])
    if not isinstance(raw_items, list):
        return []
    return [
        AcademyProspect(
            prospect_id=str(r.get("prospect_id", "")),
            name=str(r.get("name", "")),
            cohort=str(r.get("cohort", "U18")),
            role=str(r.get("role", "spacer")),
            ovr=float(r.get("ovr", 72.0)),
            potential=float(r.get("potential", 85.0)),
            read_accuracy=float(r.get("read_accuracy", 0.74)),
            turnover_rate=float(r.get("turnover_rate", 0.11)),
            cleared_for_contact=bool(r.get("cleared_for_contact", True)),
        )
        for r in raw_items if isinstance(r, dict)
    ]


def score_prospect_fit(prospect: CollegeProspect, needed_role: str, max_turnover_rate: float = 0.12, max_injury_risk_pct: float = 18.0) -> float:
    role_match = 25.0 if prospect.role == needed_role else 5.0
    efficiency = (prospect.pnr_xppp / 1.35) * 30.0
    clean_play = max(0.0, (max_turnover_rate - prospect.turnover_rate) * 220.0)
    reads = prospect.read_accuracy * 20.0
    health_penalty = max(0.0, prospect.injury_risk_pct - max_injury_risk_pct) * 1.5
    return round(role_match + efficiency + clean_play + reads - health_penalty, 1)


def promote_academy_to_roster_row(p: AcademyProspect) -> Dict[str, str]:
    row = {col: "" for col in CSV_COLUMNS}
    row.update({
        "player_id": p.prospect_id,
        "name": p.name,
        "role": p.role,
        "resting_hr": "57.0",
        "hrv_ms": "68.0",
        "session_rpe": "4.5",
        "minutes": "15.0",
        "cmj_delta_pct": "0.5",
        "decel_load": "38.0",
        "pnr_xppp": str(round(1.05 + (p.ovr / 100.0) * 0.25, 2)),
        "turnover_rate": str(round(p.turnover_rate, 3)),
        "read_accuracy": str(round(p.read_accuracy, 3)),
        "violations": "0",
        "suspended": "false",
        "medical_status": "CLEARED" if p.cleared_for_contact else "NON_CONTACT_ONLY",
        "cleared_by_md": str(p.cleared_for_contact).lower(),
        "clearance_expiry_date": "2027-12-31",
        "minute_cap": "18" if p.cleared_for_contact else "0",
        "condition_note": f"Graduated from {p.cohort} academy (POT {p.potential:.0f})",
    })
    return row


def append_promoted_player_to_csv(roster_csv_path: str | Path, prospect: AcademyProspect) -> Path:
    path = Path(roster_csv_path)
    new_row = promote_academy_to_roster_row(prospect)
    existing_ids = set()
    rows: List[Dict[str, str]] = []
    if path.exists():
        with path.open("r", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                existing_ids.add((r.get("player_id") or "").strip())
                rows.append({col: (r.get(col) or "") for col in CSV_COLUMNS})
    if prospect.prospect_id not in existing_ids:
        rows.append(new_row)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(rows)
    return path
