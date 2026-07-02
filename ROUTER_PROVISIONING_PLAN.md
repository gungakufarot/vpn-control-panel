# OpenWrt Router Provisioning Plan

Date: 2026-07-01

## Goal

Provision a new OpenWrt router from a clean or supported base state so it can register with EdgeLink Manager, report health, receive scoped commands, and run watchdog checks safely.

## CG-NAT Runtime Model

Customer routers may be behind CG-NAT or ISP firewalls. EdgeLink Manager must not rely on inbound SSH from the backend to customer routers after installation.

The supported runtime model is:

- Initial install is performed locally on the router by a technician/customer.
- The router initiates outbound HTTPS enrollment to the backend using a one-time enrollment token.
- The router stores only its `router_id` and root-only `router_token` after enrollment.
- `vpn-agent` polls the backend for commands over outbound HTTPS.
- Router apply happens locally after `vpn-agent` picks up a queued command.
- `vpn-agent-watchdog` reports health/incidents over outbound HTTPS.
- Inbound SSH is not required after installation.

Inbound/local access is still required for initial install, factory reset recovery, broken WAN recovery, and broken DNS/opkg recovery.

## Important Podkop And sing-box Rule

Do not duplicate-install sing-box when the official Podkop installer already installs it.

The official upstream Podkop installer source is:

```sh
sh <(wget -O - https://raw.githubusercontent.com/itdoginfo/podkop/refs/heads/main/install.sh)
```

OpenWrt `ash` does not support process substitution, so installer scripts should run the same source through a compatible form such as `wget -O - URL | sh`.

For user-facing installs, do not fetch GitHub raw directly by default. Mirror or pin the reviewed Podkop installer through the install-domain artifact flow, publish its checksum, then verify it before execution.

Installer logic must be:

- Run or support the official Podkop installer.
- Verify Podkop installed.
- Verify sing-box was installed by Podkop.
- Verify Podkop and sing-box runtime.
- Verify or generate required mixed-listener diagnostics if supported.
- Do not install sing-box separately unless an explicit fallback is designed, tested, documented, and operator-approved.

## Prerequisites

- Supported OpenWrt version.
- Supported CPU architecture.
- Internet access from the router.
- Enough disk and RAM for Podkop and sing-box.
- Working `opkg`.
- Working DNS.
- Root shell access.
- EdgeLink panel/API URL.
- One-time enrollment token or enrollment token file.
- Time synchronization or acceptable TLS behavior.

## Primary Install Hosting

User-facing install scripts should be served from our own domain/server, not directly from GitHub raw.

Primary installer URL pattern:

```text
https://install.<our-domain>/openwrt.sh
```

GitHub should be used for:

- Source code.
- Documentation.
- Release history.
- Public/sanitized project review.
- Tags and changelog.
- Optional release artifact mirror.

Our own domain/server should be used for:

- Stable OpenWrt install script URL.
- Panel/API runtime.
- Router enrollment endpoint.
- Install metadata.
- Channel manifests and checksums.
- Mirrored or pinned Podkop installer artifact.
- Optional fallback/mirror logic.

Reason: GitHub raw may be blocked or unavailable from some networks.

## Installation Flow

- Fetch installer from our own install domain/server.
- Validate checksum/signature if available.
- Run dry-run first.
- Fetch channel manifest from `https://install.<our-domain>/openwrt/<stable|beta>/manifest.json`.
- Verify checksums for downloaded agent scripts and init scripts.
- Verify the mirrored/pinned Podkop installer checksum before execution.
- Install Podkop using the official installer if Podkop is not already installed.
- Verify Podkop installed.
- Verify sing-box installed by Podkop.
- Install `vpn-agent`.
- Install watchdog script/service or scheduled watchdog hook.
- Configure panel URL.
- Configure enrollment token without printing it.
- Register/enroll router over outbound HTTPS.
- Exchange the one-time enrollment token for a router token through `/api/router/enroll`.
- Store only the router ID and router token in `/etc/vpn-agent/config` with mode `0600`.
- Enable required services.
- Start required services.
- Run healthcheck.
- Report install result to `/api/router/install-result` over outbound HTTPS.
- Verify reboot persistence.

## Runtime Checks

- Podkop status.
- sing-box status.
- Listener `127.0.0.1:2080` if diagnostics require it.
- Backend reachable.
- vpn-agent heartbeat.
- Watchdog heartbeat.
- Command polling last-seen state when available.
- Command queue clean from backend perspective.
- Health status is success when a profile is assigned and applied.
- No unexpected queued/running commands after provisioning.

## Installer Design

The installer should support:

- `--dry-run`, default mode.
- `--execute`, required before mutation.
- `--panel-url`.
- `--enrollment-token` or `--enrollment-token-file`.
- Backward-compatible `--registration-token` aliases while older docs/scripts are retired.
- `--channel stable|beta`.
- `--force` only for reinstall.
- Safe verbose output without secrets.
- Idempotent behavior.
- No Podkop reinstall if Podkop is already installed unless `--force` is used.
- No separate sing-box install by default.
- Backup existing vpn-agent/watchdog configs before changing them.
- Token-in-header agent communication; router tokens must not be sent in result/incident POST bodies.
- Root-only local backups and raw URL cleanup policy.
- Preserve network, firewall, WAN, and PPPoE by default.
- Outbound-only command polling for CG-NAT support.
- Fail safely with a clear final status.

## Backend Enrollment Model

Admin-created enrollment records should include:

- client and site scope
- router display name
- optional channel/profile assignment
- one-time high-entropy enrollment token
- token hash only in the database
- expiration time
- `max_uses=1`
- `status=pending`

The router enrollment endpoint accepts the one-time token, verifies the hash, rejects expired/used tokens, creates or activates the router record, stores only a hash of the router token, returns `router_id` and `router_token` once, and marks the enrollment as used.

The returned runtime metadata includes backend paths, polling interval, and feature flags stating that outbound command polling is enabled and inbound SSH is not required.

## Install Artifact Manifest

The current lab-ready manifest is flat JSON so OpenWrt `ash` can parse it without `jq`:

```json
{
  "name": "edgelink-openwrt-installer",
  "version": "0.5.1-observation",
  "channel": "stable",
  "publishable_execute": "true",
  "podkop_install_url": "https://install.example-control.test/openwrt/stable/podkop-install.sh",
  "podkop_install_sha256": "...",
  "vpn_agent_url": "https://install.example-control.test/openwrt/stable/vpn-agent",
  "vpn_agent_sha256": "..."
}
```

The full generated manifest also includes `vpn-agent-apply`, `vpn-agent-healthcheck`, `vpn-agent-watchdog`, and init-script URLs/checksums.

The Phase 5C.6.1 artifact manifest also includes standalone `openwrt-healthcheck.sh` and `openwrt-uninstall.sh` URLs/checksums plus a channel checksum file URL.

Build command:

```bash
INSTALL_BASE_URL=https://install.example-control.test CHANNEL=stable PODKOP_INSTALLER_FILE=/secure/input/podkop-install.sh scripts/build-openwrt-install-artifacts.sh
```

If `PODKOP_INSTALLER_FILE` is omitted, the generated manifest is dry-run only and execute mode must remain blocked by the missing Podkop checksum.

## Raw URL Backup Policy

- `/etc/vpn-agent/backups` and per-apply backup directories are root-only.
- Raw URL helper files are never printed and never uploaded to the backend.
- Masked diagnostics are retained for troubleshooting.
- `old-url.raw` and raw diagnostic files are deleted after a successful apply plus health observation.
- Stale raw helper files are also removed after `RAW_URL_RETENTION_DAYS`, default `7`.

## Registration

Registration should:

- Use HTTPS.
- Avoid printing the token.
- Store only the router agent token/config needed for runtime.
- Confirm router identity and assigned scope from the panel.
- Report sanitized installer metadata.

## Uninstall/Reinstall

Default uninstall should:

- Stop and disable vpn-agent/watchdog.
- Backup existing vpn-agent/watchdog config.
- Remove vpn-agent/watchdog scripts.
- Leave Podkop intact.
- Leave sing-box intact.
- Never reset WAN/firewall/network by default.

Optional destructive cleanup must require explicit flags and separate documentation.

## Production Rollout

- Test router in lab.
- Reboot test.
- One real client.
- Observation window.
- Small batch rollout.
- Broader rollout only after separate approval.

## Current Readiness

Router installer production readiness: NO-GO.

Reason:

- Lab-ready installer and artifact builder exist, but hosted install-domain publishing, Podkop mirror/pin validation, signature policy, registration endpoint lab run, reboot persistence, and clean-router test matrix still need dedicated validation.
- CG-NAT-safe outbound enrollment and command polling are implemented in the scripts/API model, but no separate lab OpenWrt router has been approved for dry-run or execute validation.
- The pinned Podkop installer still downloads Podkop release packages/default config from GitHub runtime endpoints unless those dependencies are mirrored or explicitly accepted.

Recommended next installer task:

- Provision or identify a separate lab OpenWrt router that is not the production router, generate local artifacts, and run installer dry-run only. Do not publish production install-domain artifacts or run execute mode until the dry-run report and Podkop runtime dependency decision are reviewed.
