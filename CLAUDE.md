# Project Guidelines

This repository holds two libraries for the delegated token propagation of the IndyKite Agent Gateway: a Python
package in `python/` and a TypeScript package in `typescript/`. They implement the same extension and must behave the
same.

Copilot reads this file and `.github/instructions/`. `.github/scripts/generate-copilot-instructions.sh` generates
`.github/instructions/` from `.claude/rules/`.


## Writing

Docs, docstrings, comments and log messages follow the style of the existing text:

- Short sentences and common words, so that a non-native reader understands them without effort. No marketing words.
- State behavior and limits as facts: "Push notifications with the delegated token are not supported."
- No emojis, conversational filler, hype, pleasantries or transitional phrasing.
- A comment says why the code does something, not what it does.
- Every source file, tests and config included, starts with the Apache-2.0 license header of its siblings, with the
  current year.

## What the packages do

The gateway sends the delegated token of a workflow in the `X-IK-Token` header. Each package does two things:

- **Server side**: read the header of the incoming request and keep the token in context-local storage while that
  request is handled (`ContextVar` in Python, `AsyncLocalStorage` in TypeScript).
- **Client side**: wrap the HTTP clients of the MCP SDKs and the A2A clients, so outbound calls carry the token, but
  only to targets that announce the extension.

The package READMEs are the specification. The section "Which targets get the token" in `python/README.md` and
`typescript/README.md` lists every rule of the client side. Read it before you change client behavior, and update it
in both READMEs when the behavior changes.

## Security rules

The packages move a credential between services. A change that weakens one of these rules is a bug, even when the
tests pass:

- The token goes only to a target that announces the extension. MCP targets announce it in their OAuth protected
  resource metadata (RFC 9728): `mcp_extensions` contains `com.indykite/delegated-token`. A2A agents announce it in
  their agent card under `capabilities.extensions`.
- The token goes only over `https`, or over `http` to a loopback host. `allow_http` / `allowHttp` is the only way
  around this.
- On a redirect, the token stays with the origin of the first request. It never goes to another origin, nor from
  `https` to `http`.
- A token the caller set in `X-IK-Token` follows the same rules. Where the token must not go, the header is removed.
- A header with several values, as several headers or one joined with commas, gives no token.
- The metadata fetch sends no credentials of the caller and has limits on size (64 KiB), encoding (no compression)
  and time.
- The token never appears in logs, traces or exception messages. Debug logs name the header, never its value.
- A token lives only for its request. Code that sets it restores the previous value on exit, also on errors.

Each rule has tests in both packages. A new rule gets tests in both.

## Both languages behave the same

- A behavior change goes into both packages in the same pull request, with tests and README changes in both. When one
  language cannot do it, for example because of an SDK, its README says so.
- Constants and defaults match: the header, the extension IDs, the 64 KiB limit, the cache (1 hour for answers,
  1 minute for errors, 1024 targets).
- Names follow the style of each language: `get_delegated_token()` / `getDelegatedToken()`, `use_token(token)` (a
  context manager) / `runWithToken(token, fn)`, `allow_http` / `allowHttp`. Durations are seconds in Python and
  milliseconds in TypeScript.
- The READMEs have the same sections in the same order. Mirror a README change in the other one.

## Commands

Run the package commands from the package folder.

| Task | Python (`python/`) | TypeScript (`typescript/`) |
| --- | --- | --- |
| Install | `uv sync` | `corepack enable && pnpm install` |
| Tests | `uv run pytest` | `pnpm test` |
| One test | `uv run pytest tests/test_context.py::test_use_token_resets` | `pnpm exec vitest run test/context.test.ts -t "restores"` |
| Framework tests | `uv run --group frameworks-mcp2 pytest tests/frameworks` | `pnpm test:frameworks` |
| Lint | `uv run ruff check && uv run ruff format --check` | `pnpm lint && pnpm format:check` |
| Types | `uv run mypy --follow-imports=silent --exclude 'server/mcp_v1\.py'` | `pnpm typecheck` |
| Build | `uv build` | `pnpm build` |

The Python commands above use the mcp 2.x environment. The commands for mcp 1.x are in `.claude/rules/python.md`.

When code is done, run `pre-commit run --all-files` from the repository root. It runs the linters of both languages
and the repository checks. Its local hooks need the tools listed in the header of `.pre-commit-config.yaml`.

CI (`.github/workflows/ci.yaml`) runs the workflow of a language only when its files changed. The filters are in
`.github/paths-filter.yaml`.

## Git and pull requests

- New task: branch `ENG-XXXX-abbreviated-task-name`. With no ticket, name the branch after the task alone (`abbreviated-task-name`) — never put a placeholder number in a branch name.
- Never commit to `master`. The `no-commit-to-branch` hook refuses it.
- Commit title: `type: short description` — lowercase conventional type, lowercase non-empty subject (not Sentence-case), max 50 chars, no trailing period, no scope; body: blank line, then `ENG-XXXX`, wrapped at 72 chars. When amending or splitting, keep the existing title.
- A prose body is optional and at most 7 lines — write one only when the title cannot carry the why. Never a walkthrough of the individual changes or trailers; that detail belongs in the PR description or Jira.
- Pull requests are rebase-merged: each commit of the branch lands on `master` as it is. release-please builds the
  version and the changelog from the commit titles, so every commit title counts. Squash fixup commits into the commit
  they fix before the merge.
- release-please gives a commit to the package whose folder it changes (`python/`, `typescript/`), so commit titles
  need no scope. A commit that changes both folders goes into both changelogs.
- The PR title uses the format of a commit title.
- `docs`, `refactor`, `test`, `build` and `ci` are hidden from the changelog (`release-please-config.json`).
- A breaking change (`feat!:` or `BREAKING CHANGE:`) bumps the minor version while a package is below 1.0
  (`bump-minor-pre-major`).
- Fill in the checklist of `.github/PULL_REQUEST_TEMPLATE.md`.

## Do not edit by hand

- `CHANGELOG.md` files, `.release-please-manifest.json` and the package versions in `python/pyproject.toml`,
  `python/indykite_delegated_token/version.py` and `typescript/package.json`: release-please owns them.
- `python/uv.lock` and `typescript/pnpm-lock.yaml`: run `uv lock` or `pnpm install` after you change dependencies.
- `.github/instructions/`: generated from `.claude/rules/`.
- Dependency versions, action pins and image digests: Renovate updates them.
