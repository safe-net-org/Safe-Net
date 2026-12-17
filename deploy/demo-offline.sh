#!/usr/bin/env bash
set -euo pipefail

# One-command offline defense demo launcher for Safe-Net.
# Works with zero internet access once local Docker Postgres & dependencies are installed.
#
# Usage:
#   bash deploy/demo-offline.sh             # offline rules-only demo (recommended on stage)
#   WITH_ML=1 bash deploy/demo-offline.sh   # also starts local BERT-large FastAPI service

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "=================================================================="
echo "  Safe-Net — Offline Defense Demo Launcher"
echo "=================================================================="

if ! command -v bun >/dev/null 2>&1; then
  echo "ERROR: bun is not installed." >&2
  exit 1
fi

if ! docker info >/dev/null 2>&1; then
  echo "ERROR: Docker Desktop / daemon is not running. Start Docker first." >&2
  exit 1
fi

echo "[1/3] Starting local PostgreSQL container..."
bun run db:up

echo "[2/3] Demo cheat-sheet (copy/paste into http://localhost:3000/guard):"
echo "  LMS URL:     http://localhost:3000  (demo@safe.net / password123)"
echo "  Scanner URL: http://localhost:3000/guard"
echo ""
echo "  Phishing (caught offline, rules-only):"
echo "    - https://sberbаnk.ru/login                     -> danger (IDN homograph)"
echo "    - https://paypαl.com                            -> danger (Greek homograph)"
echo "    - https://paypa1.com                            -> danger (leet-squat)"
echo "    - https://micros0ft-alerts.com                  -> danger (brand_token_leet)"
echo "    - https://sberbank.com.verify-account.info/login -> danger (subdomain brand)"
echo "    - https://gosuslugi.top                         -> suspicious (tld_swap; danger w/ BERT)"
echo ""
echo "  Hard benign (0 false positives):"
echo "    - https://mail.hse.ru                           -> safe (0)"
echo "    - https://google.co.uk                          -> safe (0)"
echo "    - https://госуслуги.рф                          -> safe (0)"
echo "    - https://орех.рф                               -> safe (0)"
echo "    - https://hse.ru/en/index.html                  -> safe (0)"
echo "    - https://mail.google.com                       -> safe (0 / <=20 w/ BERT)"
echo ""
echo "  Reference docs:"
echo "    - docs/BENCHMARK_2026.md"
echo "    - docs/presentation/JURY_QA_RU.txt"
echo "    - docs/presentation/DEFENSE_PREP_RU.md"
echo "=================================================================="

if [ "${WITH_ML:-0}" = "1" ]; then
  echo "[3/3] Starting web + API + optional local ML service..."
  exec bun run dev
else
  echo "[3/3] Starting offline web + API (rules-only, zero network needed)..."
  exec bun run dev:no-ml
fi
