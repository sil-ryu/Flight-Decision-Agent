#!/bin/bash
# Score every fold once per run (strict control, realistic, and the two stress tests), as fixed in ANALYSIS_PLAN.md.
cd "$(dirname "$0")/../.."
for run in strict realistic realistic_x0.8 realistic_x1.2; do
  for i in 0 1 2 3 4 5; do
    eval "$(.venv/Scripts/python.exe -m flight_agent.evaluation.rolling env $i)"
    export FLIGHT_MODEL_DIR="$PWD/dataset/data/processed/rolling_origin_final/$FLIGHT_FOLD"
    export FLIGHT_REPORTS_DIR="$PWD/reports/world_eval/$run/$FLIGHT_FOLD"
    export FLIGHT_WORLD="${run%%_*}"
    extra=""
    case $run in
      realistic_x*) export FLIGHT_WORLD_FALLBACK_SCALE="${run#realistic_x}"; extra="--no-ablations" ;;
      *) unset FLIGHT_WORLD_FALLBACK_SCALE ;;
    esac
    PYTHONUNBUFFERED=1 .venv/Scripts/python.exe -m flight_agent.evaluation.world_eval --fold "$FLIGHT_FOLD" \
      --out "$FLIGHT_REPORTS_DIR" $extra 2>&1 | grep -v Warning
  done
done
echo "=== done $(date +%T)"
