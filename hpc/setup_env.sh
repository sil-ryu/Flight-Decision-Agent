#!/bin/bash
# One-time: build the project's Python environment on the cluster login node.
# PyPI is not reachable from the cluster; conda-forge is. Versions match the laptop's .venv
# so models trained here unpickle there.
set -euo pipefail
cd "$(dirname "$0")/.."
ENV="$PWD/env"
if [ ! -x "$ENV/bin/python" ]; then
  mamba create -y -p "$ENV" -c conda-forge --override-channels \
    python=3.12 numpy=2.5.5 pandas=3.1.2 pyarrow=26.0.1 requests python-dotenv pytest
fi
"$ENV/bin/python" -c "import sys, numpy, pandas, pyarrow; print('env ok', sys.version.split()[0], numpy.__version__, pandas.__version__, pyarrow.__version__)"
