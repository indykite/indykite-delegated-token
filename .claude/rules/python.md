---
paths:
  - "python/**"
---

# Python conventions

The package lives in `python/` and is a uv project. Python 3.11 is the oldest supported version. CI tests Python 3.11
to 3.14.

## Tooling

- Run every tool through uv from `python/`: `uv run pytest`, `uv run ruff ...`, `uv run mypy ...`. Do not use pip or
  a global Python.
- The rules of ruff (line length 120, double quotes, rule sets `E F UP B SIM I ANN`), mypy (`strict`) and bandit are
  in `pyproject.toml`. Read it instead of guessing.
- `uv run ruff format` and `uv run ruff check --fix` fix formatting and import order.
- After you change dependencies in `pyproject.toml`, run `uv lock`. Pre-commit checks the lock with `uv lock --check`.

## MCP SDK 1.x and 2.x

`mcp` 1.x and 2.x have the same import name, so they cannot be installed together. Each one has its own environment:
the dependency groups `mcp1` and `mcp2` select one, and `[tool.uv] conflicts` keeps them apart.

- The default environment (`.venv`) has mcp 2.x, FastMCP 4 and a2a-sdk. The tests for mcp 1.x are skipped there.
- Use a second environment for mcp 1.x, so that uv does not replace the packages of the default one:
  `UV_PROJECT_ENVIRONMENT=.venv-mcp1 uv run --no-group mcp2 --group mcp1 pytest`
- mypy checks `server/mcp_v1.py` only in the mcp 1.x environment, and `server/mcp_v2.py` and `server/fastmcp.py` only
  in the mcp 2.x one:
    - mcp 2.x: `uv run mypy --follow-imports=silent --exclude 'server/mcp_v1\.py'`
    - mcp 1.x: `UV_PROJECT_ENVIRONMENT=.venv-mcp1 uv run --no-group mcp2 --group mcp1 mypy --follow-imports=silent --exclude 'server/(mcp_v2|fastmcp)\.py'`
- After a change to shared code, or to code for one SDK version, run the tests and mypy in both environments.

The framework tests run in their own groups, each with the MCP SDK that its frameworks use. CrewAI does not support
Python 3.14.

```sh
uv run --group frameworks-mcp2 pytest tests/frameworks
UV_PROJECT_ENVIRONMENT=.venv-mcp1 uv run --no-group mcp2 --group mcp1 --group frameworks-mcp1 pytest tests/frameworks
UV_PROJECT_ENVIRONMENT=.venv-crewai uv run --python 3.13 --no-group mcp2 --group mcp1 --group frameworks-crewai pytest tests/frameworks/test_crewai.py
```

## No runtime dependencies

`dependencies = []` in `pyproject.toml`. Each SDK comes from an extra (`mcp`, `mcp1`, `fastmcp`, `a2a`), so importing
the package must not need any of them.

- `__init__.py`, `_constants.py`, `_context.py`, `client/_discovery.py`, `client/_transport_core.py` and
  `server/asgi.py` import only the standard library.
- An SDK is imported only in the module that adapts it: `client/httpx.py`, `client/httpx2.py`, `client/a2a.py`,
  `server/mcp_v1.py`, `server/mcp_v2.py` and `server/fastmcp.py`.
- `install()` imports the adapter inside the function, after it has detected the server type.
- Modules in `integrations/` import framework types only under `if TYPE_CHECKING:`, with
  `from __future__ import annotations`.
- A new extra goes into `[project.optional-dependencies]`. If it pulls in an MCP SDK, also add it to
  `[tool.uv] conflicts`.

## Code

- Use typing for Python 3.11: `X | None`, `collections.abc`, `typing.Self`.
- Every function has full type annotations, tests included (`-> None`). In the package, `Any` needs
  `# noqa: ANN401`. Tests may use `Any` for SDK objects that differ between major versions.
- Modules whose name starts with `_` are private. The public API is what `__all__` lists in `__init__.py`,
  `client/__init__.py` and the adapter modules.
- Logging: `logger = logging.getLogger(__name__)`, with `%s` arguments, not f-strings. Never log the token.
- Suppress a finding only on its line and only for its code: `# noqa: <code>`, `# type: ignore[<code>]`,
  `# nosec <id>`, or `# skipcq: <id>` for DeepSource. When the line does not make the reason clear, add it after the
  code: `# noqa: N818 - an answer, not an error of the client`.

## Docstrings

- Every module of the package has a module docstring, right after the license header (`check-docstring-first`).
- Public functions, classes and methods have docstrings. The first line is a summary sentence.
- Docstrings use reStructuredText: code in double backticks (` ``None`` `), references as `:func:`, `:class:` and
  `:mod:` roles with the full path.
- Test functions need no docstring.

## Tests

- pytest runs with `asyncio_mode = "auto"`: write `async def test_...` without a marker.
- Write plain test functions, not classes. The name states the behavior:
  `test_caller_header_is_removed_on_redirect_to_other_origin`. Use `pytest.mark.parametrize` for variations.
- Test files are named `test_*.py` (the `name-tests-test` hook). `tests/_harness.py` is the only exception.
- `tests/` is on `pythonpath`, so import the helpers as `from _harness import serve, sdk`.
- Skip a test module whose SDK is missing with `pytest.importorskip("a2a")` at the top. Skip a test that needs one
  major version with `@pytest.mark.skipif(MCP_MAJOR < 2, reason="needs mcp 2.x")`.
- Import SDK modules whose API differs between major versions with `_harness.sdk("module")`. It returns them untyped,
  so mypy passes in both environments.
- Client tests use the `MockTransport` of httpx or httpx2. End-to-end tests run real servers on `127.0.0.1` with
  `_harness.serve()`.
- Give each test its own `ExtensionRegistry()`. The default registry is shared by the whole process, so its cache
  leaks between tests.
- mypy checks the tests in strict mode too. Add a test module to a `[[tool.mypy.overrides]]` entry only when an SDK
  forces it.
- Coverage targets (codecov): 90% for the project, 85% for the patch.

## Examples

- `examples/sample_mcp_server` and `examples/sample_a2a_agent` are runnable, with Dockerfiles built from `python/`.
  `examples/snippets` has short versions for other SDKs.
- ruff checks the examples, without the `ANN` rules. mypy does not check them. `tests/test_sample_server.py` tests the
  sample MCP server.
- The code blocks in `README.md` show the same API as the examples. Change them together.
