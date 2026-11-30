# Sample A2A agent that propagates the delegated token, see 'agent.ts'.
# Build from the 'typescript' folder, so the image installs the package from this checkout:
#   docker build -f examples/sample-a2a-agent/Dockerfile -t indykite-delegated-token-sample-agent .
FROM node:24-slim@sha256:873f586f3794f52281bd039bf02c048a0be08fde619338f9941bad1eb6b34530 AS build

WORKDIR /src
RUN corepack enable
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml .npmrc ./
RUN pnpm install --frozen-lockfile
COPY tsconfig.json tsconfig.build.json LICENSE README.md ./
COPY src ./src
RUN pnpm pack --pack-destination /out && mv /out/*.tgz /out/indykite-delegated-token.tgz

FROM node:24-slim@sha256:873f586f3794f52281bd039bf02c048a0be08fde619338f9941bad1eb6b34530

WORKDIR /app
COPY --from=build /out/indykite-delegated-token.tgz ./
COPY examples/sample-a2a-agent/package.json ./
RUN npm install --omit=dev --no-audit --no-fund && npm cache clean --force
COPY examples/sample-a2a-agent/agent.ts examples/sample-a2a-agent/main.ts ./

USER 65532:65532
ENV HOST=0.0.0.0 PORT=8000
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=3 \
    CMD ["node", "-e", "fetch('http://127.0.0.1:' + (process.env.PORT || '8000') + '/healthz').then((r) => process.exit(r.ok ? 0 : 1), () => process.exit(1))"]
CMD ["node", "main.ts"]
