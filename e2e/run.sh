#!/usr/bin/env bash
# Runs the e2e tests of one language: starts the rig, runs the Bruno collection, and always stops the rig.
#   e2e/run.sh <python|typescript>
# The JUnit report is written to e2e/results/<language>.xml, the compose logs to e2e/results/<language>.log.
set -euo pipefail

BRUNO_CLI_VERSION=4.3.0

language=${1:-}
case "${language}" in
python | typescript) ;;
*)
    echo "usage: $0 <python|typescript>" >&2
    exit 2
    ;;
esac

cd "$(dirname "$0")"
mkdir -p results
compose=(docker compose --profile "${language}")

cleanup() {
    "${compose[@]}" logs --no-color >"results/${language}.log" 2>&1 || true
    "${compose[@]}" down -v --remove-orphans
}
trap cleanup EXIT

if ! "${compose[@]}" up --build --wait --wait-timeout 300; then
    "${compose[@]}" logs --no-color --tail 100
    exit 1
fi

if ! (cd bruno && npx --yes "@usebruno/cli@${BRUNO_CLI_VERSION}" run --env "${language}" \
    --reporter-junit "../results/${language}.xml"); then
    "${compose[@]}" logs --no-color --tail 100
    exit 1
fi
