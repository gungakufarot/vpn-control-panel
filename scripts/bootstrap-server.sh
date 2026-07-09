#!/usr/bin/env bash
set -euo pipefail

DEPLOY_DIR="${DEPLOY_DIR:-/opt/vpn-control-panel}"
REPO_URL="${REPO_URL:-}"
BRANCH="${BRANCH:-main}"
START_STACK="${START_STACK:-false}"
BOOTSTRAP_COMMIT=""

if [[ "${EUID}" -ne 0 ]]; then
  printf 'Run as root on the management server.\n' >&2
  exit 1
fi

export DEBIAN_FRONTEND="${DEBIAN_FRONTEND:-noninteractive}"

apt-get update
apt-get install -y \
  ca-certificates \
  curl \
  dnsutils \
  docker.io \
  docker-compose-v2 \
  git \
  jq \
  rclone \
  restic \
  rsync \
  ufw \
  wget

systemctl enable --now docker

mkdir -p -m 700 "${DEPLOY_DIR}" "${DEPLOY_DIR}/runtime" "${DEPLOY_DIR}/secrets" "${DEPLOY_DIR}/deploy-backups" /var/backups/vpn-control-panel

if [[ -n "${REPO_URL}" ]]; then
  if [[ -d "${DEPLOY_DIR}/.git" ]]; then
    git -C "${DEPLOY_DIR}" fetch --prune origin
    git -C "${DEPLOY_DIR}" checkout "${BRANCH}"
    git -C "${DEPLOY_DIR}" pull --ff-only origin "${BRANCH}"
    BOOTSTRAP_COMMIT="$(git -C "${DEPLOY_DIR}" rev-parse --short HEAD 2>/dev/null || true)"
  else
    tmp_dir="$(mktemp -d)"
    trap 'rm -rf "${tmp_dir}"' EXIT
    git clone --branch "${BRANCH}" --depth 1 "${REPO_URL}" "${tmp_dir}/repo"
    BOOTSTRAP_COMMIT="$(git -C "${tmp_dir}/repo" rev-parse --short HEAD 2>/dev/null || true)"
    rsync -a --delete \
      --exclude='.git' \
      --exclude='.env' \
      --exclude='secrets/' \
      --exclude='runtime/' \
      --exclude='deploy-backups/' \
      --exclude='apps/frontend/node_modules/' \
      --exclude='apps/frontend/dist/' \
      --exclude='**/__pycache__/' \
      --exclude='.pytest_cache/' \
      "${tmp_dir}/repo/" "${DEPLOY_DIR}/"
  fi
fi

if [[ ! -f "${DEPLOY_DIR}/.env" && -f "${DEPLOY_DIR}/.env.example" ]]; then
  cp "${DEPLOY_DIR}/.env.example" "${DEPLOY_DIR}/.env"
  chmod 600 "${DEPLOY_DIR}/.env"
  printf 'Created %s from .env.example; replace placeholders through a secure channel before starting production.\n' "${DEPLOY_DIR}/.env"
fi

if [[ -n "${BOOTSTRAP_COMMIT}" ]]; then
  printf '%s\n' "${BOOTSTRAP_COMMIT}" > "${DEPLOY_DIR}/.deploy-commit"
elif [[ -d "${DEPLOY_DIR}/.git" ]]; then
  git -C "${DEPLOY_DIR}" rev-parse --short HEAD > "${DEPLOY_DIR}/.deploy-commit" || true
fi

docker --version
docker compose version
rclone version
restic version

if [[ "${START_STACK}" == "true" ]]; then
  if [[ ! -f "${DEPLOY_DIR}/.env" ]]; then
    printf 'Cannot start stack: %s/.env is missing.\n' "${DEPLOY_DIR}" >&2
    exit 1
  fi
  if grep -Eq 'change-me|example-control\.test' "${DEPLOY_DIR}/.env"; then
    printf 'Cannot start stack: %s/.env still contains example placeholders.\n' "${DEPLOY_DIR}" >&2
    exit 1
  fi
  if [[ ! -f "${DEPLOY_DIR}/secrets/app_master_key" ]]; then
    printf 'Cannot start stack: %s/secrets/app_master_key is missing.\n' "${DEPLOY_DIR}" >&2
    exit 1
  fi
  docker compose --project-directory "${DEPLOY_DIR}" -f "${DEPLOY_DIR}/deploy/docker-compose.yml" --env-file "${DEPLOY_DIR}/.env" up -d --build
fi

printf 'bootstrap_status=ok\n'
printf 'deploy_dir=%s\n' "${DEPLOY_DIR}"
printf 'next=restore .env, secrets/app_master_key, rclone config, and RESTIC_PASSWORD privately; then run backup restore test before DNS/router migration.\n'
