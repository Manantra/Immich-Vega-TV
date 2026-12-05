#!/usr/bin/env bash
# SPDX-License-Identifier: GPL-3.0-only
set -euo pipefail
# No developer-machine invocation, no implicit auto-trigger.
[[ "${GITHUB_ACTIONS:-}" == true && "${RUNNER_ENVIRONMENT:-}" == github-hosted &&
   "${GITHUB_EVENT_NAME:-}" == workflow_dispatch &&
   "${GITHUB_REPOSITORY:-}" == Manantra/Immich-Vega-TV &&
   "${GITHUB_REF:-}" == refs/heads/feature/immich-photo-mvp &&
   "${IMMICH_HOSTED_CONTRACT_APPROVED:-}" == 1 &&
   "${GITHUB_RUN_ID:-}" =~ ^[0-9]+$ && "${GITHUB_RUN_ATTEMPT:-}" =~ ^[0-9]+$ &&
   -d "${RUNNER_TEMP:-/nonexistent}" ]] || {
    echo 'Refusing: requires explicitly approved disposable hosted workflow.' >&2; exit 1;
}
[[ "$(uname -s):$(uname -m)" == Linux:x86_64 ]] || exit 1
command -v ffmpeg >/dev/null && command -v ffprobe >/dev/null || { echo "Missing runner FFmpeg tools." >&2; exit 1; }
# Keep the short-lived workflow token out of every other child process.
metadata_token="${IMMICH_METADATA_TOKEN:-}"
unset IMMICH_METADATA_TOKEN
[[ -n "$metadata_token" ]] || { echo 'Missing hosted metadata token.' >&2; exit 1; }
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
grep -Fxq 'const LIVE_CONNECTIONS_ENABLED = false;' "$root/src/ImmichApp.tsx"
# The entire daemon must be empty; never touch an existing workload.
[[ -z "${DOCKER_HOST:-}" && -z "${DOCKER_CONTEXT:-}" ]]
[[ "$(docker context show)" == default ]]
[[ "$(docker context inspect default --format '{{.Endpoints.docker.Host}}')" == unix:///var/run/docker.sock ]]
existing="$(docker ps -aq)"
[[ -z "$existing" ]] || { echo 'Docker runner is not empty.' >&2; exit 1; }
[[ "$(docker info --format '{{.MemTotal}}')" -ge 7516192768 ]]
awk '/^MemAvailable:/ {exit !($2 >= 6291456)}' /proc/meminfo
[[ "$(nproc)" -ge 2 ]]
[[ "$(df -Pk "$RUNNER_TEMP" | awk 'END{print $4}')" -ge 12582912 ]]
python3 - <<'PY'
import socket
with socket.socket() as sock:
    sock.bind(("127.0.0.1",18283))
PY
umask 077
scratch="$(mktemp -d "$RUNNER_TEMP/immich-contract.XXXXXXXX")"
project="immich-contract-$GITHUB_RUN_ID-$GITHUB_RUN_ATTEMPT"
compose=(docker compose --project-name "$project" --project-directory "$scratch" --env-file "$scratch/.env" -f "$scratch/compose.yaml")
started=0
cleanup() {
  local result=$?
  trap - EXIT
  if [[ "$started" == 1 ]]; then
    if [[ "$result" != 0 ]]; then
      echo 'Scoped container state before cleanup:'
      timeout 30 python3 "$root/tests/immich-hosted/startup_diagnostics.py" "$project" || echo 'Scoped diagnostics unavailable.'
    fi
    if ! timeout 90 "${compose[@]}" down --volumes --remove-orphans >/dev/null 2>&1; then
      echo 'Scoped cleanup failed; disposable runner teardown required.' >&2; result=1
    fi
    local containers volumes networks
    if ! containers="$(docker ps -aq --filter "label=com.docker.compose.project=$project")" ||
       ! volumes="$(docker volume ls -q --filter "label=com.docker.compose.project=$project")" ||
       ! networks="$(docker network ls -q --filter "label=com.docker.compose.project=$project")" ||
       [[ -n "$containers$volumes$networks" ]]; then
      echo 'Scoped cleanup verification failed.' >&2; result=1
    else
      echo 'PASS scoped cleanup verification.'
    fi
  fi
  rm -rf -- "$scratch"
  exit "$result"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
cp "$root/tests/immich-hosted/"{compose.yaml,immich.json} "$scratch/"
python3 - "$scratch/.env" <<'PY'
import secrets,sys
from pathlib import Path
Path(sys.argv[1]).write_text("DB_PASSWORD="+secrets.token_hex(32)+"\nDB_USERNAME=fixture\nDB_DATABASE_NAME=fixture\nDB_HOSTNAME=database\nREDIS_HOSTNAME=redis\nIMMICH_VERSION=v3.4.2\n")
PY
# Avoid leaking rendered credentials, even when validation fails.
if ! "${compose[@]}" config --format json > "$scratch/rendered.json" 2>/dev/null; then
  echo 'Compose configuration failed.' >&2; exit 1
fi
env -u PYTHONOPTIMIZE python3 "$root/tests/immich-hosted/validate_config.py" "$scratch/rendered.json" "$project" "$scratch"
# Check for collisions before any pull/start. Do not remove anything preexisting.
volumes="$(docker volume ls -q --filter "label=com.docker.compose.project=$project")"
networks="$(docker network ls -q --filter "label=com.docker.compose.project=$project")"
[[ -z "$volumes$networks" ]]
# Names as well as labels must be unused (including unlabeled resources).
volume_names="$(docker volume ls -q)"
network_names="$(docker network ls --format '{{.Name}}')"
for name in "${project}_fixture-library" "${project}_fixture-postgres"; do
  if grep -Fxq "$name" <<< "$volume_names"; then exit 1; fi
done
if grep -Fxq "${project}_default" <<< "$network_names"; then exit 1; fi
# Fail closed on upstream review drift, before downloading or running images.
IMMICH_METADATA_TOKEN="$metadata_token" timeout 60 python3 "$root/tests/immich-hosted/review_upstream.py"
unset metadata_token
echo 'Pulling pinned official test images.'
timeout 420 "${compose[@]}" pull --quiet
existing="$(docker ps -aq)"
[[ -z "$existing" ]] || { echo 'Docker runner is no longer empty.' >&2; exit 1; }
started=1
if ! timeout 240 "${compose[@]}" up -d --no-build --pull never >/dev/null 2>&1; then
  echo 'Test server startup failed.' >&2; exit 1
fi
echo 'Running isolated API contract.'
timeout 420 python3 -u "$root/tests/immich-hosted/contract.py"
echo 'PASS actual Immich contract; removing disposable project.'
