# stratos-pnr

## Problem

Basketball play-orchestration and margin-tracking tooling focused on clean, well-orchestrated plays and maintaining a scoring margin rather than ad-hoc scoring.

## Architecture

- Core simulation and play-evaluation modules in the repository root/packages.
- Sample fixture inputs mapped to deterministic margin and orchestration summaries.

## Verified Run Command

```bash
# Replace with your verified test or CLI command and sample fixture
git status -sb
# Expected: exit 0 and deterministic play/margin summary
```

## Known Limitations

- Uses local/synthetic scenarios; live tracking feeds and external scouting integrations are not wired.
- CI badge/status is unverified until a workflow file is added and passing on main.
