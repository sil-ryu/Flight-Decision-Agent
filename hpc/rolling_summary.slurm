#!/bin/bash
# Item 3, step 3: pool the rolling-origin folds and run the evaluation harness on all of them.
#   sbatch --dependency=afterany:<array job> hpc/rolling_summary.slurm
#SBATCH --job-name=fa-summary
#SBATCH --partition=compute
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=1
#SBATCH --mem=24G
#SBATCH --time=01:00:00
#SBATCH --output=hpc/logs/%x-%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
export PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8
"$PWD/env/bin/python" -m flight_agent.evaluation.rolling summarize
