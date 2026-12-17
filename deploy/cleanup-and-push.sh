#!/usr/bin/env bash
set -euo pipefail

# Local workspace cleanup, full verification, commit, and push script.
# Review `git status` and `git diff` before confirming push!
#
# Usage:
#   bash deploy/cleanup-and-push.sh          # clean + verify + show status (dry-run, no push)
#   PUSH=1 bash deploy/cleanup-and-push.sh   # clean + verify + commit + push to origin/main

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "[1/4] Removing macOS/iCloud duplicate node_modules folders and stale untracked FIX.md..."
find extension server -maxdepth 1 -type d -name "node_modules *" -print -exec rm -rf {} +
if [ -f "FIX.md" ] && ! git ls-files --error-unmatch FIX.md >/dev/null 2>&1; then
  rm -v "FIX.md"
fi

echo "[2/4] Checking for unintended whitespace-only diffs in server/prisma..."
git diff --stat server/prisma || true

echo "[3/4] Running full local verification (bun run verify)..."
bun run verify

echo "[4/4] Current git status:"
git status -s

if [ "${PUSH:-0}" != "1" ]; then
  echo ""
  echo "Dry-run complete (nothing committed or pushed)."
  echo "To commit and push, inspect the diff and run:"
  echo "  PUSH=1 COMMIT_MSG='fix: harden guard-core, add ablation benchmark and RU VPS deploy kit' bash deploy/cleanup-and-push.sh"
  exit 0
fi

COMMIT_MSG="${COMMIT_MSG:-fix: harden guard-core, add ablation benchmark and RU VPS deploy kit}"
git add -A
git commit -m "$COMMIT_MSG"
git push origin HEAD

REMOTE_URL="$(git remote get-url origin | sed 's/\.git$//; s/^git@github\.com:/https:\/\/github.com\//')"
echo ""
echo "Pushed! Check hosted GitHub Actions CI here:"
echo "  ${REMOTE_URL}/actions"
