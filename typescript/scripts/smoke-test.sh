#!/usr/bin/env bash
# Copyright (c) 2026 IndyKite
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
# http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

# Installs the package into copies of the samples, outside of the checkout, and runs them with it: the sample MCP
# server must list its tools and the sample A2A agent must serve its card.
#
# Usage: scripts/smoke-test.sh <spec> <version>
#   spec     what to install, as the value of a dependency in package.json, such as '0.1.0' (from npm) or
#            'file:/path/to/the.tgz' (a local build)
#   version  the version that the installed package must report
#
# Environment:
#   INSTALL_ATTEMPTS  how often to try the installation, 20 seconds apart, as a new version can take a few minutes to
#                     show on npm (default 1)
set -euo pipefail

if [[ $# -ne 2 ]]; then
    echo "Usage: $0 <spec> <version>" >&2
    exit 2
fi
spec=$1
version=$2
attempts=${INSTALL_ATTEMPTS:-1}
root=$(cd "$(dirname "$0")/.." && pwd)
name=$(node -p 'require(process.argv[1]).name' "${root}/package.json")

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
# Not the checkout, so that nothing is resolved from its node_modules
cd "${work}"

# Each sample gets its own copy, with the package from <spec> instead of the tarball of a local build
for sample in sample-mcp-server sample-a2a-agent; do
    mkdir "${sample}"
    cp "${root}/examples/${sample}/package.json" "${root}/examples/${sample}"/*.ts "${sample}/"
    node - "${sample}/package.json" "${name}" "${spec}" <<'EOF'
const fs = require("node:fs");
const [file, name, spec] = process.argv.slice(2);
const manifest = JSON.parse(fs.readFileSync(file, "utf8"));
if (!(name in manifest.dependencies)) {
  throw new Error(`${file} does not depend on ${name}`);
}
manifest.dependencies[name] = spec;
fs.writeFileSync(file, JSON.stringify(manifest, null, 2) + "\n");
EOF
done

npm_install=(npm install --omit=dev --no-audit --no-fund --prefer-online --no-update-notifier --loglevel=error)
for ((attempt = 1; ; attempt++)); do
    if (cd sample-mcp-server && "${npm_install[@]}"); then
        break
    fi
    if ((attempt >= attempts)); then
        echo "::error::could not install ${name}@${spec}" >&2
        exit 1
    fi
    echo "Not installable yet (attempt ${attempt} of ${attempts}), retrying in 20 seconds"
    sleep 20
done
(cd sample-a2a-agent && "${npm_install[@]}")

echo "Installed package"
for sample in sample-mcp-server sample-a2a-agent; do
    (cd "${sample}" && node - "${name}" "${version}" "${work}/${sample}" <<'EOF')
const { createRequire } = require("node:module");
const path = require("node:path");
const [name, version, dir] = process.argv.slice(2);
const file = createRequire(path.join(dir, "package.json")).resolve(`${name}/package.json`);
const { version: installed } = require(file);
if (installed !== version) {
  throw new Error(`version ${installed}, expected ${version}`);
}
if (!file.startsWith(path.join(dir, "node_modules") + path.sep)) {
  throw new Error(`resolved to ${file}, not to the sample's node_modules`);
}
console.log(`  ${name} ${installed} from ${path.dirname(file)}`);
EOF
done

# Unreachable targets: the samples only call them when a tool or a message asks them to
export TARGET_MCP_URL=http://127.0.0.1:9/mcp TARGET_AGENT_URL=http://127.0.0.1:9 HOST=127.0.0.1

(cd sample-mcp-server && PORT=18001 exec node server.ts) >server.log 2>&1 &
(cd sample-a2a-agent && PORT=18002 exec node main.ts) >agent.log 2>&1 &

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
# An .mjs file in the sample, so that the client of the sample's node_modules is imported
cat >sample-mcp-server/list-tools.mjs <<'EOF'
import { Client, StreamableHTTPClientTransport } from "@modelcontextprotocol/client";

const client = new Client({ name: "smoke-test", version: "1.0.0" });
await client.connect(new StreamableHTTPClientTransport(new URL(process.argv[2])));
const tools = (await client.listTools()).tools.map((tool) => tool.name).sort();
await client.close();
for (const tool of ["ask_agent", "call_mcp_tool"]) {
  if (!tools.includes(tool)) {
    throw new Error(`tools ${JSON.stringify(tools)}`);
  }
}
console.log(`  tools ${JSON.stringify(tools)}`);
EOF
node sample-mcp-server/list-tools.mjs http://127.0.0.1:18001/mcp

echo "Sample A2A agent"
node - http://127.0.0.1:18002 <<'EOF'
const response = await fetch(`${process.argv[2]}/.well-known/agent-card.json`, { signal: AbortSignal.timeout(5000) });
if (!response.ok) {
  throw new Error(`status ${response.status}`);
}
const card = await response.json();
const skills = (card.skills ?? []).map((skill) => skill.id).sort();
if (card.name !== "sample-a2a-agent" || !skills.includes("call_mcp_tool")) {
  throw new Error(`card ${JSON.stringify(card)}`);
}
console.log(`  card "${card.name}", skills ${JSON.stringify(skills)}`);
EOF

echo "Smoke test passed"
