# Phase 0 Report - Infrastructure & Access Audit

Date: 2026-06-21

Workspace: `/home/musaev/UI-control-panel`

Branch: `UI-control-panel-ulukman`

## Safety Notes

- No secrets were committed or written into this report.
- No DNS records were changed.
- No StealthSurf PATCH requests were made.
- No Podkop installation was attempted.
- No OpenWrt network or firewall settings were changed.
- No production backup pipeline was configured.

## Executive Summary

- Management server SSH access works.
- DNS routing for `auto.ulukman.top` and service subdomains is correct.
- Timeweb API read-only access works for the domain resources needed to inspect A/CNAME records.
- StealthSurf API read-only access works with `Authorization: Bearer` against `https://api.stealthsurf.net`.
- OpenWrt router SSH access works; Podkop is correctly detected as absent.
- Main blockers: GitHub CLI is not authenticated locally, GitHub/GitLab SSH keys are rejected, Docker is not installed on the server, rclone is not installed, and no HTTP/HTTPS service is listening yet on `health.ulukman.top`.

## Workspace & Git

- Created workspace directory: `/home/musaev/UI-control-panel`.
- Initialized local git repository.
- Current local branch: `UI-control-panel-ulukman`.
- Added `.gitignore` to exclude `.env`, keys, `rclone.conf`, logs and backups.

Git tooling:

- `git version 2.43.0` is installed locally.
- `gh version 2.45.0` is installed locally.
- `gh auth status`: not logged in.
- `ssh -T git@github.com`: permission denied by public key.
- `glab`: not installed locally.
- `ssh -T git@gitlab.com`: permission denied by public key.

Result:

- Remote GitHub repository was not created because local GitHub auth is missing.
- GitLab is not needed for MVP unless you decide to mirror the repository there.

Manual action required:

- Run `gh auth login` or provide a working GitHub SSH key/token, then create/push the repository.

## Management Server Audit

SSH target: `root@185.244.163.242:22`

OS and identity:

- Hostname: `entirely.mature.emu`
- OS: Ubuntu 24.04.4 LTS (Noble Numbat)
- Kernel: `6.8.0-101-generic`
- Timezone: `Etc/UTC`
- NTP: active, synchronized
- Public IPv4: `185.244.163.242`

Resources:

- CPU: 4 vCPU
- RAM: 3.8 GiB total, about 3.4 GiB available during audit
- Swap: none
- Disk `/`: 38G total, 36G available, 5% used

Installed diagnostic tools:

- Present: `curl`, `wget`, `git`, `dig`, `jq`, `ss`, `ufw`, `nft`, `iptables`
- Missing: `docker`, Docker Compose, `rclone`

Docker feasibility:

- `docker.io` available from Ubuntu repositories, candidate `29.1.3-0ubuntu3~24.04.2`.
- `docker-compose-v2` available from Ubuntu repositories, candidate `2.40.3+ds1-0ubuntu1~24.04.1`.

rclone feasibility:

- `rclone` available from Ubuntu repositories, candidate `1.60.1+dfsg-3ubuntu0.24.04.5`.

Ports and firewall:

- Public listeners: SSH on `0.0.0.0:22` and `[::]:22`.
- Local listeners: systemd-resolved on `127.0.0.53/54:53`.
- `ufw` status: inactive.
- iptables default policies: ACCEPT.

Outbound connectivity from server:

- `https://github.com`: HTTP 200
- `https://gitlab.com`: HTTP 200
- `https://www.googleapis.com`: HTTP 404, but HTTPS reachability works
- GitHub HTTPS git access: OK
- GitLab HTTPS git access: OK
- `https://api.stealthsurf.net`: reachable; unauthenticated HTTP 401 expected
- Authenticated StealthSurf GET `/locations` from server: HTTP 200, 29 locations

Health host status:

- `health.ulukman.top` resolves correctly but no HTTP/HTTPS listener is running yet on the server.
- Local/server checks to `https://health.ulukman.top` fail with connection refused until Phase 1 bootstrap starts Caddy/backend.

## DNS Audit

Checked domains:

- `auto.ulukman.top`
- `panel.ulukman.top`
- `api.ulukman.top`
- `install.ulukman.top`
- `update.ulukman.top`
- `health.ulukman.top`

Current public DNS result:

| Host | Type | Target | TTL |
| --- | --- | --- | --- |
| `auto.ulukman.top` | A | `185.244.163.242` | 600 |
| `panel.ulukman.top` | CNAME | `auto.ulukman.top` | 600 |
| `api.ulukman.top` | CNAME | `auto.ulukman.top` | 600 |
| `install.ulukman.top` | CNAME | `auto.ulukman.top` | 600 |
| `update.ulukman.top` | CNAME | `auto.ulukman.top` | 599-600 |
| `health.ulukman.top` | CNAME | `auto.ulukman.top` | 600 |

Root domain notes:

- `ulukman.top` NS records point to Timeweb nameservers.
- `ulukman.top` root A currently points to `72.56.6.33`; this is separate from the control host and is not required for the Phase 0 control panel flow.

DNS conclusion:

- Current service-domain scheme is correct.
- The CNAME pattern is good for future disaster recovery: update only `auto.ulukman.top` A record to move all service hosts.
- TTL 600 seconds is reasonable. For planned migrations, temporarily lowering TTL before cutover would reduce propagation delay.
- No additional A/CNAME records are required for the MVP.
- Add TXT records only if needed later for ACME DNS-01, email, or ownership verification.

## Timeweb API Audit

API base used: `https://api.timeweb.cloud`

Authentication: Bearer token, not stored in project files.

Read-only endpoints tested:

- `GET /api/v1/domains` -> HTTP 200
- `GET /api/v1/domains/ulukman.top` -> HTTP 200
- `GET /api/v1/domains/ulukman.top/dns-records` -> HTTP 200
- `GET /api/v1/domains/auto.ulukman.top/dns-records` -> HTTP 200
- `GET /api/v1/domains/panel.ulukman.top/dns-records` -> HTTP 200
- `GET /api/v1/domains/api.ulukman.top/dns-records` -> HTTP 200
- `GET /api/v1/domains/install.ulukman.top/dns-records` -> HTTP 200
- `GET /api/v1/domains/update.ulukman.top/dns-records` -> HTTP 200
- `GET /api/v1/domains/health.ulukman.top/dns-records` -> HTTP 200

Timeweb record view:

| API resource | Type | Name | Value | TTL |
| --- | --- | --- | --- | --- |
| `auto.ulukman.top` | A | `@` | `185.244.163.242` | 600 |
| `panel.ulukman.top` | CNAME | `@` | `auto.ulukman.top` | 600 |
| `api.ulukman.top` | CNAME | `@` | `auto.ulukman.top` | 600 |
| `install.ulukman.top` | CNAME | `@` | `auto.ulukman.top` | 600 |
| `update.ulukman.top` | CNAME | `@` | `auto.ulukman.top` | 600 |
| `health.ulukman.top` | CNAME | `@` | `auto.ulukman.top` | 600 |

Important API nuance:

- The root `ulukman.top` DNS endpoint returns root/mail/TXT records and does not include the service host A/CNAME records.
- The service host records are readable by querying each FQDN as its own `domain` resource, e.g. `/api/v1/domains/auto.ulukman.top/dns-records`.

Permissions conclusion:

- Token has sufficient read permissions for the required DNS records.
- Write capability was not tested because DNS changes are forbidden in Phase 0.
- For disaster recovery automation, Phase 1+ needs a read-before-write flow that finds the `auto.ulukman.top` A record ID, compares the current IP, and only then performs an explicit update after confirmation or policy approval.

## Google Drive Backup Feasibility

Current state:

- `rclone` is not installed locally.
- `rclone` is not installed on the management server.
- Server has outbound access to Google APIs.
- Ubuntu repository contains `rclone` package.

Recommended installation on server, after confirmation:

```bash
apt-get update
apt-get install -y rclone
```

Recommended rclone config path:

- Root-based service: `/root/.config/rclone/rclone.conf`
- Dedicated service user: `/var/lib/control-panel/.config/rclone/rclone.conf`
- File permissions should be `600`.
- Never commit `rclone.conf`.

Headless Google Drive authorization flow:

1. Install `rclone` on the server.
2. Run `rclone config` on the server.
3. Create new remote named `gdrive`.
4. Select storage type `drive`.
5. Use default client ID/secret for initial MVP, or create a dedicated Google OAuth app later.
6. Choose Drive scope appropriate for backups, usually full Drive or app-folder scope depending on retention policy.
7. When asked for auto config, choose `n` because the server is headless.
8. rclone prints an authorization URL.
9. Open that URL in your browser, sign into the 5 TB Google account, approve access, and paste the returned code/token into the server prompt.
10. Verify with `rclone lsd gdrive:` or `rclone ls gdrive:`.

Alternative OAuth flow if local rclone is installed:

```bash
rclone authorize "drive"
```

Then paste the returned token JSON into the server-side `rclone config` prompt. Do not send or commit the whole config unless explicitly needed through a secure channel.

Daily backup approach for Phase 1+:

- Create a local backup archive under `/var/backups/control-panel/`.
- Include PostgreSQL dump, application config excluding secrets, and selected persistent volumes.
- Upload with `rclone copy` or `rclone sync` to `gdrive:control-panel-backups/<server-hostname>/`.
- Use a systemd timer for daily execution.
- Keep local retention short, e.g. 3-7 days, and remote retention policy explicit.
- Log without secrets.
- Add restore drills: download latest archive, verify checksum, restore into a clean staging directory/container.

After first OAuth authorization, daily backup does not depend on your laptop because the refresh token is stored in server-side `rclone.conf`.

## StealthSurf API Audit

Base endpoint selected: `https://api.stealthsurf.net`

Authentication:

- `Authorization: Bearer <masked>` works.
- `X-API-Key` does not work; returns HTTP 401.

Safe GET endpoints:

- `GET /locations` -> HTTP 200
- `GET /configs` -> HTTP 200

Additional host note:

- `https://api.stealthsurf.app` also responds locally with the same GET behavior, but from the server `api.stealthsurf.net` is the confirmed working API host.

Locations summary:

- Total locations: 29
- Active locations: 22
- Location fields observed: `id`, `code`, `title`, `caption`, `description`, `tags`, `ping_ip`, `is_active`

Configs summary:

- Total configs: 11
- Config fields observed: `id`, `location_id`, `server_id`, `protocol`, `expires_at`, `connection_url`, `title`, `created_at`, `auto_renewal`, `auto_renewal_days`, `ipv6`, `is_online`, `is_extended_settings_enabled`

Configs observed, with masked connection URLs:

| Config ID | Location ID | Server ID | Protocol | Expires At | Connection URL |
| --- | --- | --- | --- | --- | --- |
| `221961` | `1` | `1893` | `vless-2410` | `1788200228` | `vless://*** len=271` |
| `221702` | `4` | `1546` | `vless-2410` | `1788189218` | `vless://*** len=266` |
| `220139` | `18` | `1337` | `vless-2410` | `1788076548` | `vless://*** len=281` |
| `213196` | `18` | `1586` | `vless-2410` | `1787511550` | `vless://*** len=280` |
| `212185` | `18` | `1431` | `vless-2410` | `1787429219` | `vless://*** len=283` |
| `209101` | `18` | `1622` | `vless-2410` | `1787148549` | `vless://*** len=281` |
| `208312` | `1` | `1903` | `vless-2410` | `1787066239` | `vless://*** len=272` |
| `208282` | `4` | `1546` | `vless-2410` | `1787064379` | `vless://*** len=266` |
| `207562` | `4` | `1156` | `vless-2410` | `1786988589` | `vless://*** len=265` |
| `204291` | `1` | `1828` | `vless-2410` | `1786692797` | `vless://*** len=272` |
| `190032` | `2` | `1882` | `vless-2410` | `1787817733` | `vless://*** len=279` |

Rotation feasibility:

- API exposes enough data for a future rotation flow: configs have stable IDs, `location_id`, `server_id`, `protocol`, `expires_at`, and `connection_url`.
- Phase 1 should remain manual: select a config, preview masked URL metadata, apply to one router, verify WAN, then rollback if needed.
- Auto-rotation should wait until router enrollment, audit logging, health checks, and rollback are implemented.

## OpenWrt Router Audit

SSH target: `root@192.168.1.1:22`

System:

- OpenWrt version: `24.10.4`
- Revision: `r28959-29397011cc`
- Target: `mediatek/filogic`
- Architecture: `aarch64_cortex-a53`
- Kernel: `6.6.110`
- Model: Xiaomi Mi Router AX3000T
- Board: `xiaomi,mi-router-ax3000t`
- Rootfs: squashfs

Storage:

- `/rom`: 4.8M, 100% used, normal for squashfs
- `/overlay`: 60.9M total, 54.4M available, 6% used
- `/tmp`: 117.1M total, 115.6M available

Memory:

- RAM total: 239720 KiB
- RAM available during audit: 118408 KiB
- Swap: none

Podkop status:

- `uci show podkop`: `uci: Entry not found`
- `service podkop status`: `Service "podkop" not found`
- Conclusion: Podkop is absent, as expected for Phase 0.

Tools on router:

- Present: `wget`, `uci`, `nslookup`, `ping`, `ip`
- Missing: `curl`, `jq`

WAN/network observations:

- Default route: via `pppoe-wan`
- WAN interface has private/CGNAT-side address: `10.110.45.70`
- Public external IP from `https://api.ipify.org`: `193.34.225.104`
- Ping to `77.88.8.8`: OK, 0% packet loss, about 63 ms

Project domain reachability from router:

- `api.ulukman.top` resolves to CNAME `auto.ulukman.top` and A `185.244.163.242`.
- `health.ulukman.top` DNS resolves, but HTTP/HTTPS checks fail because the server is not yet serving ports 80/443.

OpenWrt conclusion:

- Router is suitable for Phase 1 enrollment testing.
- Agent/installer must not require `curl` or `jq` by default; use BusyBox-compatible shell and `wget`, or install dependencies only after explicit approval.
- Podkop absence detection works and should be a first-class state in the backend.

## Checked Access List

- Local workspace creation: OK
- Local git: OK
- Local GitHub CLI installed: OK
- Local GitHub CLI auth: blocked, not logged in
- Local GitHub SSH auth: blocked, key rejected
- Local GitLab SSH auth: blocked, key rejected
- Management server SSH: OK
- Management server outbound HTTPS: OK
- Management server GitHub HTTPS git: OK
- Management server GitLab HTTPS git: OK
- DNS public resolution: OK
- Timeweb API read-only DNS: OK
- StealthSurf API read-only GET: OK
- OpenWrt router SSH: OK
- OpenWrt WAN connectivity: OK
- Google APIs reachability from server: OK
- rclone installed: blocked, not installed
- Docker installed: blocked, not installed

## Problems & Blockers

- GitHub remote repository cannot be created from this machine until `gh` auth or GitHub SSH auth is fixed.
- GitLab CLI is not installed and SSH auth is rejected; GitLab is not required unless you choose to use it.
- Docker and Docker Compose are not installed on the management server.
- rclone is not installed on the management server.
- `health.ulukman.top` has correct DNS but no service is listening on 80/443 yet.
- OpenWrt router lacks `curl` and `jq`; scripts must account for this.
- Server firewall is inactive; before exposing panel/API, define explicit firewall policy.
- Server has no swap; acceptable for small MVP, but PostgreSQL/Docker workloads may benefit from a small swap file depending on memory pressure.

## Manual Actions Required From You

1. Authorize GitHub CLI with `gh auth login`, or provide a working SSH key/token, so the remote repository can be created and pushed.
2. Confirm whether to install Docker/Docker Compose on the server in Phase 1.
3. Confirm whether to install rclone on the server.
4. Complete Google OAuth authorization for rclone when requested.
5. Confirm whether Phase 1 should use only `api.stealthsurf.net` as the StealthSurf API base URL.
6. Confirm any firewall policy before opening ports 80/443 publicly.

## DNS Recommendations

- Keep the current CNAME fan-out: `panel`, `api`, `install`, `update`, `health` -> `auto`.
- Use `auto.ulukman.top` A record as the single disaster recovery switch.
- Keep TTL 600 for normal operation.
- Before planned migrations, lower TTL temporarily if Timeweb allows it.
- Do not point the root `ulukman.top` to the control panel unless there is a product requirement.
- In automation, query Timeweb records by each FQDN resource, not only root `ulukman.top`.

## Google Drive Backup Recommendations

- Use `rclone` on the server, not on a laptop.
- Store config outside the repository with `600` permissions.
- Use a dedicated Google Drive folder like `control-panel-backups/`.
- Use daily systemd timer instead of cron if the stack is systemd-managed.
- Include PostgreSQL dump and Docker volume archives.
- Exclude `.env`, raw private keys, and short-lived runtime files unless encrypted.
- Consider encrypting backup archives before upload, or use `rclone crypt` remote layered over `gdrive:`.
- Add restore tests as part of Phase 1/2, not after production incidents.

## OpenWrt / Podkop Installer Behavior Recommendations

- First action should be audit-only: detect OpenWrt version, model, available space, `uci`, `wget`, `curl`, `jq`, Podkop status.
- Treat missing Podkop as `podkop_missing`, not as an error requiring immediate installation.
- Do not mutate `/etc/config/network`, firewall, or Podkop config without an explicit apply step.
- Do not assume `jq` exists on routers.
- Prefer BusyBox-compatible shell and `wget` for the enrollment script.
- Before installing anything, check overlay free space and opkg availability.
- For future apply flow, always save previous Podkop config and provide rollback.
- Router agent should report current external IP and backend domain reachability before accepting VPN config changes.

## Recommended MVP Path

1. Server bootstrap + Docker Compose + Caddy + PostgreSQL + Redis.
2. Minimal backend health endpoint.
3. Minimal frontend login/dashboard.
4. Data model: clients, sites, internet_channels, routers, stealthsurf_accounts, vpn_configs.
5. One-line router enrollment endpoint.
6. Router agent MVP that checks Podkop and registers the router.
7. Manual `apply_connection_url` with rollback.
8. Manual StealthSurf rotate button.
9. Auto-rotation later.
10. Backup/restore via rclone Google Drive.

## Phase 1 Plan

1. Fix GitHub auth and push the local repository/branch.
2. Install Docker and Docker Compose on the management server after confirmation.
3. Configure firewall policy for SSH, HTTP, and HTTPS.
4. Bootstrap Docker Compose with Caddy, backend, PostgreSQL, Redis, and a placeholder frontend.
5. Serve `GET /health` through `health.ulukman.top`.
6. Add minimal backend config loading with `.env` excluded from git.
7. Add initial database schema for clients, sites, internet channels, routers, StealthSurf accounts, and VPN configs.
8. Add read-only router enrollment/audit endpoint.
9. Add OpenWrt enrollment script that uses `wget` and does not require `jq`.
10. Add backup preparation with rclone installation and manual OAuth authorization.

Do not proceed to Phase 1 without explicit confirmation.
