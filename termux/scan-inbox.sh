#!/data/data/com.termux/files/usr/bin/bash
# Import only files deliberately placed in LLM_HISTORY_INBOX.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
INBOX="${HISTORY_INBOX:-$HOME/storage/downloads/LLM_HISTORY_INBOX}"
mkdir -p "$INBOX"
shopt -s nullglob nocaseglob
for file in "$INBOX"/*.zip "$INBOX"/*.json "$INBOX"/*.jsonl "$INBOX"/*.txt "$INBOX"/*.md "$INBOX"/*.csv "$INBOX"/*.html "$INBOX"/*.htm; do
  [ -f "$file" ] || continue
  echo "INDEXING: $file"
  python "$HERE/server.py" import "$file" || echo "IMPORT FAILED: $file" >&2
done
