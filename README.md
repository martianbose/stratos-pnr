
# STRATOS PNR

Basketball pick-and-roll (PNR) decision-support, live broadcast tracking, film-room improvisation, roster/medical gating, and court-clip rendering workbench built with Python and Streamlit.

## Architecture

```text
stratos_pnr/
├── app.py                        # 8-tab Streamlit coaching workbench
├── requirements.txt              # Python dependencies
├── COACH_PREP_GUIDE.md           # Coaching prep notes
├── config/
│   └── feeds.example.json        # Example scouting/broadcast feed config
├── data/
│   ├── sample_roster.csv         # Sample roster & medical clearance data
│   ├── online_cache.json         # Cached offline scouting data
│   └── past_broadcasts.json      # Archived clutch moments for film room
├── sim/
│   ├── engine.py                 # StratosPNREngine & play recommendations
│   ├── lineup.py                 # Eligibility & lineup optimization
│   ├── roster.py                 # CSV loading & academy promotion dedup
│   ├── sideline.py               # Foul evaluation & JSONL audit logging
│   ├── live_broadcast.py         # Stream URL validation & live possessions
│   ├── film_room.py              # Broadcast archive & clutch improvisations
│   ├── online_scouting.py        # Online/cached scouting helpers
│   └── renderer.py               # Matplotlib court frames + ffmpeg/fallback MP4 export
├── tests/
│   └── test_stratos.py           # Pytest suite (engine, roster, URLs, renderer)
└── .github/workflows/ci.yml      # GitHub Actions compile + pytest CI
