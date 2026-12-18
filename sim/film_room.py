from __future__ import annotations

from dataclasses import dataclass
import json
from pathlib import Path
from typing import Any, Dict, List

from sim.live_broadcast import LiveGameState


@dataclass
class ClutchMoment:
    quarter: int
    clock: str
    situation: str
    play_called: str
    outcome: str
    turnover: bool
    lesson: str


@dataclass
class PastBroadcast:
    game_id: str
    date: str
    opponent: str
    defense_faced: str
    final_score: str
    margin: int
    stream_url: str
    clutch_moments: List[ClutchMoment]


def load_past_broadcasts(path: str | Path = "data/past_broadcasts.json") -> List[PastBroadcast]:
    p = Path(path)
    if not p.exists():
        return []
    raw = json.loads(p.read_text(encoding="utf-8"))
    if not isinstance(raw, list):
        return []
    games: List[PastBroadcast] = []
    for row in raw:
        if not isinstance(row, dict):
            continue
        moments: List[ClutchMoment] = []
        for m in row.get("clutch_moments", []):
            if not isinstance(m, dict):
                continue
            moments.append(
                ClutchMoment(
                    quarter=int(m.get("quarter", 4)),
                    clock=str(m.get("clock", "1:00")),
                    situation=str(m.get("situation", "")),
                    play_called=str(m.get("play_called", "")),
                    outcome=str(m.get("outcome", "")),
                    turnover=bool(m.get("turnover", False)),
                    lesson=str(m.get("lesson", "")),
                )
            )
        games.append(
            PastBroadcast(
                game_id=str(row.get("game_id", "")),
                date=str(row.get("date", "")),
                opponent=str(row.get("opponent", "")),
                defense_faced=str(row.get("defense_faced", "Drop")),
                final_score=str(row.get("final_score", "0-0")),
                margin=int(row.get("margin", 0)),
                stream_url=str(row.get("stream_url", "")),
                clutch_moments=moments,
            )
        )
    return games


def archive_live_game(state: LiveGameState, path: str | Path = "data/past_broadcasts.json") -> PastBroadcast:
    p = Path(path)
    existing: List[Dict[str, Any]] = []
    if p.exists():
        loaded = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            existing = loaded

    margin = state.home_score - state.away_score
    turnover_events = [line for line in state.play_by_play if "TO on " in line]
    moments: List[Dict[str, Any]] = []
    for line in (turnover_events[:2] or state.play_by_play[:2]):
        is_to = "TO on " in line
        moments.append({
            "quarter": state.quarter,
            "clock": f"{int(state.clock_seconds//60)}:{int(state.clock_seconds%60):02d}",
            "situation": f"Margin {margin:+d} vs {state.defense}",
            "play_called": "Safety Slip / Short Roll" if is_to else "Primary PNR Read",
            "outcome": "TURNOVER" if is_to else "EXECUTED",
            "turnover": is_to,
            "lesson": "Simplify outlet reads and protect ball security in late possessions." if is_to else "Keep spacing wide and repeat clean action.",
        })

    record = {
        "game_id": f"LIVE-{state.opponent.upper().replace(' ', '-')}-Q{state.quarter}",
        "date": "2026-12-18",
        "opponent": state.opponent,
        "defense_faced": state.defense,
        "final_score": f"{state.home_score}-{state.away_score}",
        "margin": margin,
        "stream_url": state.stream_url,
        "clutch_moments": moments,
    }
    existing.insert(0, record)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(existing, indent=2) + "\n", encoding="utf-8")
    return load_past_broadcasts(p)[0]


def suggest_clutch_improvisations(
    games: List[PastBroadcast],
    defense: str,
    quarter: int,
    score_margin: int,
) -> List[str]:
    tips: List[str] = []
    for g in games:
        defense_match = g.defense_faced.lower() == defense.lower()
        for m in g.clutch_moments:
            if defense_match or m.quarter == quarter:
                prefix = f"[{g.opponent} · {g.defense_faced} · Q{m.quarter} {m.clock}]"
                if m.turnover:
                    tips.append(f"{prefix} Improvise away from {m.play_called} -> {m.lesson}")
                else:
                    tips.append(f"{prefix} Lean on {m.play_called} ({m.outcome}) -> {m.lesson}")

    if score_margin <= 3 and quarter >= 4:
        tips.append("Late-game tight margin: prioritize low-turnover short-roll outlets and avoid contested cross-court skips.")
    if not tips:
        tips.append("No matching archive clips yet; run a simple high-angle PNR and log the first clutch possession to build your playbook.")
    return tips[:5]
