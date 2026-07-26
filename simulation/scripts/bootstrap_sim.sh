#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"; cd "$ROOT"
python3 -m venv .venv; source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
python tools/validate_config.py
python tools/generate_urdf.py
pytest -q tests
echo "Dinergate simulation starter is ready."
