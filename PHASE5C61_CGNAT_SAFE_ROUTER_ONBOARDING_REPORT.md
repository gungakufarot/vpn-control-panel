# Phase 5C.6.1 CG-NAT Safe Router Onboarding Report

Date: 2026-07-02

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `origin/UI-control-panel-ulukman`
- Starting commit: `432d5c71cb6d43c7063e11bcc77a0d7dcee68843`
- Current production deploy marker: `fbeb820`

## Summary

Status: PASS for local implementation and validation.

Phase 5C.6.1 implements the CG-NAT-safe OpenWrt onboarding model: initial install is run locally on the router, enrollment uses a one-time token over outbound HTTPS, and runtime operation uses outbound `vpn-agent` command polling plus outbound watchdog/install-result reports. No inbound SSH is required after installation.

No production router install, production router apply, provider refresh, production install-domain publish, or Phase 5D work was performed.

## CG-NAT Model

- Inbound SSH after install: not required.
- Initial install: local on the OpenWrt router by technician/customer.
- Enrollment: outbound HTTPS to `/api/router/enroll` with a one-time enrollment token.
- Runtime command delivery: backend queues commands; `vpn-agent` polls outbound via `/api/router/next-command`.
- Router apply: performed locally by `vpn-agent` after polling a queued command.
- Watchdog: `vpn-agent-watchdog` fetches policy and reports incidents outbound.
- Install result: installer posts sanitized result outbound to `/api/router/install-result`.
- Router tokens: stored locally in `/etc/vpn-agent/config` with root-only permissions and sent by installed scripts in the `Authorization` header.

## Backend Enrollment

Implemented/hardened:

- Admin token creation now generates a high-entropy one-time enrollment token.
- Enrollment token is stored hashed, not plaintext.
- Plaintext enrollment token is returned only in the create response.
- New enrollment records use `status=pending`, `max_uses=1`, and `used_count=0`.
- Existing `active` tokens remain accepted during migration compatibility.
- Router-side enrollment accepts `enrollment_token` and rejects expired/used/revoked tokens.
- Router-side enrollment creates the router record with no inbound SSH/management field dependency.
- Router token is generated once, stored only as `agent_token_hash`, and returned to the router as `router_token`.
- Response includes backend endpoint paths, polling interval, and feature flags showing outbound polling and no inbound SSH requirement.
- Failed enrollment attempts are best-effort rate-limited through Redis using a hash-derived key only.
- Enrollment audit logs do not include enrollment tokens or router tokens.
- Added `/api/router/install-result` for sanitized outbound installer result reporting.

Migration added:

- `apps/backend/migrations/013_phase5c61_cgnat_enrollment.sql`
- Adds `router_name`, `max_uses`, and `used_count` to `enrollment_tokens`.

Backend tests added/updated:

- enrollment token created and stored hashed
- plaintext token shown only in create response, not list response
- invalid/expired/used token path rejected without token logging
- rate-limit key uses token hash material, not plaintext token
- router enrollment returns `router_token`, polling metadata, and no `agent_token` response field
- router enrollment path has no inbound SSH fields
- install-result accepts Authorization-header router auth and strips body token fields

## Installer

Updated `scripts/openwrt-install.sh`:

- POSIX `sh` compatible.
- Default mode is `--dry-run`.
- Real mutation requires explicit `--execute`.
- Supports `--panel-url`.
- Supports `--enrollment-token` and `--enrollment-token-file`.
- Keeps `--registration-token` aliases while older docs/scripts are retired.
- Supports `--channel stable|beta`.
- Supports `--manifest-url` and install-domain default manifest resolution.
- Verifies manifest required fields.
- Verifies downloaded artifact sha256 values from the manifest.
- Uses mirrored/pinned Podkop installer artifact.
- Does not install `sing-box` separately.
- Verifies `sing-box` after Podkop installation.
- Checks OpenWrt, architecture, package manager, disk, RAM, DNS, and backend reachability.
- Installs `vpn-agent`, `vpn-agent-apply`, `vpn-agent-healthcheck`, `vpn-agent-watchdog`, and init scripts.
- Writes `/etc/vpn-agent/config` with mode `0600`.
- Enables/restarts `vpn-agent` and `vpn-agent-watchdog` in execute mode.
- Reports install result to backend over outbound HTTPS.
- Does not modify WAN/firewall/network.
- Does not print enrollment tokens, router tokens, provider credentials, or raw access values.
- Idempotent behavior blocks reinstall unless `--force` is provided.

Dry-run behavior:

- No Podkop installer execution.
- No service enable/start.
- No router token exchange.
- No WAN/firewall/network mutation.
- Prints planned actions and final dry-run summary.

## Healthcheck And Uninstall

Updated `scripts/openwrt-healthcheck.sh`:

- Checks OpenWrt presence/version.
- Checks Podkop presence/status.
- Checks `sing-box` status.
- Checks listener `127.0.0.1:2080` when configured.
- Checks backend reachability.
- Checks `vpn-agent` and watchdog service status.
- Checks local install-state and command polling state when available.
- Prints no secrets.

Updated `scripts/openwrt-uninstall.sh`:

- Dry-run default.
- Execute mode requires confirmation or `--yes`.
- Backs up EdgeLink config/scripts before removal.
- Removes `vpn-agent` and watchdog scripts/services.
- Leaves Podkop intact by default.
- Requires `--remove-podkop` for Podkop removal.
- Does not reset WAN/firewall/network by default.
- Prints no secrets.

Updated `scripts/openwrt/vpn-agent`:

- Writes local non-secret command polling state to `/tmp/vpn-agent.state`.
- Continues to use outbound HTTPS polling and Authorization-header router auth.

## Artifact Builder

Updated `scripts/build-openwrt-install-artifacts.sh`:

- Includes `openwrt-install.sh` as top-level `openwrt.sh`.
- Includes standalone `openwrt-healthcheck.sh`.
- Includes standalone `openwrt-uninstall.sh`.
- Includes `vpn-agent`, `vpn-agent-apply`, `vpn-agent-healthcheck`, `vpn-agent-watchdog`, and init scripts.
- Includes mirrored Podkop installer.
- Generates flat `manifest.json` for OpenWrt parsing.
- Generates `checksums.stable.txt`.
- Includes version/channel.
- Includes pinned Podkop sha256.
- Includes agent, healthcheck, uninstall, and init script sha256 values.
- Keeps `publishable_execute=true` gated on the mirrored Podkop installer artifact being present.

Local artifact build:

```text
OUTPUT_DIR=/tmp/opencode/phase5c61-openwrt-artifacts
INSTALL_BASE_URL=https://install.example-control.test
CHANNEL=stable
PODKOP_INSTALLER_FILE=install-artifacts/sources/podkop-install.sh
publishable_execute=true
```

Key artifact SHA256 values:

- `openwrt.sh`: `9233b5b8881965659db41eedfc52c14a6513e68e46f580f44fb1e959223605e8`
- `manifest.json`: `c6c97bbeeeab552553244a6daa7dbd47cab1ed83869ed93d161622211260e469`
- `checksums.stable.txt`: `f19be894e7386ed851716217218b82429be9085c08058776aafbec20a5b986ad`
- `openwrt-healthcheck.sh`: `f17ef75b0435419476f5a2feaee5780461b2c518152b6aaef2be2b09f0743a74`
- `openwrt-uninstall.sh`: `051a496cfe8cfde8bf0a51ea961862a3a1491cf58466269e3fdd3d68f170f359`
- `podkop-install.sh`: `292da42b060f2eea935de80e3dd9ace4bb980a9559afb1af175f4468b7c9263f`

Manifest validation:

- channel: `stable`
- publishable_execute: `true`
- required missing fields: `0`
- missing artifact files: `0`
- pinned Podkop sha256 present: yes

Checksum validation:

- `sha256sum -c checksums.stable.txt`: passed

## Docs

Created:

- `ROUTER_CGNAT_ONBOARDING.md`

Updated:

- `ROUTER_PROVISIONING_PLAN.md`

Documentation now states that customer routers may be behind CG-NAT and that runtime operation must use outbound HTTPS polling/reporting rather than backend-initiated inbound SSH.

## Tests And Scans

Shell syntax:

- `sh -n scripts/openwrt-install.sh`: passed
- `sh -n scripts/openwrt-healthcheck.sh`: passed
- `sh -n scripts/openwrt-uninstall.sh`: passed
- `sh -n scripts/openwrt/vpn-agent`: passed
- `sh -n scripts/openwrt/vpn-agent-watchdog`: passed
- `sh -n scripts/openwrt/vpn-agent-apply`: passed
- `bash -n scripts/build-openwrt-install-artifacts.sh`: passed

Backend tests:

- Command: `PYTHONPATH=apps/backend DATABASE_URL='postgresql://test:test@localhost/test' REDIS_URL='redis://localhost:6379/0' /tmp/opencode/phase3f-venv/bin/python -m pytest apps/backend/tests -q`
- Result: `77 passed, 4 skipped`
- Warnings: 5 expected `httpx` raw-content deprecation warnings in text-body API tests

Artifact validation:

- artifact build: passed
- artifact shell syntax: passed
- manifest validation: passed
- checksums: passed
- artifact secret scan: passed

Public export dry-run:

```text
technology_terms_allowed=true
secret_hits=0
private_hits=0
reconstruction_hits=0
source_map_hits=0
scan_status=passed
publish_status=not_published
```

Changed-file secret scan:

- raw access URL hits: `0`
- provider key value hits: `0`
- router token value hits: `0`
- APP_MASTER_KEY value hits: `0`
- rclone/restic secret value hits: `0`
- bearer secret hits: `0`
- private key block hits: `0`
- private domain/account hits: `0`
- long token-like value hits: `0`

`git diff --check`: passed.

## Safety

- Production router changed: no.
- Production router installer executed: no.
- Production WAN/firewall/network changed: no.
- Provider refresh/PATCH: no.
- Router apply queued: no.
- New production profile/config version created: no.
- Scheduled refresh enabled: no.
- Mass push run: no.
- Production install-domain artifacts published: no.
- Production server changed: no.
- Production deploy marker remains: `fbeb820`.
- Phase 5D started: no.

## Caveats

- No separate lab OpenWrt router was available or approved, so no router dry-run was executed.
- The mirrored Podkop installer itself is pinned, but the Podkop installer still downloads Podkop release packages/default config from GitHub runtime endpoints unless those dependencies are mirrored or explicitly accepted.
- Redis-backed enrollment attempt rate limiting is best-effort and fails open if Redis is unavailable.
- The legacy `/i/{token}` helper still exists as a compatibility/dry-run enrollment helper; the primary documented install path is install-domain `openwrt.sh` with `--enrollment-token`.

## Blockers

- `BLOCKED_NO_LAB_ROUTER`: no separate lab OpenWrt router is available for dry-run validation.
- Real installer execution remains blocked until a separate lab-router dry-run passes.
- Production install-domain publishing remains blocked until lab validation and Podkop runtime dependency decision are reviewed.

## Recommendations

- Lab-router dry-run: GO only after a separate lab OpenWrt router is identified and explicitly approved.
- Lab-router real install: NO-GO.
- Install-domain production publish: NO-GO.
- Phase 5D: NO-GO.
- Next exact task: provision or identify a separate lab OpenWrt router, confirm it is not production-linked, generate local artifacts, and run `scripts/openwrt-install.sh --dry-run` locally on that lab router using a test enrollment token. Do not run `--execute` until the dry-run report is reviewed.
