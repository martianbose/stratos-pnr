from datetime import date
import json
from pathlib import Path
import shutil

from sim.engine import StratosPNREngine
from sim.film_room import archive_live_game, load_past_broadcasts, suggest_clutch_improvisations
from sim.lineup import suggest_game_roster, vitals_to_candidate
from sim.live_broadcast import LiveGameState, is_valid_embed_url, step_live_possession
from sim.online_scouting import (
    AcademyProspect, append_promoted_player_to_csv, load_feed_with_cache,
    parse_college_prospects, parse_news_items, score_prospect_fit,
)
from sim.renderer import render_play_mp4
from sim.roster import load_roster_csv, recommend_drills, save_roster_csv, vitals_to_player_state
from sim.sideline import FoulSituation, append_audit_log, evaluate_strategic_foul, make_audit_entry

ROOT = Path(__file__).resolve().parent.parent


def test_medical_gate_blocks_non_overridable_players():
    roster = load_roster_csv(ROOT / "data/sample_roster.csv")
    candidates = [vitals_to_candidate(n, r, v) for n, r, v in roster]
    decision = suggest_game_roster(candidates, force_in=["P07", "P08"], ref_date=date(2026, 12, 18))
    starter_ids = {p.player_id for p in decision.starters}
    assert "P07" not in starter_ids and "P08" not in starter_ids
    assert len(decision.blocked_overrides) == 2


def test_drills_suppress_contact_for_non_contact_status():
    roster = load_roster_csv(ROOT / "data/sample_roster.csv")
    _, _, p07_vitals = next(row for row in roster if row[2].player_id == "P07")
    drills = recommend_drills(p07_vitals, top_k=3)
    assert all(d in {"film_coverage_reads", "stationary_shooting_footwork", "breathwork_hrv_reset"} for d in drills)


def test_engine_recommends_and_audits_custom_play():
    roster = load_roster_csv(ROOT / "data/sample_roster.csv")
    players = [vitals_to_player_state(n, r, v) for n, r, v in roster]
    handler, screener = players[0], players[1]
    engine = StratosPNREngine()
    recs = engine.recommend_best_plays(handler, screener, defense="Drop", mode="balanced", score_margin=12, quarter=4)
    assert len(recs) == 4 and recs[0].total_score >= recs[-1].total_score
    custom = engine.make_custom_play("Safety Slip", contact_exposure=0.15, energy_cost=7.0, base_xppp=1.27)
    audit = engine.review_custom_play(custom, handler, screener)
    assert audit["verdict"] in {"GREEN LIGHT", "SITUATIONAL", "REVISE"}


def test_strategic_foul_guardrails():
    assert evaluate_strategic_foul(FoulSituation(4, 30.0, 10, 2, True, True, 8, 1, 0)).should_foul is False
    assert evaluate_strategic_foul(FoulSituation(4, 5.0, 3, 1, False, False, 0, 1, 0)).should_foul is True


def test_csv_roundtrip_and_audit_log(tmp_path: Path):
    roster = load_roster_csv(ROOT / "data/sample_roster.csv")
    out_csv = tmp_path / "roundtrip.csv"
    save_roster_csv(out_csv, roster)
    assert len(load_roster_csv(out_csv)) == len(roster)
    log_file = tmp_path / "audit.jsonl"
    append_audit_log(log_file, make_audit_entry("coach", "lineup_override", "Test override"))
    lines = log_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1 and json.loads(lines[0])["event_type"] == "lineup_override"


def test_online_scouting_and_academy_promotion(tmp_path: Path):
    feed = load_feed_with_cache(None, cache_path=ROOT / "data/online_cache.json", offline_mode=True)
    assert feed["status"] == "offline_snapshot"
    payload = feed["data"]
    assert len(parse_news_items(payload)) >= 3
    prospects = parse_college_prospects(payload)
    best_guard = max(prospects, key=lambda p: score_prospect_fit(p, "ball_handler"))
    assert best_guard.role == "ball_handler"
    roster_copy = tmp_path / "roster.csv"
    shutil.copyfile(ROOT / "data/sample_roster.csv", roster_copy)
    grad = AcademyProspect("A04", "Maya Patel", "U18", "spacer", 75.0, 89.0, 0.78, 0.09, True)
    append_promoted_player_to_csv(roster_copy, grad)
    assert any(v.player_id == "A04" for _, _, v in load_roster_csv(roster_copy))


def test_live_broadcast_film_room_and_renderer(tmp_path: Path):
    assert is_valid_embed_url("https://cdn.example.com/live.m3u8") is True
    assert is_valid_embed_url("javascript:alert(1)") is False
    roster = load_roster_csv(ROOT / "data/sample_roster.csv")
    players = [vitals_to_player_state(n, r, v) for n, r, v in roster]
    engine = StratosPNREngine()
    state = LiveGameState(opponent="Apex HC", home_score=80, away_score=77, defense="Blitz", quarter=4)
    state = step_live_possession(state, engine, players[0], players[1], seed=7)
    assert len(state.play_by_play) == 1
    archive_file = tmp_path / "past.json"
    shutil.copyfile(ROOT / "data/past_broadcasts.json", archive_file)
    saved = archive_live_game(state, archive_file)
    games = load_past_broadcasts(archive_file)
    assert len(games) == 3 and saved.opponent == "Apex HC"
    assert len(suggest_clutch_improvisations(games, defense="Blitz", quarter=4, score_margin=3)) >= 1
    clip = render_play_mp4("Short Roll Kick", tmp_path / "clip.mp4")
    assert clip.exists()


def test_audit_log_appends_multiple_jsonl_entries(tmp_path: Path):
    log_file = tmp_path / "audit_trail.jsonl"
    entry_1 = make_audit_entry("coach", "blocked_override", "P07 blocked by medical gate")
    entry_2 = make_audit_entry("coach", "foul_call", "CLOCK_STOP: Late tight lead")

    append_audit_log(log_file, entry_1)
    append_audit_log(log_file, entry_2)

    lines = log_file.read_text(encoding="utf-8").splitlines()
    assert len(lines) == 2

    parsed = [json.loads(line) for line in lines]
    assert [item["event_type"] for item in parsed] == ["blocked_override", "foul_call"]
    assert all(item["actor"] == "coach" and item["timestamp_utc"] for item in parsed)


def test_academy_promotion_deduplicates_existing_prospect(tmp_path: Path):
    roster_copy = tmp_path / "roster.csv"
    shutil.copyfile(ROOT / "data/sample_roster.csv", roster_copy)

    grad = AcademyProspect("A04", "Maya Patel", "U18", "spacer", 75.0, 89.0, 0.78, 0.09, True)
    append_promoted_player_to_csv(roster_copy, grad)
    append_promoted_player_to_csv(roster_copy, grad)

    roster = load_roster_csv(roster_copy)
    matching_ids = [v.player_id for _, _, v in roster if v.player_id == "A04"]
    assert matching_ids == ["A04"]


def test_invalid_stream_urls_are_rejected():
    invalid_urls = [
        "",
        "   ",
        "javascript:alert(1)",
        "data:text/html,<script>alert(1)</script>",
        "file:///Users/bose/secret.mp4",
        "ftp://cdn.example.com/live.m3u8",
        "rtsp://cdn.example.com/live",
    ]
    for url in invalid_urls:
        assert is_valid_embed_url(url) is False


def test_render_play_mp4_fallback_and_ffmpeg_path(tmp_path: Path, monkeypatch):
    # 1. Missing ffmpeg -> deterministic offline fallback
    monkeypatch.setattr(shutil, "which", lambda _cmd: None)
    fallback_clip = render_play_mp4("Short Roll Kick", tmp_path / "fallback.mp4", frames=6, fps=6)
    assert fallback_clip.exists()
    fallback_bytes = fallback_clip.read_bytes()
    assert fallback_bytes.startswith(b"\x00\x00\x00\x18ftypmp42")
    assert b"STRATOS_CLIP:Short Roll Kick:FRAMES=6" in fallback_bytes

    # 2. Available ffmpeg + matplotlib -> real MP4 encoding path
    fake_ffmpeg = tmp_path / "fake_ffmpeg"
    fake_ffmpeg.write_text("#!/bin/sh\nexit 0\n", encoding="utf-8")
    fake_ffmpeg.chmod(0o755)
    monkeypatch.setattr(shutil, "which", lambda cmd: str(fake_ffmpeg) if cmd == "ffmpeg" else None)

    def fake_run(cmd, capture_output=True, text=True, check=False):
        out_file = Path(cmd[-1])
        out_file.write_bytes(b"\x00\x00\x00\x18ftypmp42" + b"X" * 2048)

        class Proc:
            returncode = 0
            stderr = ""

        return Proc()

    import subprocess

    monkeypatch.setattr(subprocess, "run", fake_run)
    encoded_clip = render_play_mp4("Ghost Pop", tmp_path / "encoded.mp4", frames=8, fps=6)
    assert encoded_clip.exists()
    assert encoded_clip.stat().st_size > 1024
    assert encoded_clip.read_bytes() != fallback_bytes
