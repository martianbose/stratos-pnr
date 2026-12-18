from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Iterable, List, Optional, Tuple

from sim.roster import PlayerVitals

BLOCKED_STATUSES = {"NON_CONTACT_ONLY", "CONCUSSION_PROTOCOL", "OUT", "SHUTDOWN"}


@dataclass
class RosterCandidate:
    player_id: str
    name: str
    role: str
    medical_status: str
    cleared_by_md: bool
    clearance_expiry: date
    suspended: bool
    minute_cap: Optional[int]
    readiness_score: float


@dataclass
class LineupDecision:
    starters: List[RosterCandidate]
    bench: List[RosterCandidate]
    blocked_overrides: List[Tuple[str, str]]


def vitals_to_candidate(player_id: str, name: str, v: PlayerVitals) -> RosterCandidate:
    try:
        expiry = date.fromisoformat(v.clearance_expiry_date)
    except ValueError:
        expiry = date(2026, 1, 1)
    readiness = max(0.0, min(100.0, 75.0 + v.cmj_delta_pct * 2.0 - v.session_rpe * 2.0))
    return RosterCandidate(
        player_id=player_id or v.player_id,
        name=name or v.name,
        role=v.role,
        medical_status=v.medical_status,
        cleared_by_md=v.cleared_by_md,
        clearance_expiry=expiry,
        suspended=v.suspended,
        minute_cap=v.minute_cap,
        readiness_score=round(readiness, 1),
    )


def _eligible(c: RosterCandidate, ref_date: date) -> Tuple[bool, str]:
    status = c.medical_status.upper()
    if c.suspended:
        return False, "Player is suspended."
    if status in BLOCKED_STATUSES:
        return False, f"Blocked by medical status: {status}."
    if not c.cleared_by_md:
        return False, "Missing MD clearance."
    if c.clearance_expiry < ref_date:
        return False, f"Medical clearance expired on {c.clearance_expiry.isoformat()}."
    return True, ""


def suggest_game_roster(
    candidates: Iterable[RosterCandidate],
    force_in: Optional[List[str]] = None,
    ref_date: Optional[date] = None,
    starter_count: int = 5,
) -> LineupDecision:
    today = ref_date or date.today()
    forced = set(force_in or [])
    blocked: List[Tuple[str, str]] = []
    eligible_list: List[RosterCandidate] = []
    ineligible_list: List[RosterCandidate] = []

    for c in candidates:
        ok, reason = _eligible(c, today)
        if c.player_id in forced and not ok:
            blocked.append((c.player_id, reason))
        if ok:
            eligible_list.append(c)
        else:
            ineligible_list.append(c)

    eligible_list.sort(key=lambda p: (p.player_id not in forced, -p.readiness_score))
    starters = eligible_list[:starter_count]
    bench = eligible_list[starter_count:] + ineligible_list
    return LineupDecision(starters=starters, bench=bench, blocked_overrides=blocked)
