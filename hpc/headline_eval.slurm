#!/bin/bash
# Re-evaluate the default (headline) models without retraining: backtest, accuracy, harness on Feb-Mar 2026.
# Used after switching the W12 hold calibration off by default (FLIGHT_HOLD_CALIBRATION unset), and after the
# BOS 2026-03-16 22:46 METAR correction (rebuilds the store cache and the QC tables first).
#   sbatch hpc/headline_eval.slurm
#SBATCH --job-name=fa-headline
#SBATCH --partition=compute
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=2
#SBATCH --mem=24G
#SBATCH --time=03:00:00
#SBATCH --output=hpc/logs/%x-%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
PY="$PWD/env/bin/python"
export PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export FLIGHT_MODEL_DIR="$PWD/dataset/data/processed/rolling_origin/headline"
export FLIGHT_REPORTS_DIR="$PWD/reports/headline_eval"
unset FLIGHT_HOLD_CALIBRATION
mkdir -p "$FLIGHT_REPORTS_DIR"
echo "node $(hostname), models $FLIGHT_MODEL_DIR, reports $FLIGHT_REPORTS_DIR, start $(date -u)"
step() { echo; echo "===== $1  ($(date -u +%H:%M:%S))"; }

step "store";       $PY -c "from flight_agent.data.store import WeatherStore as W; s = W.load(); print(len(s.metar), 'METARs')"
step "data QC";     $PY -m flight_agent.data.qc
step "tests";       $PY -m pytest -q
step "backtest";    $PY -m flight_agent backtest --n-test 120 --n-train 80
step "accuracy";    $PY -m flight_agent.evaluation.accuracy
step "harness";     $PY -m flight_agent evaluate --note "headline re-run after the BOS 2026-03-16 22:46 METAR correction (test sample redrawn), job ${SLURM_JOB_ID}"
echo; echo "done $(date -u)"
