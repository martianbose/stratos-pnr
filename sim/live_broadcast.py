from __future__ import annotations

from dataclasses import dataclass, field
import random
from typing import List, Optional

from sim.engine import PlayerState, StratosPNREngine
from sim.sideline import FoulSituation, evaluate_strategic_foul


@dataclass
class LiveGameState:
    opponent: str
    quarter: int = 1
    clock_seconds: float = 720.0
    home_score: int = 0
    away_score: int = 0
    home_fouls_q: int = 0
    away_fouls_q: int = 0
    fouls_to_give: int = 2
    in_bonus: bool = False
    opponent_run_points: int = 0
    possession: str = "HOME"
    defense: str = "Drop"
    mode: str = "balanced"
    is_back_to_back: bool = False
    stream_url: str = ""
    play_by_play: List[str] = field(default_factory=list)


def is_valid_embed_url(url: str) -> bool:
    u = (url or "").strip().lower()
    return u.startswith("https://") or u.startswith("http://")


def step_live_possession(
    state: LiveGameState,
    engine: StratosPNREngine,
    handler: PlayerState,
    screener: PlayerState,
    seed: Optional[int] = None,
) -> LiveGameState:
    rng = random.Random(seed) if seed is not None else random.Random()

    foul_call = evaluate_strategic_foul(
        FoulSituation(
            quarter=state.quarter,
            seconds_remaining=max(0.0, state.clock_seconds % 60.0),
            score_margin=state.home_score - state.away_score,
            fouls_to_give=state.fouls_to_give,
            in_bonus=state.in_bonus,
            opponent_transition_advantage=(state.possession == "AWAY" and rng.random() < 0.25),
            opponent_run_points=state.opponent_run_points,
            closest_defender_fouls=min(4, state.home_fouls_q),
            closest_defender_violations=0,
        )
    )

    elapsed = rng.uniform(11.0, 21.0)
    state.clock_seconds = max(0.0, state.clock_seconds - elapsed)

    if state.possession == "HOME":
        recs = engine.recommend_best_plays(
            handler,
            screener,
            defense=state.defense,
            mode=state.mode,
            score_margin=state.home_score - state.away_score,
            quarter=state.quarter,
            is_back_to_back=state.is_back_to_back,
            in_bonus=state.in_bonus,
            stochastic=True,
        )
        best = recs[0]
        to_prob = min(0.45, max(0.02, best.turnover_risk_pct / 100.0))
        if rng.random() < to_prob:
            event = f"Q{state.quarter} {int(state.clock_seconds//60)}:{int(state.clock_seconds%60):02d} — TO on {best.play_name} ({best.primary_read.action})."
            state.opponent_run_points += 2
        else:
            pts = 3 if ("3" in best.primary_read.action and rng.random() < 0.38) else (2 if rng.random() < min(0.78, best.expected_xppp / 1.85) else 0)
            state.home_score += pts
            if pts > 0:
                state.opponent_run_points = 0
            event = f"Q{state.quarter} {int(state.clock_seconds//60)}:{int(state.clock_seconds%60):02d} — {best.play_name} -> +{pts} PTS ({best.primary_read.action})."
        handler.stamina = max(25.0, handler.stamina - best.energy_cost * 0.35)
        screener.stamina = max(25.0, screener.stamina - best.energy_cost * 0.35)
        state.possession = "AWAY"
    else:
        if foul_call.should_foul and state.fouls_to_give > 0:
            state.fouls_to_give -= 1
            state.home_fouls_q += 1
            event = f"Q{state.quarter} {int(state.clock_seconds//60)}:{int(state.clock_seconds%60):02d} — Tactical foul ({foul_call.foul_type}) stops run."
            state.opponent_run_points = 0
        else:
            opp_pts = 3 if rng.random() < 0.24 else (2 if rng.random() < 0.44 else 0)
            state.away_score += opp_pts
            if opp_pts > 0:
                state.opponent_run_points += opp_pts
            else:
                state.opponent_run_points = 0
            event = f"Q{state.quarter} {int(state.clock_seconds//60)}:{int(state.clock_seconds%60):02d} — {state.opponent} scores +{opp_pts} PTS."
        state.possession = "HOME"

    state.in_bonus = state.home_fouls_q >= 5
    state.play_by_play.insert(0, event)
    state.play_by_play = state.play_by_play[:30]

    if state.clock_seconds <= 0.0 and state.quarter < 4:
        state.quarter += 1
        state.clock_seconds = 720.0
        state.home_fouls_q = 0
        state.away_fouls_q = 0
        state.fouls_to_give = 2
        state.in_bonus = False
        state.play_by_play.insert(0, f"--- Start of Q{state.quarter} ---")

    return state
