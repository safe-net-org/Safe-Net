# Build from repository root:
#   docker build -f server/Dockerfile -t safe-net-server .

FROM oven/bun:1.4.2-debian AS builder
WORKDIR /app

# Copy workspace manifests and lockfile first for layer caching.
COPY package.json bun.lock ./
COPY server/package.json ./server/
COPY client/package.json ./client/
COPY extension/package.json ./extension/
COPY packages/guard-core/package.json ./packages/guard-core/

RUN bun install --frozen-lockfile

COPY server ./server
COPY packages/guard-core ./packages/guard-core

WORKDIR /app/server
# Dummy DATABASE_URL is only needed so Prisma generates the client without a live DB.
ENV DATABASE_URL="postgresql://postgres:postgres@localhost:5432/safenet?schema=public"
RUN bunx prisma generate && bun run build

FROM node:22-bookworm-slim AS runner
WORKDIR /app/server
ENV NODE_ENV=production
ENV PORT=4200

RUN apt-get update && apt-get install -y --no-install-recommends openssl ca-certificates \
  && rm -rf /var/lib/apt/lists/*

COPY --from=builder /app/node_modules /app/node_modules
COPY --from=builder /app/server/package.json ./package.json
COPY --from=builder /app/server/prisma ./prisma
COPY --from=builder /app/server/prisma.config.ts ./prisma.config.ts
COPY --from=builder /app/server/content ./content
COPY --from=builder /app/server/content-ru ./content-ru
COPY --from=builder /app/server/dist ./dist

EXPOSE 4200

# Apply pending migrations on startup and launch the compiled NestJS API.
CMD ["sh", "-c", "npx prisma migrate deploy && node dist/src/main"]
