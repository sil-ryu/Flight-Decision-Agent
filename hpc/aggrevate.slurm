#!/bin/bash
# Review item 9: AggreVaTe-style evaluation function for depth-limited game search (Week 4), on the
# headline fold's final models (rolling_origin_tilt/headline), training months only.
# CPU only: runs on the gpu node's spare CPU cores and requests no GPU.
#   sbatch hpc/aggrevate.slurm
#SBATCH --job-name=fa-aggrevate
#SBATCH --partition=gpu
#SBATCH --qos=ai
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=6
#SBATCH --mem=12G
#SBATCH --time=03:00:00
#SBATCH --output=hpc/logs/%x-%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
PY="$PWD/env/bin/python"
export PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
unset FLIGHT_HOLD_CALIBRATION FLIGHT_COVARIATE_HAZARD FLIGHT_POOLING FLIGHT_ORDERED_LOGIT FLIGHT_POLICY_TUNING
eval "$($PY -m flight_agent.evaluation.rolling env 0)"
export FLIGHT_MODEL_DIR="$PWD/dataset/data/processed/rolling_origin_tilt/$FLIGHT_FOLD"
export FLIGHT_REPORTS_DIR="$PWD/reports/aggrevate"
mkdir -p "$FLIGHT_REPORTS_DIR"
echo "fold $FLIGHT_FOLD, models $FLIGHT_MODEL_DIR, node $(hostname), start $(date -u)"
$PY -m flight_agent.w04_games.aggrevate --n 300 --workers "$SLURM_CPUS_PER_TASK"
echo; echo "done $(date -u)"
