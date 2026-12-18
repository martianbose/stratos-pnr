from __future__ import annotations

from datetime import date
import json
from pathlib import Path
import streamlit as st

from sim.engine import StratosPNREngine
from sim.film_room import archive_live_game, load_past_broadcasts, suggest_clutch_improvisations
from sim.lineup import suggest_game_roster, vitals_to_candidate
from sim.live_broadcast import LiveGameState, is_valid_embed_url, step_live_possession
from sim.online_scouting import (
    load_feed_with_cache,
    parse_academy_prospects,
    parse_college_prospects,
    parse_news_items,
    score_prospect_fit,
)
from sim.renderer import render_play_mp4
from sim.roster import load_roster_csv, recommend_drills, vitals_to_player_state
from sim.sideline import FoulSituation, append_audit_log, evaluate_strategic_foul, make_audit_entry

ROOT = Path(__file__).resolve().parent
DATA_DIR = ROOT / "data"
CONFIG_DIR = ROOT / "config"
OUTPUTS_DIR = ROOT / "outputs"
AUDIT_LOG = OUTPUTS_DIR / "audit_log.jsonl"


def _load_json(path: Path, default):
    if not path.exists():
        return default
    return json.loads(path.read_text(encoding="utf-8"))


st.set_page_config(page_title="STRATOS PNR", layout="wide")
st.title("STRATOS PNR — Basketball Tactical & Broadcast OS")

feeds_cfg = _load_json(CONFIG_DIR / "feeds.example.json", {})
feed_res = load_feed_with_cache(
    feed_url=feeds_cfg.get("feed_url"),
    cache_path=DATA_DIR / "online_cache.json",
    offline_mode=True,
    ttl_seconds=int(feeds_cfg.get("cache_ttl_seconds", 900)),
)
cache_payload = feed_res.get("data", {})
past_games = load_past_broadcasts(DATA_DIR / "past_broadcasts.json")

roster_rows = load_roster_csv(DATA_DIR / "sample_roster.csv") if (DATA_DIR / "sample_roster.csv").exists() else []
player_states = [vitals_to_player_state(pid, name, v) for pid, name, v in roster_rows]
engine = StratosPNREngine()

if "live_state" not in st.session_state:
    st.session_state.live_state = LiveGameState(
        opponent="Apex HC",
        defense="Blitz",
        mode="balanced",
        stream_url=str(feeds_cfg.get("stream_fallback_hls", "")),
    )

tabs = st.tabs([
    "Pre-Game Lineup",
    "PNR Engine",
    "Sideline Discipline",
    "Live Game Broadcast",
    "Online Scouting & Academy",
    "Film Room & Improvisation",
    "Court Renderer",
    "Audit Trail",
])

with tabs[0]:
    st.subheader("Pre-Game Lineup & Medical Gate")
    if not roster_rows:
        st.info("Add data/sample_roster.csv to enable CSV roster gating.")
    else:
        candidates = [vitals_to_candidate(pid, name, v) for pid, name, v in roster_rows]
        all_ids = [c.player_id for c in candidates]
        force_in = st.multiselect("Test Force-In Overrides", options=all_ids, default=["P07", "P08"])
        decision = suggest_game_roster(candidates, force_in=force_in, ref_date=date(2026, 12, 18))

        if decision.blocked_overrides:
            for pid, reason in decision.blocked_overrides:
                st.warning(f"Blocked override for {pid}: {reason}")
            if st.button("Log Blocked Overrides to Audit Trail"):
                for pid, reason in decision.blocked_overrides:
                    append_audit_log(AUDIT_LOG, make_audit_entry("coach", "blocked_override", f"{pid}: {reason}"))
                st.success("Logged blocked overrides.")

        c1, c2 = st.columns(2)
        with c1:
            st.markdown("**Eligible Starters**")
            st.dataframe([c.__dict__ for c in decision.starters], width="stretch")
        with c2:
            st.markdown("**Bench / Gated Players**")
            st.dataframe([c.__dict__ for c in decision.bench], width="stretch")

        selected_pid = st.selectbox("Drill Recommendations by Player", options=all_ids)
        _, _, v_sel = next(row for row in roster_rows if row[0] == selected_pid)
        st.write("Recommended drills:", recommend_drills(v_sel, top_k=3))

with tabs[1]:
    st.subheader("PNR Play Engine & Custom Play Audit")
    if len(player_states) >= 2:
        handler_idx = st.selectbox("Ball Handler", range(len(player_states)), format_func=lambda i: f"{player_states[i].player_id} — {player_states[i].name}")
        screener_idx = st.selectbox("Screener", range(len(player_states)), index=1, format_func=lambda i: f"{player_states[i].player_id} — {player_states[i].name}")
        defense = st.selectbox("Coverage", ["Drop", "Blitz"])
        mode = st.selectbox("Mode", ["balanced", "preserve_health", "max_points"])
        b2b = st.checkbox("Back-to-Back Fatigue")

        recs = engine.recommend_best_plays(
            player_states[handler_idx],
            player_states[screener_idx],
            defense=defense,
            mode=mode,
            is_back_to_back=b2b,
        )
        st.dataframe([
            {
                "play": r.play_name,
                "read": r.primary_read.action,
                "xppp": r.expected_xppp,
                "to_pct": r.turnover_risk_pct,
                "energy": r.energy_cost,
                "score": r.total_score,
            }
            for r in recs
        ], width="stretch")

        st.markdown("**Custom Play Audit**")
        cname = st.text_input("Play Name", value="Safety Slip")
        contact = st.slider("Contact Exposure", 0.0, 1.0, 0.15, 0.05)
        energy = st.slider("Energy Cost", 1.0, 15.0, 7.0, 0.5)
        xppp = st.slider("Base xPPP", 0.8, 1.6, 1.27, 0.01)
        custom = engine.make_custom_play(cname, contact, energy, xppp)
        st.json(engine.review_custom_play(custom, player_states[handler_idx], player_states[screener_idx]))

with tabs[2]:
    st.subheader("Sideline Discipline & Strategic Fouls")
    q = st.number_input("Quarter", min_value=1, max_value=4, value=4)
    sec = st.number_input("Seconds Remaining (Minute)", min_value=0.0, max_value=60.0, value=5.0)
    margin = st.number_input("Score Margin (HOME - AWAY)", min_value=-30, max_value=30, value=3)
    ftg = st.number_input("Fouls to Give", min_value=0, max_value=4, value=1)
    bonus = st.checkbox("Opponent in Bonus", value=False)
    run_pts = st.number_input("Opponent Run Points", min_value=0, max_value=20, value=0)
    foul_decision = evaluate_strategic_foul(
        FoulSituation(int(q), float(sec), int(margin), int(ftg), bonus, False, int(run_pts), 1, 0)
    )
    st.json(foul_decision.__dict__)
    if st.button("Log Foul Call"):
        append_audit_log(AUDIT_LOG, make_audit_entry("coach", "foul_call", f"{foul_decision.foul_type}: {foul_decision.reason}"))
        st.success("Foul call logged.")

with tabs[3]:
    st.subheader("Live Game Broadcast")
    state: LiveGameState = st.session_state.live_state
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Quarter", f"Q{state.quarter}")
    c2.metric("Clock", f"{int(state.clock_seconds // 60)}:{int(state.clock_seconds % 60):02d}")
    c3.metric("Score (HOME - AWAY)", f"{state.home_score} - {state.away_score}")
    c4.metric("Defense / Mode", f"{state.defense} / {state.mode}")

    stream_url = st.text_input("HLS / Embed Stream URL", value=state.stream_url)
    state.stream_url = stream_url
    if stream_url and not is_valid_embed_url(stream_url):
        st.warning("Only http:// or https:// stream URLs are allowed.")

    col_a, col_b = st.columns(2)
    with col_a:
        if st.button("Step Possession (Offline Demo)") and len(player_states) >= 2:
            st.session_state.live_state = step_live_possession(state, engine, player_states[0], player_states[1], seed=42)
            st.rerun()
    with col_b:
        if st.button("Archive Live Game to Film Room"):
            saved = archive_live_game(state, DATA_DIR / "past_broadcasts.json")
            append_audit_log(AUDIT_LOG, make_audit_entry("coach", "archive_game", f"Archived {saved.game_id} ({saved.final_score})"))
            st.success(f"Archived {saved.game_id}.")

    for line in state.play_by_play:
        st.write(f"- {line}")

with tabs[4]:
    st.subheader("Online Scouting & Academy")
    st.caption(f"Feed status: {feed_res.get('status')} | Updated: {cache_payload.get('updated_utc', 'offline')}")
    st.markdown("**News**")
    st.dataframe([n.__dict__ for n in parse_news_items(cache_payload)], width="stretch")
    role_filter = st.selectbox("Target Role for Fit Score", ["ball_handler", "screener", "spacer", "big"])
    prospects = parse_college_prospects(cache_payload)
    st.dataframe([
        {**p.__dict__, "fit_score": score_prospect_fit(p, role_filter)}
        for p in prospects
    ], width="stretch")
    st.markdown("**Academy Prospects**")
    st.dataframe([a.__dict__ for a in parse_academy_prospects(cache_payload)], width="stretch")

with tabs[5]:
    st.subheader("Film Room & Improvisation")
    tips = suggest_clutch_improvisations(
        past_games,
        defense=st.session_state.live_state.defense,
        quarter=st.session_state.live_state.quarter,
        score_margin=st.session_state.live_state.home_score - st.session_state.live_state.away_score,
    )
    for tip in tips:
        st.write(f"- {tip}")
    st.json([g.__dict__ for g in past_games])

with tabs[6]:
    st.subheader("Court Renderer")
    clip_name = st.text_input("Clip Play Name", value="Short Roll Kick")
    frames = st.slider("Frames", 4, 30, 12)
    if st.button("Render MP4 Clip"):
        out_file = render_play_mp4(clip_name, OUTPUTS_DIR / "latest_play.mp4", frames=frames)
        append_audit_log(AUDIT_LOG, make_audit_entry("coach", "render_clip", f"Rendered {out_file.name} ({frames} frames)"))
        st.success(f"Saved {out_file}")
        st.video(str(out_file))

with tabs[7]:
    st.subheader("Audit Trail")
    if AUDIT_LOG.exists():
        st.code(AUDIT_LOG.read_text(encoding="utf-8"), language="json")
    else:
        st.info("No audit entries recorded yet.")
