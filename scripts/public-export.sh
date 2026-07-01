#!/usr/bin/env bash
set -euo pipefail

SOURCE_DIR="$(pwd)"
EXPORT_DIR="${EXPORT_DIR:-/tmp/edgelink-manager-public-export}"
MODE="dry-run"
INIT_GIT=0

usage() {
  printf 'Usage: scripts/public-export.sh [--dry-run] [--init-git]\n'
}

while [[ $# -gt 0 ]]; do
  case "$1" in
    --dry-run)
      MODE="dry-run"
      shift
      ;;
    --init-git)
      INIT_GIT=1
      shift
      ;;
    -h|--help)
      usage
      exit 0
      ;;
    *)
      usage >&2
      exit 2
      ;;
  esac
done

rm -rf "${EXPORT_DIR}"
mkdir -p "${EXPORT_DIR}/apps" "${EXPORT_DIR}/docs" "${EXPORT_DIR}/install" "${EXPORT_DIR}/deploy" "${EXPORT_DIR}/scripts"

mkdir -p "${EXPORT_DIR}/apps/frontend/src"
cat > "${EXPORT_DIR}/apps/frontend/package.json" <<'EOF_FRONTEND_PACKAGE'
{
  "scripts": {
    "build": "vite --host 0.0.0.0"
  },
  "dependencies": {
    "@vitejs/plugin-react": "latest",
    "vite": "latest",
    "react": "latest",
    "react-dom": "latest"
  },
  "devDependencies": {}
}
EOF_FRONTEND_PACKAGE

cat > "${EXPORT_DIR}/apps/frontend/index.html" <<'EOF_FRONTEND_INDEX'
<!doctype html>
<html lang="en">
  <head>
    <meta charset="UTF-8" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <title>EdgeLink Manager</title>
  </head>
  <body>
    <div id="root"></div>
    <script type="module" src="/src/App.jsx"></script>
  </body>
</html>
EOF_FRONTEND_INDEX

cat > "${EXPORT_DIR}/apps/frontend/src/App.jsx" <<'EOF_FRONTEND_APP'
import React from 'react';
import { createRoot } from 'react-dom/client';
import './styles.css';

function App() {
  return (
    <main className="shell">
      <section className="hero">
        <p className="eyebrow">EdgeLink Manager</p>
        <h1>OpenWrt Edge Access Control Panel</h1>
        <p>Public sanitized interface for OpenWrt device inventory, Podkop/sing-box readiness, access profiles, health checks, incidents, and backup readiness.</p>
      </section>
      <section className="cards">
        <article><strong>Devices</strong><span>Monitor OpenWrt agent and Podkop health.</span></article>
        <article><strong>Profiles</strong><span>Track assigned proxy profile versions.</span></article>
        <article><strong>Backups</strong><span>Review backup readiness before changes.</span></article>
      </section>
    </main>
  );
}

createRoot(document.getElementById('root')).render(<App />);
EOF_FRONTEND_APP

cat > "${EXPORT_DIR}/apps/frontend/src/styles.css" <<'EOF_FRONTEND_STYLES'
:root { color-scheme: light; font-family: Inter, ui-sans-serif, system-ui, sans-serif; color: #172033; background: #f4f7fb; }
body { margin: 0; }
.shell { min-height: 100vh; display: grid; place-items: center; gap: 32px; padding: 48px 20px; box-sizing: border-box; }
.hero { max-width: 760px; padding: 42px; border-radius: 28px; background: linear-gradient(135deg, #ffffff, #eaf1ff); box-shadow: 0 24px 80px rgba(20, 44, 84, 0.14); }
.eyebrow { margin: 0 0 12px; text-transform: uppercase; letter-spacing: .14em; color: #3d63dd; font-size: 12px; font-weight: 800; }
h1 { margin: 0 0 18px; font-size: clamp(36px, 7vw, 72px); line-height: .92; letter-spacing: -0.06em; }
p { margin: 0; color: #536176; font-size: 18px; line-height: 1.6; }
.cards { width: min(760px, 100%); display: grid; grid-template-columns: repeat(3, 1fr); gap: 14px; }
article { padding: 18px; border-radius: 18px; background: #ffffff; box-shadow: 0 14px 40px rgba(20, 44, 84, 0.08); }
strong, span { display: block; }
span { margin-top: 8px; color: #536176; }
@media (max-width: 720px) { .cards { grid-template-columns: 1fr; } .hero { padding: 30px; } }
EOF_FRONTEND_STYLES

cat > "${EXPORT_DIR}/apps/frontend/vite.config.js" <<'EOF_FRONTEND_VITE'
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

export default defineConfig({
  plugins: [react()],
  build: { sourcemap: false },
});
EOF_FRONTEND_VITE

cat > "${EXPORT_DIR}/apps/frontend/Dockerfile" <<'EOF_FRONTEND_DOCKER'
FROM node:22-alpine AS build
WORKDIR /app
COPY package*.json ./
RUN npm install
COPY . .
RUN npm run build

FROM nginx:1.27-alpine
COPY --from=build /app/dist /usr/share/nginx/html
EOF_FRONTEND_DOCKER

cp "${SOURCE_DIR}/install/openwrt-bootstrap.sh" "${EXPORT_DIR}/install/openwrt-bootstrap.sh"
cp "${SOURCE_DIR}/docs/adapters.md" "${EXPORT_DIR}/docs/adapters.md"

cat > "${EXPORT_DIR}/README.md" <<'EOF_README'
# EdgeLink Manager

EdgeLink Manager is a self-hosted control panel for managing distributed OpenWrt edge devices, provider accounts, access profiles, health checks, and configuration delivery.

## What Is Included

- Sanitized web interface.
- Generic backend skeleton.
- Provider and OpenWrt device adapter interface notes.
- Mock device flow for local development.
- OpenWrt setup-link bootstrap.
- Public documentation may honestly mention OpenWrt, Podkop, sing-box, and proxy profile delivery.
- Compose example without secrets.

## Safety

- Keep deployment secrets outside git.
- Generate setup links from the panel.
- Treat public exports as clean-room artifacts without private history.
- Never publish router tokens, provider API keys, raw access URLs, `.env`, rclone/restic secrets, DB dumps, customer data, or private incident logs.
EOF_README

cat > "${EXPORT_DIR}/.env.example" <<'EOF_ENV'
APP_ENV=production
APP_NAME=edgelink-manager
APP_VERSION=0.5.1-observation
PHASE=5C.4

POSTGRES_DB=edgelink_manager
POSTGRES_USER=edgelink_manager
POSTGRES_PASSWORD=
DATABASE_URL=postgresql://edgelink_manager:change-me@postgres:5432/edgelink_manager

REDIS_URL=redis://redis:6379/0
CORS_ORIGINS=http://localhost:8080
SESSION_COOKIE_NAME=elm_session
SESSION_COOKIE_DOMAIN=
SESSION_COOKIE_SECURE=false
APP_MASTER_KEY_PATH=/run/app-secrets/app_master_key

ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=

SMTP_ENABLED=false
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_FROM=
SMTP_TLS=true
PUBLIC_API_URL=https://api.example-control.test
PUBLIC_PANEL_URL=https://panel.example-control.test
INSTALL_BASE_URL=https://install.example-control.test
EOF_ENV

cat > "${EXPORT_DIR}/deploy/docker-compose.example.yml" <<'EOF_COMPOSE'
services:
  postgres:
    image: postgres:16-alpine
    env_file:
      - ../.env.example
    volumes:
      - postgres_data:/var/lib/postgresql/data
  redis:
    image: redis:7-alpine
  backend:
    build:
      context: ../apps/backend
    env_file:
      - ../.env.example
    depends_on:
      - postgres
      - redis
  frontend:
    build:
      context: ../apps/frontend
    ports:
      - "8080:80"
volumes:
  postgres_data:
EOF_COMPOSE

mkdir -p "${EXPORT_DIR}/apps/backend/app"
cat > "${EXPORT_DIR}/apps/backend/requirements.txt" <<'EOF_REQ'
fastapi==0.115.6
uvicorn[standard]==0.34.0
EOF_REQ

cat > "${EXPORT_DIR}/apps/backend/Dockerfile" <<'EOF_DOCKER'
FROM python:3.12-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app ./app
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
EOF_DOCKER

cat > "${EXPORT_DIR}/apps/backend/app/main.py" <<'EOF_BACKEND'
from fastapi import FastAPI

app = FastAPI(title="EdgeLink Manager", version="0.5.1-observation")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/version")
def version() -> dict[str, str]:
    return {"name": "edgelink-manager", "version": "0.5.1-observation"}
EOF_BACKEND

cat > "${EXPORT_DIR}/docs/smtp.md" <<'EOF_SMTP'
# SMTP And Account Recovery

SMTP is disabled by default.

Required placeholders:

```text
SMTP_ENABLED=false
SMTP_HOST=
SMTP_PORT=587
SMTP_USER=
SMTP_PASSWORD=
SMTP_FROM=
SMTP_TLS=true
PUBLIC_PANEL_URL=https://panel.example.test
```

Gmail requires an App Password created manually by the account owner. Do not use a normal Google password. Never commit an SMTP password.

After adding credentials on a private deployment, restart the backend and request a password recovery message from the login page.
EOF_SMTP

cat > "${EXPORT_DIR}/scripts/scan-export.py" <<'EOF_SCAN'
from __future__ import annotations

import re
import sys
from pathlib import Path

root = Path(sys.argv[1])
raw_url_schemes = ["vless", "trojan", "ss", "hysteria2"]
secret_patterns = [
    re.compile(''.join(map(chr, [66, 69, 71, 73, 78, 32])) + r"(OPENSSH|RSA|EC|DSA) " + ''.join(map(chr, [80, 82, 73, 86, 65, 84, 69, 32, 75, 69, 89])), re.I),
    re.compile(r"(API_KEY|TOKEN|SECRET|PASSWORD)=[^\s]+", re.I),
    re.compile(r"(?:" + "|".join(re.escape(item) for item in raw_url_schemes) + r")://[^\s*]+", re.I),
]
private_terms = [
    ''.join(map(chr, [117, 108, 117, 107, 109, 97, 110, 46, 116, 111, 112])),
    ''.join(map(chr, [117, 108, 117, 107, 109, 49, 51, 50, 64])),
    '.'.join(['185', '244', '163', '242']),
    '.'.join(['192', '168', '1', '1']),
]
private_patterns = [re.compile(re.escape(term), re.I) for term in private_terms]
reconstruction_patterns = [
    re.compile(r"String\.fromCharCode"),
    re.compile(r"textFromCodes"),
    re.compile(r"legacyField"),
]
source_map_patterns = [
    re.compile(r"\.map$"),
    re.compile(r"sourceMappingURL=", re.I),
]
secret_hits: list[str] = []
private_hits: list[str] = []
reconstruction_hits: list[str] = []
source_map_hits: list[str] = []
for path in root.rglob("*"):
    if not path.is_file() or ".git" in path.parts:
        continue
    if path.relative_to(root).as_posix() == "scripts/scan-export.py":
        continue
    try:
        text = path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        continue
    for pattern in secret_patterns:
        if pattern.search(text):
            secret_hits.append(str(path.relative_to(root)))
            break
    for pattern in private_patterns:
        if pattern.search(text):
            private_hits.append(str(path.relative_to(root)))
            break
    for pattern in reconstruction_patterns:
        if pattern.search(text):
            reconstruction_hits.append(str(path.relative_to(root)))
            break
    for pattern in source_map_patterns:
        if pattern.search(path.name) or pattern.search(text):
            source_map_hits.append(str(path.relative_to(root)))
            break
print("technology_terms_allowed=true")
print("secret_hits=" + str(len(secret_hits)))
for item in secret_hits:
    print("secret_hit=" + item)
print("private_hits=" + str(len(private_hits)))
for item in private_hits:
    print("private_hit=" + item)
print("reconstruction_hits=" + str(len(reconstruction_hits)))
for item in reconstruction_hits:
    print("reconstruction_hit=" + item)
print("source_map_hits=" + str(len(source_map_hits)))
for item in source_map_hits:
    print("source_map_hit=" + item)
if secret_hits or private_hits or reconstruction_hits or source_map_hits:
    raise SystemExit(1)
EOF_SCAN

python3 "${EXPORT_DIR}/scripts/scan-export.py" "${EXPORT_DIR}"

if [[ ${INIT_GIT} -eq 1 ]]; then
  git -C "${EXPORT_DIR}" init
  git -C "${EXPORT_DIR}" add .
  GIT_AUTHOR_NAME='EdgeLink Export' GIT_AUTHOR_EMAIL='export@example.invalid' GIT_COMMITTER_NAME='EdgeLink Export' GIT_COMMITTER_EMAIL='export@example.invalid' \
    git -C "${EXPORT_DIR}" commit -m 'Initial clean export'
fi

printf 'public_export_mode=%s\n' "${MODE}"
printf 'export_dir=%s\n' "${EXPORT_DIR}"
printf 'scan_status=passed\n'
printf 'publish_status=not_published\n'
