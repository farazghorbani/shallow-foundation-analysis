#!/usr/bin/env bash
# ==============================================================================
# AFE05 Shallow Foundation Bearing Capacity & Settlement Suite
# Turnkey Linux / macOS Launcher
# ==============================================================================

set -euo pipefail

cd "$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "============================================================================"
echo " AFE05 Shallow Foundation Bearing Capacity & Settlement Suite"
echo "============================================================================"

# --- 1. Locate Python 3.10+ interpreter ---
PY_CMD=""
for cand in python3 python; do
    if command -v "$cand" >/dev/null 2>&1; then
        if "$cand" -c "import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)" >/dev/null 2>&1; then
            PY_CMD="$cand"
            break
        fi
    fi
done

if [ -z "$PY_CMD" ]; then
    echo "[ERROR] Python 3.10 or newer is required but was not found on PATH."
    echo "Install Python 3.10+ (https://www.python.org/downloads/ or via Homebrew/apt) and re-run ./run_app.sh."
    exit 1
fi

echo "[1/3] Using Python interpreter: $PY_CMD"

# --- 2. Create local .venv on first run ---
VENV_PY=".venv/bin/python"
if [ ! -x "$VENV_PY" ]; then
    echo "[2/3] Creating local virtual environment in .venv ..."
    "$PY_CMD" -m venv .venv
else
    echo "[2/3] Found existing .venv environment."
fi

# --- 3. Install dependencies only if missing ---
if ! "$VENV_PY" -c "import numpy, scipy, matplotlib, pandas, streamlit" >/dev/null 2>&1; then
    echo "[3/3] Installing required packages from requirements.txt (first run only)..."
    "$VENV_PY" -m pip install --upgrade pip >/dev/null 2>&1 || true
    "$VENV_PY" -m pip install -r requirements.txt
else
    echo "[3/3] All runtime dependencies are already installed."
fi

# --- 4. Pick 8501 if free, otherwise select an available port ---
APP_PORT="$("$VENV_PY" -c "import socket; s=socket.socket(); r=s.connect_ex(('127.0.0.1',8501)); s.close(); s2=socket.socket(); s2.bind(('127.0.0.1',0)); free=s2.getsockname()[1]; s2.close(); print(8501 if r!=0 else free)")"

echo ""
echo "Launching Streamlit GUI on http://localhost:${APP_PORT} ..."
echo "Press Ctrl+C to stop the application."
echo ""

exec "$VENV_PY" -m streamlit run app.py --server.port "$APP_PORT"
