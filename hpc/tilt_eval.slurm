#!/bin/bash
# Review item 8 (ordered-logit transitions): evaluate condition-dependent transition rows on every fold.
# Each task copies its fold's item-4 models (rolling_origin_pooling/<fold>) to rolling_origin_tilt/<fold>
# (the originals are not modified), fits the transition tilt (ordered_logit.py), then runs backtest,
# accuracy and harness into reports/tilt_eval/<fold>.
# CPU only: runs on the gpu node's spare CPU cores and requests no GPU.
#   sbatch --array=0-5 hpc/tilt_eval.slurm
#SBATCH --job-name=fa-tilt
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
export FLIGHT_MODEL_DIR="$PWD/dataset/data/processed/rolling_origin_tilt/$FLIGHT_FOLD"
export FLIGHT_REPORTS_DIR="$PWD/reports/tilt_eval/$FLIGHT_FOLD"
mkdir -p "$FLIGHT_MODEL_DIR" "$FLIGHT_REPORTS_DIR"
cp "$SRC"/* "$FLIGHT_MODEL_DIR"/
echo "fold $FLIGHT_FOLD: models $FLIGHT_MODEL_DIR, reports $FLIGHT_REPORTS_DIR, node $(hostname), start $(date -u)"
step() { echo; echo "===== $1  ($(date -u +%H:%M:%S))"; }
step "transition tilt (ordered logit)";   $PY -m flight_agent.w11_temporal.ordered_logit fit | tail -4
step "hazard model";                     $PY -c "from flight_agent.data.store import WeatherStore as W; from flight_agent.w11_temporal.hazard import BLMHazard as B; m = B.load_or_fit(W.load()); print('hazard adopted', m.adopted, 'Venn-Abers tables', len(m.venn_abers))"
step "backtest";                         $PY -m flight_agent backtest --n-test "$N_TEST" --n-train 80
step "accuracy";                         $PY -m flight_agent.evaluation.accuracy > /dev/null
step "harness";                          $PY -m flight_agent evaluate --note "fold $FLIGHT_FOLD, ordered-logit transitions (item 8), job ${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID}" | head -14
echo; echo "done $(date -u)"
