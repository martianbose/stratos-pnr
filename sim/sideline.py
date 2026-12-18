from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
import json
from pathlib import Path
from typing import Dict


@dataclass
class FoulSituation:
    quarter: int
    seconds_remaining: float
    score_margin: int
    fouls_to_give: int
    in_bonus: bool
    opponent_transition_advantage: bool
    opponent_run_points: int
    closest_defender_fouls: int
    closest_defender_violations: int


@dataclass
class FoulDecision:
    should_foul: bool
    foul_type: str = "NONE"
    reason: str = ""


def evaluate_strategic_foul(sit: FoulSituation) -> FoulDecision:
    if sit.in_bonus:
        return FoulDecision(False, "NONE", "Opponent is in bonus; avoid free throws.")
    if sit.fouls_to_give <= 0:
        return FoulDecision(False, "NONE", "No fouls to give.")
    if sit.closest_defender_fouls >= 4 or sit.closest_defender_violations >= 3:
        return FoulDecision(False, "NONE", "Protect defender from foul trouble.")
    if sit.quarter >= 4 and sit.seconds_remaining <= 10.0 and 0 < sit.score_margin <= 3 and not sit.opponent_transition_advantage:
        return FoulDecision(True, "CLOCK_STOP", "Late tight lead; stop clock before 3PA.")
    if sit.opponent_run_points >= 6 and not sit.opponent_transition_advantage:
        return FoulDecision(True, "TAKE_FOUL", "Stop opponent scoring run.")
    return FoulDecision(False, "NONE", "No tactical foul warranted.")


def make_audit_entry(actor: str, event_type: str, detail: str) -> Dict[str, str]:
    return {
        "timestamp_utc": datetime.now(timezone.utc).isoformat(),
        "actor": actor,
        "event_type": event_type,
        "detail": detail,
    }


def append_audit_log(path: str | Path, entry: Dict[str, str]) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry) + "\n")
    return out
