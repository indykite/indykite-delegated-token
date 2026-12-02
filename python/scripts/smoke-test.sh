#!/usr/bin/env bash
# Installs the package into a clean virtual environment, outside of the checkout, and runs the samples with it:
# the sample MCP server must list its tools and the sample A2A agent must serve its card.
#
# Usage: scripts/smoke-test.sh <requirement> <version>
#   requirement  what to install, with the extras the samples need, such as
#                'indykite-delegated-token[mcp,a2a]==0.1.0' (from PyPI) or
#                'indykite-delegated-token[mcp,a2a] @ file:///path/to/the.whl' (a local build)
#   version      the version that the installed package must report
#
# Environment:
#   PYTHON            Python version of the environment (default 3.14)
#   INSTALL_ATTEMPTS  how often to try the installation, 20 seconds apart, as a new version can take a few minutes to
#                     show on PyPI (default 1)
set -euo pipefail

if [[ $# -ne 2 ]]; then
    echo "Usage: $0 <requirement> <version>" >&2
    exit 2
fi
requirement=$1
version=$2
attempts=${INSTALL_ATTEMPTS:-1}
examples=$(cd "$(dirname "$0")/../examples" && pwd)

work=$(mktemp -d)
cleanup() {
    local pids
    pids=$(jobs -p)
    if [[ -n ${pids} ]]; then
        # shellcheck disable=SC2086 # one PID per word
        kill ${pids} 2>/dev/null || true
    fi
    rm -rf "${work}"
}
trap cleanup EXIT
# Not the checkout, so that nothing is imported from it
cd "${work}"

uv venv --quiet --no-project --python "${PYTHON:-3.14}" venv
py=${work}/venv/bin/python

for ((attempt = 1; ; attempt++)); do
    if uv pip install --quiet --no-cache --python "${py}" "${requirement}"; then
        break
    fi
    if ((attempt >= attempts)); then
        echo "::error::could not install ${requirement}" >&2
        exit 1
    fi
    echo "Not installable yet (attempt ${attempt} of ${attempts}), retrying in 20 seconds"
    sleep 20
done

echo "Installed package"
"${py}" - "${version}" "${work}/venv" <<'EOF'
import sys

import indykite_delegated_token as package

version, venv = sys.argv[1], sys.argv[2]
assert package.__version__ == version, f"version {package.__version__}, expected {version}"
assert package.__file__.startswith(venv), f"imported from {package.__file__}, not from the environment"
print(f"  {package.__name__} {package.__version__} from {package.__file__}")
EOF

# Unreachable targets: the samples only call them when a tool or a message asks them to
export TARGET_MCP_URL=http://127.0.0.1:9/mcp TARGET_AGENT_URL=http://127.0.0.1:9 HOST=127.0.0.1

PORT=18001 "${py}" "${examples}/sample_mcp_server/server.py" >server.log 2>&1 &
PORT=18002 "${py}" "${examples}/sample_a2a_agent/agent.py" >agent.log 2>&1 &

wait_healthy() {
    if ! curl --fail --silent --retry 30 --retry-delay 1 --retry-connrefused "$1/healthz" >/dev/null; then
        echo "::error::$1 did not start" >&2
        cat "$2" >&2
        exit 1
    fi
}
wait_healthy http://127.0.0.1:18001 server.log
wait_healthy http://127.0.0.1:18002 agent.log

echo "Sample MCP server"
"${py}" - http://127.0.0.1:18001/mcp <<'EOF'
import asyncio
import sys

from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client


async def main(url: str) -> None:
    async with streamable_http_client(url) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        tools = sorted(tool.name for tool in (await session.list_tools()).tools)
    assert {"call_mcp_tool", "ask_agent"} <= set(tools), f"tools {tools}"
    print(f"  tools {tools}")


asyncio.run(main(sys.argv[1]))
EOF

echo "Sample A2A agent"
"${py}" - http://127.0.0.1:18002 <<'EOF'
import json
import sys
import urllib.request

with urllib.request.urlopen(f"{sys.argv[1]}/.well-known/agent-card.json", timeout=5) as response:  # nosec B310
    card = json.load(response)
skills = sorted(skill["id"] for skill in card.get("skills", []))
assert card.get("name") == "sample-a2a-agent", f"card {card}"
assert "call_mcp_tool" in skills, f"skills {skills}"
print(f"  card {card['name']!r}, skills {skills}")
EOF

echo "Smoke test passed"
