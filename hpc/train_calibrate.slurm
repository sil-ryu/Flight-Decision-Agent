#!/bin/bash
# Full training + W12 hold calibration + test-month evaluation on one CPU node.
#SBATCH --job-name=flight-agent
#SBATCH --partition=compute
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=12
#SBATCH --mem=32G
#SBATCH --time=04:00:00
#SBATCH --output=hpc/logs/%x-%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
PY="$PWD/env/bin/python"
export PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1   # one thread per worker process
echo "node $(hostname), ${SLURM_CPUS_PER_TASK} cpus, start $(date -u)"

step() { echo; echo "===== $1  ($(date -u +%H:%M:%S))"; }
step "unit tests";            $PY -m pytest -q -x tests/test_calibration_harness.py
step "train (rebuild data from raw, all W1-W12 stages, calibration on ${SLURM_CPUS_PER_TASK} workers)"
$PY -m flight_agent train --rebuild-data --workers "$SLURM_CPUS_PER_TASK"
step "full test suite";       $PY -m pytest -q
step "backtest on the test months (single final look)"
$PY -m flight_agent backtest --n-test 120 --n-train 80
step "accuracy";              $PY -m flight_agent.evaluation.accuracy
step "evaluation harness";    $PY -m flight_agent evaluate --note "W12 hold calibration + harness, job ${SLURM_JOB_ID}"
echo; echo "done $(date -u)"
