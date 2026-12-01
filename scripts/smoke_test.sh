#!/usr/bin/env bash
# Usage: scripts/smoke_test.sh http://host:8000
# Waits for /healthz, submits a simulation, polls until COMPLETED. Non-zero exit on failure.
set -euo pipefail

BASE_URL="${1:?usage: $0 <base-url>}"
RETRIES="${RETRIES:-30}"

log() { printf '[%s] %s\n' "$(date +%T)" "$*"; }

log "Waiting for ${BASE_URL}/healthz"
for ((i = 1; i <= RETRIES; i++)); do
  if curl -fsS "${BASE_URL}/healthz" >/dev/null 2>&1; then break; fi
  [[ $i -eq $RETRIES ]] && { log "service never became healthy"; exit 1; }
  sleep 2
done

JOB_ID=$(curl -fsS -X POST "${BASE_URL}/simulations" \
  -H 'Content-Type: application/json' -d '{"throttle":1.0,"duration_s":20}' | jq -r .job_id)
log "Submitted job ${JOB_ID}"

for ((i = 1; i <= RETRIES; i++)); do
  STATUS=$(curl -fsS "${BASE_URL}/simulations/${JOB_ID}" | jq -r .status)
  log "status=${STATUS}"
  case "$STATUS" in
    COMPLETED) log "Smoke test passed"; exit 0 ;;
    FAILED)    log "Job failed"; exit 1 ;;
  esac
  sleep 2
done
log "Timed out waiting for job"; exit 1
