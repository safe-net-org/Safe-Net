# Build from repository root:
#   docker build -f client/Dockerfile \
#     --build-arg NEXT_PUBLIC_API_URL=https://your-domain.ru/api \
#     --build-arg NEXT_PUBLIC_ML_URL=https://your-domain.ru/ml \
#     -t safe-net-client .

FROM oven/bun:1.4.2-debian AS builder
WORKDIR /app

COPY package.json bun.lock ./
COPY client/package.json ./client/
COPY server/package.json ./server/
COPY extension/package.json ./extension/
COPY packages/guard-core/package.json ./packages/guard-core/

RUN bun install --frozen-lockfile

COPY client ./client
COPY packages/guard-core ./packages/guard-core

ARG NEXT_PUBLIC_API_URL=/api
ARG NEXT_PUBLIC_ML_URL=
ENV NEXT_PUBLIC_API_URL=${NEXT_PUBLIC_API_URL}
ENV NEXT_PUBLIC_ML_URL=${NEXT_PUBLIC_ML_URL}
ENV NEXT_TELEMETRY_DISABLED=1

WORKDIR /app/client
RUN bun run build

FROM node:22-bookworm-slim AS runner
WORKDIR /app/client
ENV NODE_ENV=production
ENV PORT=3000
ENV HOSTNAME=0.0.0.0
ENV NEXT_TELEMETRY_DISABLED=1

COPY --from=builder /app/node_modules /app/node_modules
COPY --from=builder /app/client/package.json ./package.json
COPY --from=builder /app/client/next.config.ts ./next.config.ts
COPY --from=builder /app/client/public ./public
COPY --from=builder /app/client/.next ./.next

EXPOSE 3000

CMD ["npx", "next", "start", "-H", "0.0.0.0", "-p", "3000"]
