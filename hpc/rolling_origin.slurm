#!/bin/bash
# Item 3, step 2: one rolling-origin fold per array task (folds in flight_agent/evaluation/rolling.py).
# Each fold trains on every winter before its test period and writes to its own folders.
#   sbatch --dependency=afterok:<prep job> --array=0-5%2 hpc/rolling_origin.slurm
#SBATCH --job-name=fa-fold
#SBATCH --partition=compute
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=06:00:00
#SBATCH --output=hpc/logs/%x-%A_%a.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
PY="$PWD/env/bin/python"
export PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
eval "$($PY -m flight_agent.evaluation.rolling env "$SLURM_ARRAY_TASK_ID")"
mkdir -p "$FLIGHT_MODEL_DIR" "$FLIGHT_REPORTS_DIR"
echo "fold $FLIGHT_FOLD: train < $FLIGHT_TRAIN_END, test [$FLIGHT_TRAIN_END, $FLIGHT_TEST_END), $N_TEST test flights"
echo "node $(hostname), ${SLURM_CPUS_PER_TASK} cpus, start $(date -u)"
step() { echo; echo "===== $1  ($(date -u +%H:%M:%S))"; }

step "train (all W1-W12 stages, calibration on ${SLURM_CPUS_PER_TASK} workers)"
$PY -m flight_agent train --workers "$SLURM_CPUS_PER_TASK" --calibration-n 3000
step "backtest on the fold's test period";  $PY -m flight_agent backtest --n-test "$N_TEST" --n-train 80
step "accuracy";                             $PY -m flight_agent.evaluation.accuracy
step "evaluation harness";                   $PY -m flight_agent evaluate --note "rolling-origin fold $FLIGHT_FOLD, job ${SLURM_ARRAY_JOB_ID}_${SLURM_ARRAY_TASK_ID}"
echo; echo "done $(date -u)"
