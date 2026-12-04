#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
exec python server.py serve --port "${HISTORY_PORT:-8894}"
