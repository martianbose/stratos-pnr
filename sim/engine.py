from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, List


@dataclass
class PlayerState:
    player_id: str
    name: str
    role: str
    stamina: float = 90.0
    read_accuracy: float = 0.76
    turnover_rate: float = 0.11


@dataclass
class ReadAction:
    action: str


@dataclass
class CustomPlay:
    name: str
    contact_exposure: float
    energy_cost: float
    base_xppp: float


@dataclass
class PlayRecommendation:
    play_name: str
    primary_read: ReadAction
    expected_xppp: float
    turnover_risk_pct: float
    energy_cost: float
    total_score: float


COVERAGE_MODIFIERS: Dict[str, List[tuple[str, str, float, float, float]]] = {
    "Drop": [
        ("High PNR Pull-Up", "Pull-up elbow 2PT", 1.24, 9.5, 5.5),
        ("Short Roll Kick", "Kick to 3PT corner", 1.28, 10.5, 6.2),
        ("Ghost Pop", "Pop-out 3PT", 1.22, 8.5, 4.4),
        ("Snake Reject", "Paint floater", 1.19, 12.0, 6.8),
    ],
    "Blitz": [
        ("Short Roll Outlet", "Kick to 3PT corner", 1.31, 12.5, 6.4),
        ("Spain PNR Slip", "Slip layup", 1.26, 13.0, 6.0),
        ("4-on-3 Skip", "Weakside 3PT", 1.23, 14.0, 5.8),
        ("Safety Hammer", "Baseline 2PT", 1.17, 10.0, 4.8),
    ],
}


class StratosPNREngine:
    def recommend_best_plays(
        self,
        handler: PlayerState,
        screener: PlayerState,
        defense: str = "Drop",
        mode: str = "balanced",
        score_margin: int = 0,
        quarter: int = 1,
        is_back_to_back: bool = False,
        in_bonus: bool = False,
        stochastic: bool = False,
    ) -> List[PlayRecommendation]:
        _ = (score_margin, quarter, in_bonus, stochastic)
        templates = COVERAGE_MODIFIERS.get(defense, COVERAGE_MODIFIERS["Drop"])
        fatigue_penalty = 0.08 if is_back_to_back else 0.0
        stamina_factor = ((handler.stamina + screener.stamina) / 200.0)
        recs: List[PlayRecommendation] = []

        for name, action, base_xppp, base_to, energy in templates:
            xppp = round(max(0.85, base_xppp * (0.94 + 0.08 * stamina_factor) - fatigue_penalty), 2)
            to_pct = round(max(4.0, (base_to * 100.0 * handler.turnover_rate / 0.11) / 100.0), 1)
            score = xppp * 55.0 - to_pct * 1.1 - energy * 1.4
            if mode == "preserve_health":
                score -= energy * 1.6
            elif mode == "max_points":
                score += xppp * 12.0
            recs.append(PlayRecommendation(name, ReadAction(action), xppp, to_pct, energy, round(score, 2)))

        recs.sort(key=lambda r: r.total_score, reverse=True)
        return recs

    def make_custom_play(self, name: str, contact_exposure: float, energy_cost: float, base_xppp: float) -> CustomPlay:
        return CustomPlay(name=name, contact_exposure=contact_exposure, energy_cost=energy_cost, base_xppp=base_xppp)

    def review_custom_play(self, play: CustomPlay, handler: PlayerState, screener: PlayerState) -> Dict[str, object]:
        avg_stamina = (handler.stamina + screener.stamina) / 2.0
        risk = play.contact_exposure * 0.6 + (play.energy_cost / 20.0) * 0.4
        if play.base_xppp >= 1.24 and risk <= 0.45 and avg_stamina >= 65.0:
            verdict = "GREEN LIGHT"
        elif risk <= 0.65:
            verdict = "SITUATIONAL"
        else:
            verdict = "REVISE"
        return {"verdict": verdict, "risk_index": round(risk, 2), "expected_xppp": play.base_xppp}
