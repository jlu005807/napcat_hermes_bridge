#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

PYTHON_BIN="${PYTHON_BIN:-python3}"

echo "[check] using python: $PYTHON_BIN"
$PYTHON_BIN -m pip install -q ruff black
$PYTHON_BIN -m ruff check src tests main.py
$PYTHON_BIN -m black --check src tests main.py
$PYTHON_BIN -m compileall -q src tests main.py
PYTHONPATH=src $PYTHON_BIN -m unittest discover -s tests -v

echo "[check] all passed"
