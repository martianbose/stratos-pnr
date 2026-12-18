from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path
from typing import List, Tuple

from sim.engine import PlayerState

CSV_COLUMNS = [
    "player_id", "name", "role", "resting_hr", "hrv_ms", "session_rpe", "minutes",
    "cmj_delta_pct", "decel_load", "pnr_xppp", "turnover_rate", "read_accuracy",
    "violations", "suspended", "medical_status", "cleared_by_md",
    "clearance_expiry_date", "minute_cap", "condition_note",
]


@dataclass
class PlayerVitals:
    player_id: str
    name: str
    role: str
    resting_hr: float
    hrv_ms: float
    session_rpe: float
    minutes: float
    cmj_delta_pct: float
    decel_load: float
    pnr_xppp: float
    turnover_rate: float
    read_accuracy: float
    violations: int
    suspended: bool
    medical_status: str
    cleared_by_md: bool
    clearance_expiry_date: str
    minute_cap: int | None
    condition_note: str = ""


def _parse_bool(val: str | None, default: bool = False) -> bool:
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "y"}


def load_roster_csv(path: str | Path) -> List[Tuple[str, str, PlayerVitals]]:
    rows: List[Tuple[str, str, PlayerVitals]] = []
    with Path(path).open("r", newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cap_raw = (r.get("minute_cap") or "").strip()
            vitals = PlayerVitals(
                player_id=(r.get("player_id") or "").strip(),
                name=(r.get("name") or "").strip(),
                role=(r.get("role") or "spacer").strip(),
                resting_hr=float(r.get("resting_hr") or 60.0),
                hrv_ms=float(r.get("hrv_ms") or 60.0),
                session_rpe=float(r.get("session_rpe") or 5.0),
                minutes=float(r.get("minutes") or 20.0),
                cmj_delta_pct=float(r.get("cmj_delta_pct") or 0.0),
                decel_load=float(r.get("decel_load") or 40.0),
                pnr_xppp=float(r.get("pnr_xppp") or 1.20),
                turnover_rate=float(r.get("turnover_rate") or 0.12),
                read_accuracy=float(r.get("read_accuracy") or 0.75),
                violations=int(float(r.get("violations") or 0)),
                suspended=_parse_bool(r.get("suspended"), False),
                medical_status=(r.get("medical_status") or "CLEARED").strip(),
                cleared_by_md=_parse_bool(r.get("cleared_by_md"), True),
                clearance_expiry_date=(r.get("clearance_expiry_date") or "2027-12-31").strip(),
                minute_cap=int(float(cap_raw)) if cap_raw else None,
                condition_note=(r.get("condition_note") or "").strip(),
            )
            rows.append((vitals.player_id, vitals.name, vitals))
    return rows


def save_roster_csv(path: str | Path, rows: List[Tuple[str, str, PlayerVitals]]) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        for _, _, v in rows:
            writer.writerow({
                "player_id": v.player_id,
                "name": v.name,
                "role": v.role,
                "resting_hr": v.resting_hr,
                "hrv_ms": v.hrv_ms,
                "session_rpe": v.session_rpe,
                "minutes": v.minutes,
                "cmj_delta_pct": v.cmj_delta_pct,
                "decel_load": v.decel_load,
                "pnr_xppp": v.pnr_xppp,
                "turnover_rate": v.turnover_rate,
                "read_accuracy": v.read_accuracy,
                "violations": v.violations,
                "suspended": str(v.suspended).lower(),
                "medical_status": v.medical_status,
                "cleared_by_md": str(v.cleared_by_md).lower(),
                "clearance_expiry_date": v.clearance_expiry_date,
                "minute_cap": "" if v.minute_cap is None else v.minute_cap,
                "condition_note": v.condition_note,
            })
    return out


def vitals_to_player_state(player_id: str, name: str, v: PlayerVitals) -> PlayerState:
    stamina = max(25.0, min(100.0, 95.0 - v.session_rpe * 3.5 + v.cmj_delta_pct * 1.2))
    return PlayerState(
        player_id=player_id or v.player_id,
        name=name or v.name,
        role=v.role,
        stamina=round(stamina, 1),
        read_accuracy=v.read_accuracy,
        turnover_rate=v.turnover_rate,
    )


def recommend_drills(v: PlayerVitals, top_k: int = 3) -> List[str]:
    status = v.medical_status.upper()
    if status in {"NON_CONTACT_ONLY", "CONCUSSION_PROTOCOL"} or not v.cleared_by_md:
        pool = ["film_coverage_reads", "stationary_shooting_footwork", "breathwork_hrv_reset"]
    elif status == "LIMITED_MINUTES" or v.cmj_delta_pct < -4.0:
        pool = ["film_coverage_reads", "short_roll_decision_walkthrough", "breathwork_hrv_reset"]
    else:
        pool = ["live_pnr_read_reps", "short_roll_decision_walkthrough", "transition_outlet_timing"]
    return pool[:top_k]
