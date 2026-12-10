#!/bin/bash
# Review item 6 (policy tuning): tune risk tolerance and the planning hold penalty on each rolling-origin
# fold's training months, then, only where the one-standard-error rule adopts a setting, replay the fold's
# test months with the tuned agent (backtest adds the "untuned settings" ablation).
# Starts from the item-8 fold models (rolling_origin_tilt/<fold>), copied so they are not modified.
# CPU only: runs on the gpu node's spare CPU cores and requests no GPU.
#   sbatch --array=0-5 hpc/policy_eval.slurm
#SBATCH --job-name=fa-policy
#SBATCH --partition=gpu
#SBATCH --qos=ai
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=3
#SBATCH --mem=10G
#SBATCH --time=05:00:00
#SBATCH --output=hpc/logs/%x-%A_%a.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
PY="$PWD/env/bin/python"
export PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
unset FLIGHT_HOLD_CALIBRATION FLIGHT_COVARIATE_HAZARD FLIGHT_POOLING FLIGHT_POLICY_TUNING
eval "$($PY -m flight_agent.evaluation.rolling env "$SLURM_ARRAY_TASK_ID")"
SRC="$PWD/dataset/data/processed/rolling_origin_tilt/$FLIGHT_FOLD"
export FLIGHT_MODEL_DIR="$PWD/dataset/data/processed/rolling_origin_policy/$FLIGHT_FOLD"
export FLIGHT_REPORTS_DIR="$PWD/reports/policy_eval/$FLIGHT_FOLD"
mkdir -p "$FLIGHT_MODEL_DIR" "$FLIGHT_REPORTS_DIR"
cp "$SRC"/* "$FLIGHT_MODEL_DIR"/
rm -f "$FLIGHT_MODEL_DIR/policy.json"
echo "fold $FLIGHT_FOLD: models $FLIGHT_MODEL_DIR, reports $FLIGHT_REPORTS_DIR, node $(hostname), start $(date -u)"
step() { echo; echo "===== $1  ($(date -u +%H:%M:%S))"; }
step "policy tuning (training months)"
$PY -m flight_agent.evaluation.policy_tuning --n 200 --workers "$SLURM_CPUS_PER_TASK" | tail -16
if $PY -c "import json,sys; sys.exit(0 if json.load(open('$FLIGHT_MODEL_DIR/policy.json'))['adopted'] else 1)"; then
  step "backtest (tuned agent + untuned ablation)"; $PY -m flight_agent backtest --n-test "$N_TEST" --n-train 80
  step "accuracy";                                  $PY -m flight_agent.evaluation.accuracy > /dev/null
else
  echo "defaults kept on this fold: the test-month agent is unchanged, no replay needed"
fi
echo; echo "done $(date -u)"
