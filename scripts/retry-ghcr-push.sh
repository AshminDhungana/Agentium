#!/usr/bin/env bash
# Retry transient GitHub Container Registry (GHCR) push errors.
#
# GHCR can reject a manifest right after accepting the referenced blobs
# ("unknown: blob unknown to registry") or briefly report "manifest unknown"
# after a tag update. These are read-after-write lag errors, not build errors,
# and usually succeed a few seconds later. Retry only these transient failures
# with bounded exponential backoff; fail fast on real build errors.
set -uo pipefail

MAX_ATTEMPTS="${MAX_ATTEMPTS:-4}"
INITIAL_DELAY="${INITIAL_DELAY:-15}"

if [ "$#" -eq 0 ]; then
  echo "usage: $0 <command> [args...]" >&2
  exit 2
fi

attempt=1
delay="$INITIAL_DELAY"
while true; do
  log_file="$(mktemp)"
  "$@" 2>&1 | tee "$log_file"
  status=${PIPESTATUS[0]}

  if [ "$status" -eq 0 ]; then
    rm -f "$log_file"
    exit 0
  fi

  if ! grep -Eqi \
    'blob unknown to registry|manifest unknown|blob upload unknown|failed to push|error pushing manifest|received unexpected HTTP status|502 Bad Gateway|503 Service Unavailable|504 Gateway Timeout|i/o timeout|connection reset by peer|TLS handshake timeout' \
    "$log_file"; then
    rm -f "$log_file"
    exit "$status"
  fi

  if [ "$attempt" -ge "$MAX_ATTEMPTS" ]; then
    echo "::error::Registry push failed after ${attempt} attempt(s)." >&2
    rm -f "$log_file"
    exit "$status"
  fi

  echo "::warning::Transient registry error on attempt ${attempt}/${MAX_ATTEMPTS}; retrying in ${delay}s..." >&2
  rm -f "$log_file"
  sleep "$delay"
  attempt=$((attempt + 1))
  delay=$((delay * 2))
done
