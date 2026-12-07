#!/usr/bin/env bash
set -euo pipefail

: "${RCLONE_HTTP_URL:?RCLONE_HTTP_URL is required, e.g. https://USER:PASS@xxx.trycloudflare.com/}"

DEST="${1:-./downloads}"
BACKEND="${CLIENT:-rclone}"
TRANSFERS="${TRANSFERS:-8}"
STREAMS="${STREAMS:-4}"
RETRIES="${RETRIES:-10}"

FILTERS=()
[[ -n "${INCLUDE:-}" ]] && FILTERS+=(--include "$INCLUDE")
[[ -n "${EXCLUDE:-}" ]] && FILTERS+=(--exclude "$EXCLUDE")

case "$BACKEND" in
  rclone)
    rclone copy :http: "$DEST" \
      --transfers "$TRANSFERS" \
      --multi-thread-streams "$STREAMS" \
      --retries "$RETRIES" \
      --stats 1m \
      "${FILTERS[@]}"
    ;;

  aria2|aria2c)
    : "${RCLONE_USER:?RCLONE_USER is required for the aria2 backend}"
    : "${RCLONE_PASS:?RCLONE_PASS is required for the aria2 backend}"

    # Derive the credential-free base URL from RCLONE_HTTP_URL unless overridden.
    BASE="${RCLONE_BASE_URL:-}"
    if [[ -z "$BASE" ]]; then
      if [[ "$RCLONE_HTTP_URL" == *@* ]]; then
        BASE="${RCLONE_HTTP_URL%%://*}://${RCLONE_HTTP_URL#*@}"
      else
        BASE="$RCLONE_HTTP_URL"
      fi
    fi
    BASE="${BASE%/}/"

    PATHS="$(mktemp)"
    URLS="$(mktemp)"
    trap 'rm -f "$PATHS" "$URLS"' EXIT

    rclone lsf :http: --files-only --format p > "$PATHS"
    while IFS= read -r path; do
      [[ -n "${INCLUDE:-}" && "$path" != $INCLUDE ]] && continue
      [[ -n "${EXCLUDE:-}" && "$path" == $EXCLUDE ]] && continue
      printf '%s%s\n' "$BASE" "$path"
    done < "$PATHS" > "$URLS"

    aria2c -c -i "$URLS" -d "$DEST" \
      -j "$TRANSFERS" -x "$STREAMS" -s "$STREAMS" \
      --max-tries "$RETRIES" \
      --http-user="$RCLONE_USER" --http-password="$RCLONE_PASS"
    ;;

  *)
    echo "Unknown CLIENT: $BACKEND (expected rclone or aria2)" >&2
    exit 1
    ;;
esac
