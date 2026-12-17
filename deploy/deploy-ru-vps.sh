#!/usr/bin/env bash
set -euo pipefail

# Safe-Net RU VPS deployment helper (no Cloudflare, Nginx access_log off, TRUST_PROXY=1).
# Run from the repository root on your RU VPS (Ubuntu/Debian with Docker Compose v2):
#   DOMAIN=safenet.example.ru bash deploy/deploy-ru-vps.sh
# Optional BERT-large ML layer (requires >= 4 GB RAM):
#   DOMAIN=safenet.example.ru ENABLE_ML=1 bash deploy/deploy-ru-vps.sh

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

ENV_FILE="deploy/.env.prod"
COMPOSE_FILE="deploy/docker-compose.prod.yml"
DOMAIN="${DOMAIN:-localhost}"
SCHEME="${SCHEME:-http}"
ENABLE_ML="${ENABLE_ML:-0}"

if ! command -v docker >/dev/null 2>&1; then
  echo "ERROR: docker is not installed. Install Docker Engine + Compose v2 first." >&2
  exit 1
fi

if [ ! -f "$ENV_FILE" ]; then
  echo "[1/4] Generating $ENV_FILE with fresh random secrets..."
  PG_PASS="$(openssl rand -hex 24)"
  JWT_ACCESS="$(openssl rand -hex 32)"
  JWT_REFRESH="$(openssl rand -hex 32)"
  ML_PUBLIC_URL=""
  if [ "$ENABLE_ML" = "1" ]; then
    ML_PUBLIC_URL="${SCHEME}://${DOMAIN}/ml"
  fi
  cat > "$ENV_FILE" <<EOF
POSTGRES_USER=safenet
POSTGRES_PASSWORD=${PG_PASS}
POSTGRES_DB=safenet
FRONTEND_URL=${SCHEME}://${DOMAIN}
NEXT_PUBLIC_API_URL=${SCHEME}://${DOMAIN}/api
NEXT_PUBLIC_ML_URL=${ML_PUBLIC_URL}
JWT_SECRET=${JWT_ACCESS}
JWT_REFRESH_SECRET=${JWT_REFRESH}
AUTH_THROTTLE_LIMIT=10
GLOBAL_THROTTLE_LIMIT=240
HF_MODEL_REVISION=fa8fb73a007174c410ab7160d4e4c6e6b8d998d4
EOF
  chmod 600 "$ENV_FILE"
  echo "Created $ENV_FILE (mode 600). Edit SMTP_* fields if email delivery is needed."
else
  echo "[1/4] Keeping existing $ENV_FILE."
fi

PROFILE_ARGS=()
if [ "$ENABLE_ML" = "1" ]; then
  PROFILE_ARGS=(--profile ml)
fi

echo "[2/4] Building and starting containers..."
docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" "${PROFILE_ARGS[@]}" up -d --build

echo "[3/4] Waiting for API health..."
for i in $(seq 1 30); do
  if curl -fsS http://127.0.0.1/api/public/stats >/dev/null 2>&1; then
    echo "API is healthy via Nginx."
    break
  fi
  sleep 2
done

echo "[4/4] Deployment status:"
docker compose -f "$COMPOSE_FILE" --env-file "$ENV_FILE" "${PROFILE_ARGS[@]}" ps
echo ""
echo "Next step for HTTPS (direct Let's Encrypt on RU VPS, no Cloudflare):"
echo "  1. Point DNS A-record of ${DOMAIN} directly to this VPS IPv4."
echo "  2. Run Certbot webroot against deploy/certbot/www and switch FRONTEND_URL to https://${DOMAIN}."
