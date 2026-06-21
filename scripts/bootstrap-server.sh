#!/usr/bin/env bash
set -euo pipefail

if [[ "${EUID}" -ne 0 ]]; then
  printf 'Run as root on the management server.\n' >&2
  exit 1
fi

apt-get update
apt-get install -y \
  ca-certificates \
  curl \
  dnsutils \
  docker-compose-v2 \
  docker.io \
  git \
  jq \
  rclone \
  ufw \
  wget

systemctl enable --now docker

docker --version
docker compose version
rclone version
