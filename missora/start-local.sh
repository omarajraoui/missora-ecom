#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
# A failed venv creation can leave python present but pip absent.
if [[ ! -x .venv/bin/python ]] || ! .venv/bin/python -m pip --version >/dev/null 2>&1; then
  if ! python3 -m venv .venv; then
    printf '\nInstallation Python incomplète. Dans WSL, exécute :\n  sudo apt update\n  sudo apt install python3-venv\nPuis relance ./start-local.sh\n' >&2
    exit 1
  fi
fi
if ! .venv/bin/python -m pip --version >/dev/null 2>&1; then
  printf 'pip absent de .venv. Installe python3-venv, puis relance ce script.\n' >&2
  exit 1
fi
.venv/bin/python -m pip install -r requirements.txt
if [[ ! -x dashboard/node_modules/.bin/vite ]]; then
  (cd dashboard && npm ci)
fi
# Explicit local mode: API runs on loopback, no Supabase account needed.
export SUPABASE_URL=""
export SUPABASE_ANON_KEY=""
export LLM_PROVIDER=ollama
export VITE_LOCAL_MODE=true
.venv/bin/python server.py &
api_pid=$!
cleanup() { kill "$api_pid" 2>/dev/null || true; }
trap cleanup EXIT
trap 'exit 130' INT TERM
sleep 1
if ! kill -0 "$api_pid" 2>/dev/null; then
  echo 'Impossible de démarrer l’API. Vérifie les erreurs ci-dessus.' >&2
  exit 1
fi
printf '\nDashboard : http://localhost:5173\nArrêt : Ctrl+C\n\n'
(cd dashboard && npm run dev -- --host 127.0.0.1 --port 5173 --strictPort)
