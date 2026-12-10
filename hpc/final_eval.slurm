#!/bin/bash
# Final defaults on every rolling-origin fold: covariate BLM hazard on (item 5), airport models off (item 4),
# transition tilt off (item 8), hold calibration off, default risk settings (item 6).
# Uses a copy of each fold's item-4 models (rolling_origin_pooling/<fold>, which include the fitted but now
# unused airport models, so the backtest adds them as an ablation); reports go to reports/final_eval/<fold>.
# CPU only: runs on the gpu node's spare CPU cores and requests no GPU.
#   sbatch --array=0-5 hpc/final_eval.slurm
#SBATCH --job-name=fa-final
#SBATCH --partition=gpu
#SBATCH --qos=ai
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=12G
#SBATCH --time=02:00:00
#SBATCH --output=hpc/logs/%x-%A_%a.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
PY="$PWD/env/bin/python"
export PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
unset FLIGHT_HOLD_CALIBRATION FLIGHT_COVARIATE_HAZARD FLIGHT_POOLING FLIGHT_ORDERED_LOGIT FLIGHT_POLICY_TUNING
eval "$($PY -m flight_agent.evaluation.rolling env "$SLURM_ARRAY_TASK_ID")"
SRC="$PWD/dataset/data/processed/rolling_origin_pooling/$FLIGHT_FOLD"
export FLIGHT_MODEL_DIR="$PWD/dataset/data/processed/rolling_origin_final/$FLIGHT_FOLD"
export FLIGHT_REPORTS_DIR="$PWD/reports/final_eval/$FLIGHT_FOLD"
mkdir -p "$FLIGHT_MODEL_DIR" "$FLIGHT_REPORTS_DIR"
cp "$SRC"/* "$FLIGHT_MODEL_DIR"/
echo "fold $FLIGHT_FOLD: models $FLIGHT_MODEL_DIR, reports $FLIGHT_REPORTS_DIR, node $(hostname), start $(date -u)"
step() { echo; echo "===== $1  ($(date -u +%H:%M:%S))"; }
step "backtest"; $PY -m flight_agent backtest --n-test "$N_TEST" --n-train 80
step "accuracy"; $PY -m flight_agent.evaluation.accuracy > /dev/null
step "harness";  $PY -m flight_agent evaluate --note "fold $FLIGHT_FOLD, final defaults, job ${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID}" | head -14
echo; echo "done $(date -u)"
