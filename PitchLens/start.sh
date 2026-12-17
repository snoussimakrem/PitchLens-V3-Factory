#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
if [ ! -d .venv ]; then python3 -m venv .venv; fi
if ! cmp -s requirements.txt .venv/installed.txt; then
    .venv/bin/python -m pip install -r requirements.txt
    cp requirements.txt .venv/installed.txt
fi
if [ ! -e .env ]; then cp .env.example .env; fi
exec .venv/bin/python -m uvicorn app:app --host 127.0.0.1 --port 8000
