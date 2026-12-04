#!/data/data/com.termux/files/usr/bin/bash
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TOKEN="$(python "$HERE/../termux/server.py" token)"
URL="http://127.0.0.1:${HISTORY_PORT:-8894}/#token=${TOKEN}"
PKG="${1:-idm.internet.download.manager.plus}"
case "$PKG" in idm.internet.download.manager.plus|idm.internet.download.manager|idm.internet.download.manager.adm.lite) ;; *) echo 'Invalid 1DM package' >&2; exit 2;; esac
am start -a android.intent.action.VIEW -p "$PKG" -d "$URL"
