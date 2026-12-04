#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
printf '\n[LLM HISTORY FORGE] Checking Termux Python...\n'
if ! command -v python >/dev/null 2>&1; then
  if command -v pkg >/dev/null 2>&1; then pkg install -y python; else echo 'Python unavailable; install Termux python package' >&2; exit 1; fi
fi
python - <<'PY'
import sqlite3,sys
print('Python:',sys.version.split()[0]);print('SQLite:',sqlite3.sqlite_version)
try:
 c=sqlite3.connect(':memory:');c.execute('CREATE VIRTUAL TABLE t USING fts5(x)');print('FTS5: PRESENT')
except Exception as e: print('FTS5: not available; LIKE fallback:',e)
PY
chmod +x "$HERE/server.py" "$HERE/start.sh" "$HERE/../1dm/1dm-open-gui.sh"
TOKEN="$(python "$HERE/server.py" token)"
printf '\nINSTALLED SOURCE: %s\n' "$(dirname "$HERE")"
printf 'TOKEN: %s\n' "$TOKEN"
printf 'Start: %s/start.sh\n' "$HERE"
printf 'GUI: http://127.0.0.1:8894/#token=%s\n\n' "$TOKEN"
