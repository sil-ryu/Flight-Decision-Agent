#!/bin/bash
# Item 3, step 1: rebuild the data store from every raw winter, per-winter QC, tests, learning curve.
# Raw files are downloaded beforehand on the login node: python -m flight_agent.data.fetch_iem
#SBATCH --job-name=fa-prep
#SBATCH --partition=compute
#SBATCH --nodes=1
#SBATCH --ntasks=1
#SBATCH --cpus-per-task=4
#SBATCH --mem=48G
#SBATCH --time=04:00:00
#SBATCH --output=hpc/logs/%x-%j.out
set -euo pipefail
cd "$SLURM_SUBMIT_DIR"
PY="$PWD/env/bin/python"
export PYTHONUNBUFFERED=1 PYTHONIOENCODING=utf-8 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
echo "node $(hostname), ${SLURM_CPUS_PER_TASK} cpus, start $(date -u)"
step() { echo; echo "===== $1  ($(date -u +%H:%M:%S))"; }

step "rebuild the data store from all raw winters"
$PY -c "
from flight_agent.data.store import WeatherStore
s = WeatherStore.load(rebuild=True)
print(f'{len(s.metar):,} METARs, {sum(len(v) for v in s.tafs.values()):,} TAFs, {len(s.pireps):,} PIREPs, period {s.period}')
import resource; print('peak RSS GB', round(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1e6, 2))"
step "per-winter data quality";  $PY -m flight_agent.data.qc
step "full test suite";          $PY -m pytest -q
step "learning curve";           $PY -m flight_agent.evaluation.learning_curve --workers "$SLURM_CPUS_PER_TASK"
echo; echo "done $(date -u)"
