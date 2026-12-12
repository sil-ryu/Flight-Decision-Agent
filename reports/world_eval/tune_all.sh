#!/bin/bash
# Tune the realistic-world agent on each fold's TRAINING winters only (never the test months).
cd "$(dirname "$0")/../.."
for i in 0 1 2 3 4 5; do
  eval "$(.venv/Scripts/python.exe -m flight_agent.evaluation.rolling env $i)"
  export FLIGHT_MODEL_DIR="$PWD/dataset/data/processed/rolling_origin_final/$FLIGHT_FOLD"
  export FLIGHT_REPORTS_DIR="$PWD/reports/world_eval/realistic/$FLIGHT_FOLD"
  export FLIGHT_WORLD=realistic
  mkdir -p "$FLIGHT_REPORTS_DIR"
  echo "=== $FLIGHT_FOLD $(date +%T)"
  .venv/Scripts/python.exe -m flight_agent.evaluation.policy_tuning --n 200 --workers ${WORKERS:-2} 2>&1 | grep -v Warning
done
echo "=== done $(date +%T)"
