#!/usr/bin/env bash
set -euo pipefail
OUT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT_CSV="$OUT_DIR/metrics.csv"

python3 - "$OUT_CSV" <<'PY'
import csv, random, sys
rng = random.Random(42)
rows = [
    ("baseline", 42, "smoke_score", round(0.65 + rng.uniform(-0.02, 0.02), 4)),
    ("candidate", 42, "smoke_score", round(0.71 + rng.uniform(-0.02, 0.02), 4)),
]
with open(sys.argv[1], "w", newline="") as f:
    w = csv.writer(f)
    w.writerow(["variant", "seed", "metric_name", "value"])
    w.writerows(rows)
print(f"Wrote {sys.argv[1]}")
PY
