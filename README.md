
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

## Performance Optimization & Clean-Play Strategy

**Stratos-PNR** is designed not only to react to individual possessions, but to compound advantages across four quarters—optimizing shot quality, fatigue management, and turnover control so teams build and hold a comfortable margin while playing disciplined, clean basketball.

### Core Objectives
- **Comfortable margin management:** Prioritize repeatable high-efficiency actions and protect leads with low-variance sets rather than forced hero ball.
- **Clean-play discipline:** Minimize live-ball turnovers, illegal screens, reach-in fouls, and transition-leakout errors.
- **Sustainable stamina & gating:** Balance lineup power against minutes caps, foul-trouble thresholds, and medical flags so closing units stay sharp.

### Operational Pillars
- **Shot & PNR quality over volume:** Rank pick-and-roll calls by expected points per possession, secondary swing probability, and spacing integrity.
- **Turnover & foul containment:** Penalize high-risk reads and aggressive closeouts in late-game or lead-protection modes.
- **Staggered rotation & recovery:** Use roster/medical gating to stagger primary handlers and rim protectors.
- **Film-to-floor verification:** Render annotated court clips highlighting both advantage creation and clean-play breakdowns.

### Audit & Accountability Metrics
- **Offensive cleanliness:** Turnover rate, live-ball turnover share, assist-to-turnover ratio, and PNR shot quality.
- **Defensive cleanliness:** Non-shooting fouls, opponent second-chance points, transition points conceded, and rotation recovery.
- **Gate adherence:** Share of lineups within medical/minutes rules and logged rationale for any manual override.

## License

Released under the [MIT License](LICENSE). This license applies to the source code and documentation only—not to third-party broadcast feeds, tracking datasets, or roster/medical records.

## Orchestrated Execution

Every possession is designed to be well orchestrated and appealing to watch—built on clean spacing, purposeful ball and player movement, sharp pick-and-roll reads, and tempo shifts rather than stagnant isolation or aimless perimeter swings. Sets scale with game state so the team builds and protects a comfortable margin while managing foul trouble, turnovers, and late-game stamina.
