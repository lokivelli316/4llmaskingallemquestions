#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
INTERVAL="${HISTORY_SCAN_SECONDS:-30}"
case "$INTERVAL" in *[!0-9]*|'') echo 'HISTORY_SCAN_SECONDS must be a positive integer';exit 2;; esac
if [ "$INTERVAL" -lt 5 ]; then echo 'Min scan interval 5 sec';exit 2;fi
while true;do "$HERE/scan-inbox.sh";sleep "$INTERVAL";done
