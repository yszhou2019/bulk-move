#!/usr/bin/env bash
set -euo pipefail

: "${RCLONE_USER:?RCLONE_USER is required}"
: "${RCLONE_PASS:?RCLONE_PASS is required}"

SHARE_DIR="${SHARE_DIR:-$PWD}"
PORT="${PORT:-8080}"

rclone serve http "$SHARE_DIR" \
  --addr "127.0.0.1:$PORT" \
  --user "$RCLONE_USER" \
  --pass "$RCLONE_PASS" \
  --read-only &
RCLONE_PID=$!

cleanup() {
  kill "$RCLONE_PID" 2>/dev/null || true
}
trap cleanup EXIT

echo "Serving $SHARE_DIR on http://127.0.0.1:$PORT"
echo "Starting Cloudflare quick tunnel (Ctrl-C to stop, then re-run for a new URL)"
cloudflared tunnel --url "http://127.0.0.1:$PORT"
