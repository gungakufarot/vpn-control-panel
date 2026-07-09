#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEPLOY_HOST="${DEPLOY_HOST:-}"
DEPLOY_DIR="${DEPLOY_DIR:-/opt/vpn-control-panel}"
DEPLOY_SERVICES="${DEPLOY_SERVICES:-backend frontend}"
API_HEALTH_URL="${API_HEALTH_URL:-}"
PANEL_URL="${PANEL_URL:-}"
ALLOW_DIRTY="${ALLOW_DIRTY:-false}"

if [[ -z "${DEPLOY_HOST}" ]]; then
  printf 'DEPLOY_HOST is required, for example: DEPLOY_HOST=root@example.com scripts/deploy-production.sh\n' >&2
  exit 2
fi

if [[ "${ALLOW_DIRTY}" != "true" && -n "$(git -C "${ROOT_DIR}" status --porcelain --untracked-files=no)" ]]; then
  printf 'Tracked working tree changes are present. Commit them first or set ALLOW_DIRTY=true.\n' >&2
  exit 2
fi

commit="$(git -C "${ROOT_DIR}" rev-parse --short HEAD 2>/dev/null || printf 'unknown')"
stamp="$(date -u +%Y%m%dT%H%M%SZ)"
snapshot="${DEPLOY_DIR}/deploy-backups/predeploy-${commit}-${stamp}.tar.gz"
tmp_dir="$(mktemp -d)"
trap 'rm -rf "${tmp_dir}"' EXIT

git -C "${ROOT_DIR}" archive --format=tar HEAD | tar -C "${tmp_dir}" -xf -

ssh "${DEPLOY_HOST}" "ls \"${DEPLOY_DIR}\" >/dev/null && ls \"${DEPLOY_DIR}/deploy-backups\" >/dev/null"

ssh "${DEPLOY_HOST}" "tar -C \"${DEPLOY_DIR}\" --exclude=\".git\" --exclude=\".env\" --exclude=\"secrets\" --exclude=\"runtime\" --exclude=\"deploy-backups\" --exclude=\"apps/frontend/node_modules\" --exclude=\"apps/frontend/dist\" --exclude=\"**/__pycache__\" --exclude=\".pytest_cache\" --exclude=\"ТЗ.txt\" --exclude=\"plan.txt\" --exclude=\".plan.txt.swp\" -czf \"${snapshot}\" ."

rsync -az \
  --exclude='.git' \
  --exclude='.env' \
  --exclude='secrets/' \
  --exclude='runtime/' \
  --exclude='deploy-backups/' \
  --exclude='apps/frontend/node_modules/' \
  --exclude='apps/frontend/dist/' \
  --exclude='**/__pycache__/' \
  --exclude='.pytest_cache/' \
  --exclude='ТЗ.txt' \
  --exclude='plan.txt' \
  --exclude='.plan.txt.swp' \
  "${tmp_dir}/" "${DEPLOY_HOST}:${DEPLOY_DIR}/"

ssh "${DEPLOY_HOST}" "docker compose --project-directory \"${DEPLOY_DIR}\" -f \"${DEPLOY_DIR}/deploy/docker-compose.yml\" --env-file \"${DEPLOY_DIR}/.env\" up -d --build --no-deps ${DEPLOY_SERVICES}"
ssh "${DEPLOY_HOST}" "printf '${commit}\n' > \"${DEPLOY_DIR}/.deploy-commit\""

if [[ -n "${API_HEALTH_URL}" ]]; then
  curl -fsS -o /dev/null -w 'api_health=%{http_code} %{content_type}\n' "${API_HEALTH_URL}"
fi

if [[ -n "${PANEL_URL}" ]]; then
  curl -fsS -o /dev/null -w 'panel=%{http_code} %{content_type}\n' "${PANEL_URL}"
fi

printf 'deploy_status=ok\n'
printf 'commit=%s\n' "${commit}"
printf 'snapshot=%s\n' "${snapshot}"
