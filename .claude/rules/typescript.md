---
paths:
  - "typescript/**"
---

# TypeScript and JavaScript conventions

The package lives in `typescript/`: ES modules with type definitions, compiled with `tsc`, for Node.js 22 and later.
CI tests Node.js 22, 24 and 26. Corepack provides the pnpm version from `packageManager` in `package.json`.

## Tooling

- Run every command from `typescript/` through the scripts of `package.json`: `pnpm test`, `pnpm lint`,
  `pnpm format`, `pnpm typecheck`, `pnpm build`.
- The rules are in `tsconfig.json` (`strict`, `noUncheckedIndexedAccess`, `exactOptionalPropertyTypes`,
  `verbatimModuleSyntax`), `eslint.config.js` (`strictTypeChecked` and `stylisticTypeChecked` of typescript-eslint)
  and `.prettierrc.json` (width 120). Read them instead of guessing.
- `pnpm format` fixes formatting. Prettier owns the formatting of everything under `typescript/`, JSON and YAML
  included.
- tsc, eslint and prettier check `src/`, `test/`, `examples/` and the config files.
- After you change `package.json`, run `pnpm install` so that `pnpm-lock.yaml` follows. Install scripts of
  dependencies do not run; `allowBuilds` in `pnpm-workspace.yaml` records that decision for each package.

## No runtime dependencies

`package.json` has no `dependencies`. The SDKs that the package works with are optional `peerDependencies`, and pinned
`devDependencies` for the tests.

- `src/index.ts`, `src/context.ts`, `src/constants.ts`, `src/server/*`, `src/client/fetch.ts` and
  `src/client/discovery.ts` import no SDK at runtime. Import SDK types there with `import type`.
- Only `src/client/a2a.ts` imports an SDK (`@a2a-js/sdk`) at runtime, so only the `./a2a` entry point needs it.
- Import Node.js built-ins with the `node:` prefix. Web APIs (`fetch`, `Headers`, `URL`, `AbortSignal`) need no
  import.
- `package.json` sets `"sideEffects": false`: a module must not change global state when it is imported.
- A new entry point needs an entry in `exports` of `package.json`, an entry in `paths` of `tsconfig.json`, and a row in
  the entry point table of `README.md`.

## Code

- Relative imports in `src/` and `test/` end in `.js` (`from "../context.js"`), as `NodeNext` requires.
- Import types with `import type` or an inline `type` (`verbatimModuleSyntax`).
- Group imports, with a blank line between groups: `node:` built-ins, then packages, then local modules.
- Optional properties of option interfaces are written `name?: T | undefined; // skipcq`.
  `exactOptionalPropertyTypes` needs `| undefined` so that callers can pass `undefined`, and `skipcq` silences
  DeepSource, which reports it as redundant.
- Private class members use `#name`, not the `private` keyword.
- A function that takes a URL or headers and returns a promise is `async`, so that invalid input rejects, as `fetch`
  does, instead of throwing. Without an `await` in it, mark it with `// skipcq: JS-0116 - <reason>`.
- Debug logs use `debuglog("indykite-delegated-token")` from `node:util`, enabled by
  `NODE_DEBUG=indykite-delegated-token`. Never log the token.
- Suppress a finding only on its line and only for its rule, with a reason:
  `// eslint-disable-next-line <rule> -- <reason>`, `// skipcq: <id> - <reason>`.

## Doc comments

- Every export has a TSDoc comment. The first sentence is a summary.
- An entry point module starts with a doc comment that ends in `@packageDocumentation`.
- Code goes in backticks. A reference to another symbol is `{@link name}`.

## Tests

- Vitest has two projects (`vitest.config.ts`). `unit` runs `test/*.test.ts` (`pnpm test`). `frameworks` runs
  `test/frameworks/**/*.test.ts` (`pnpm test:frameworks`) with a 60 second timeout.
- `describe` names the unit under test. Each `it` states one behavior as a sentence:
  `it("sends the token to a target that announces, and caches the answer", ...)`. Use `it.each` for variations.
- `test/harness.ts` has the shared fake MCP targets, A2A agents and clients. `serve()` runs a real HTTP server on
  `127.0.0.1` with a free port. Prefer it to mocking `fetch`.
- The tests run against MCP SDK 1.x (`@modelcontextprotocol/sdk`) and 2.x (`@modelcontextprotocol/client`,
  `@modelcontextprotocol/server`) in one install. Test a feature that touches the MCP SDK with both versions
  (`SdkVersion` in `test/harness.ts`). `mcp-handler-v1` is `mcp-handler` 1.x under an alias.
- Give each test its own `new ExtensionRegistry()`. The default registry is shared by the whole process, so its cache
  leaks between tests.
- Coverage targets (codecov): 90% for the project, 85% for the patch.

## Examples

- `examples/sample-mcp-server` and `examples/sample-a2a-agent` are runnable, each with its own `package.json` and a
  Dockerfile built from `typescript/`. CI builds both images. `examples/snippets` has short versions for other
  frameworks.
- The images install the package from a `pnpm pack` tarball and run the examples with `node server.ts`, without a
  build. Use only TypeScript syntax that Node.js can strip: no `enum`, no `namespace`, no parameter properties.
  Relative imports in the examples end in `.ts`.
- The examples import the package by its name (`@indykiteone/delegated-token/fetch`). `paths` in `tsconfig.json` maps
  these names to `src/`, so tsc checks the examples against the source.
- The code blocks in `README.md` show the same API as the examples. Change them together.
