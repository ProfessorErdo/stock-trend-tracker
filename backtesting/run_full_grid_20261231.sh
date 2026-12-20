#!/usr/bin/env bash
# grid_v1 3x2 full sweep: 3 pools x 225 specs = 675 runs, end 2026-12-31, tax ON.
# Run only after 2026-12-31 close and after the data-freeze checklist in the plan.
set -euo pipefail
cd "$(dirname "$0")"
OUT="${OUT:-../data/processed/backtesting/grid_v1_full_20261231}"
END_DATE="${END_DATE:-2026-12-31}"
mkdir -p "$OUT"

run_pair() {
  local pool="$1" pool_mode="$2"
  ../.venv/bin/python run_matrix_cell_fast.py --pool "$pool_mode" --mode div --workers 4 \
    --end_date "$END_DATE" --specs grids/grid_v1_div.csv --out "$OUT/${pool}_div" &
  local p1=$!
  ../.venv/bin/python run_matrix_cell_fast.py --pool "$pool_mode" --mode nodiv --workers 4 \
    --end_date "$END_DATE" --specs grids/grid_v1_nodiv.csv --out "$OUT/${pool}_nodiv" &
  local p2=$!
  wait "$p1"; wait "$p2"
}

run_pair 932 legacy
run_pair 1052 union1052
run_pair 1134 union
echo "DONE 675 -> $OUT"
