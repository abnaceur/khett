FROM node:24.16.0-bookworm-slim AS builder
RUN apt-get update && apt-get install -y --no-install-recommends python3 && rm -rf /var/lib/apt/lists/*
WORKDIR /deps
COPY upstream/frontend/package.json upstream/frontend/pnpm-lock.yaml upstream/frontend/pnpm-workspace.yaml ./
COPY upstream/frontend/plugins plugins
ENV NODE_OPTIONS="--max-old-space-size=10240 --dns-result-order=ipv4first"
RUN --mount=type=cache,target=/root/.local/share/pnpm/store npm install -g pnpm@11.24.0 && pnpm install --frozen-lockfile --ignore-scripts
WORKDIR /src
COPY upstream/frontend upstream/frontend
COPY frontend/overlay frontend/overlay
COPY branding branding
COPY scripts/prepare-frontend.py scripts/prepare-frontend.py
RUN python3 scripts/prepare-frontend.py /app
WORKDIR /app
ENV PUBLIC_BACKEND_API_URL=http://backend:8000/api NODE_OPTIONS=--max-old-space-size=10240
RUN mv /deps/node_modules /app/node_modules && pnpm rebuild
RUN pnpm build
FROM node:24.16.0-bookworm-slim
WORKDIR /app
COPY --from=builder --chown=node:node /app/build build/
COPY --from=builder --chown=node:node /app/server server/
COPY --from=builder --chown=node:node /app/node_modules node_modules/
COPY --from=builder --chown=node:node /app/package.json .
ENV NODE_ENV=production BODY_SIZE_LIMIT=25000000
USER node
CMD ["node","server"]
