#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/storage/downloads/llm-history-capture.user.js"
if [ ! -d "$HOME/storage/downloads" ];then
  echo 'Termux shared storage is not set up. Run: termux-setup-storage' >&2
  exit 1
fi
cp -f "$HERE/llm-history-capture.user.js" "$DEST"
chmod 600 "$DEST" || true
printf 'Staged user script: %s\nOpen it in the 1DM Userscripts manager.\n' "$DEST"
