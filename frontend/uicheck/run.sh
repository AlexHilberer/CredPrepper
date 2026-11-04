#!/usr/bin/env bash
# Runs a browser check (review_flows.js or editor.js) in the Playwright image against http://localhost:5173; the backend must run with AUTH_MODE=local.
set -euo pipefail
cd "$(dirname "$0")/../.."
script="${1:?usage: frontend/uicheck/run.sh review_flows|editor}"
source <(grep -E '^TEST_USER_(USERNAME|PASSWORD)=' .env | sed 's/^/export /')
cid=$(docker create --network host -v "$PWD/frontend/public":/public:ro -w /work -e U="$TEST_USER_USERNAME" -e P="$TEST_USER_PASSWORD" mcr.microsoft.com/playwright:v1.48.0-jammy sh -c "npm i playwright@1.48.0 >/dev/null 2>&1; node $script.js")
trap 'docker rm "$cid" >/dev/null' EXIT
docker cp "frontend/uicheck/$script.js" "$cid:/work/$script.js"
docker start -a "$cid"
