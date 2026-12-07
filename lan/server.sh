#!/usr/bin/env bash
set -euo pipefail

: "${RCLONE_USER:?RCLONE_USER is required}"
: "${RCLONE_PASS:?RCLONE_PASS is required}"

SHARE_DIR="${SHARE_DIR:-$PWD}"
PORT="${PORT:-8080}"
BIND_ADDR="${BIND_ADDR:-0.0.0.0}"

echo "Serving $SHARE_DIR on http://$BIND_ADDR:$PORT"
echo "Find this machine's LAN IP (hostname -I / ipconfig) and use it on the client."

exec rclone serve http "$SHARE_DIR" \
  --addr "$BIND_ADDR:$PORT" \
  --user "$RCLONE_USER" \
  --pass "$RCLONE_PASS" \
  --read-only
