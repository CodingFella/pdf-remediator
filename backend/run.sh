#!/usr/bin/env bash
set -e

ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"

if [ ! -d ".venv" ]; then
  echo "Creating virtual environment..."
  python3.12 -m venv .venv
fi

source .venv/bin/activate

pip install -q -r requirements.txt

uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
