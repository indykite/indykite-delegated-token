# E2E tests

The sample MCP server and A2A agent of a language run behind the IndyKite agent gateway. They call echo targets
through their own gateways. The tests check that each target receives the delegated token with the full chain.

| Test | Path                                                                       |
| ---- | -------------------------------------------------------------------------- |
| T1   | user → gw-mcp-L → sample-mcp-L → gw-echo-mcp → echo-mcp (`call_mcp_tool`)  |
| T2   | user → gw-mcp-L → sample-mcp-L → gw-echo-a2a → echo-a2a (`ask_agent`)      |
| T3   | user → gw-agent-L → sample-agent-L → gw-echo-a2a → echo-a2a (text message) |
| T4   | user → gw-agent-L → sample-agent-L → gw-echo-mcp → echo-mcp (`mcp_tool`)   |

Each test checks:

- the target received `X-IK-Token`, issued by the token service, with `sub: alice` and the act chain
  `[<target gateway>, <sample gateway>]`, each level with `type: Agent`;
- for A2A targets, `A2A-Extensions` names `https://indykite.com/extensions/delegated-token/v1`;
- the text sent by the user comes back from the target.

The `90 Negative` folder checks that the sample gateways refuse a call without a token.

## Requirements

- Docker with Compose v2
- Node.js 22 or later, for the Bruno CLI
- GNU Make

The gateway and the token service are the public images
[`indykite/agent-gateway`](https://hub.docker.com/r/indykite/agent-gateway) and
[`indykite/token-service`](https://hub.docker.com/r/indykite/token-service). No login is needed. `.env` pins them by
version and digest, so a re-pushed tag cannot change what the tests run.

## Run

Run the tests of a language (default `typescript`). This builds the samples from this checkout, starts the rig, runs
the tests, and stops the rig:

```sh
make -C e2e test
make -C e2e test LANGUAGE=python
```

The JUnit report is written to `e2e/results/<language>.xml`, the compose logs to `e2e/results/<language>.log`.
`make test` calls `e2e/run.sh <language>`, which also works on its own.

To keep the rig up while editing the tests:

```sh
make -C e2e up
make -C e2e bruno   # again after each change
make -C e2e down
```

`make -C e2e` lists every target, e.g. `logs` and `ps`.

Published ports, on `127.0.0.1`: `18080` fakes, `18081` echo-mcp, `18082` echo-a2a, `18890` gw-mcp-ts,
`18891` gw-agent-ts, `18892` gw-mcp-py, `18893` gw-agent-py.

To test another version of both images for one run: `make -C e2e test IAG_VERSION=2.119.0`. This uses the tag, not
a digest.

## Layout

| Path            | What                                                                                       |
| --------------- | ------------------------------------------------------------------------------------------ |
| `compose.yaml`  | The rig. Shared services have no profile, the services of a language are in its profile.   |
| `.env`          | The IAG images, pinned by version and digest. Renovate updates them.                       |
| `config/`       | Configuration of the gateways and the token service.                                       |
| `fakes/`        | `fakes.py`: mock identity provider and platform stub (ContX IQ `whoami`, AuthZEN).         |
|                 | `echo.py`: the echo MCP server and echo A2A agent, which record the calls they receive.    |
| `bruno/`        | The Bruno collection, with one environment per language.                                   |
| `run.sh`        | Starts the rig, runs the collection, and stops the rig.                                    |
| `Makefile`      | Shortcuts for `run.sh` and the steps of the rig.                                           |

The gateways announce the extension. The samples and the echo targets announce nothing.

## Notes

- The A2A calls of the tests send `"configuration": {"returnImmediately": false}`. Without a configuration, the gateway
  asks the agent to return at once, and the reply is the submitted task.
- The token service signs with a test key in `config/token-service.yaml`. It is used nowhere else.
