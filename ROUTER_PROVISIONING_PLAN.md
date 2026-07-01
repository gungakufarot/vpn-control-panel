# OpenWrt Router Provisioning Plan

Date: 2026-07-01

## Goal

Provision a new OpenWrt router from a clean or supported base state so it can register with EdgeLink Manager, report health, receive scoped commands, and run watchdog checks safely.

## Important Podkop And sing-box Rule

Do not duplicate-install sing-box when the official Podkop installer already installs it.

The official Podkop installer command is:

```sh
sh <(wget -O - https://raw.githubusercontent.com/itdoginfo/podkop/refs/heads/main/install.sh)
```

OpenWrt `ash` does not support process substitution, so installer scripts should run the same source through a compatible form such as `wget -O - URL | sh`.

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
- Registration token or registration token file.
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
- Router registration endpoint.
- Install metadata.
- Optional fallback/mirror logic.

Reason: GitHub raw may be blocked or unavailable from some networks.

## Installation Flow

- Fetch installer from our own install domain/server.
- Validate checksum/signature if available.
- Run dry-run first.
- Install Podkop using the official installer if Podkop is not already installed.
- Verify Podkop installed.
- Verify sing-box installed by Podkop.
- Install `vpn-agent`.
- Install watchdog script/service or scheduled watchdog hook.
- Configure panel URL.
- Configure registration token without printing it.
- Register router.
- Enable required services.
- Start required services.
- Run healthcheck.
- Verify reboot persistence.

## Runtime Checks

- Podkop status.
- sing-box status.
- Listener `127.0.0.1:2080` if diagnostics require it.
- Backend reachable.
- vpn-agent heartbeat.
- Watchdog heartbeat.
- Command queue clean.
- Health status is success when a profile is assigned and applied.
- No unexpected queued/running commands after provisioning.

## Installer Design

The installer should support:

- `--dry-run`, default mode.
- `--execute`, required before mutation.
- `--panel-url`.
- `--registration-token` or `--registration-token-file`.
- `--channel stable|beta`.
- `--force` only for reinstall.
- Safe verbose output without secrets.
- Idempotent behavior.
- No Podkop reinstall if Podkop is already installed unless `--force` is used.
- No separate sing-box install by default.
- Backup existing vpn-agent/watchdog configs before changing them.
- Preserve network, firewall, WAN, and PPPoE by default.
- Fail safely with a clear final status.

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

- Initial skeleton scripts exist, but the full hosted installer, signed checksums, install metadata endpoint, registration endpoint contract, and clean-router test matrix still need dedicated validation.

Recommended next installer task:

- Build a hosted installer artifact pipeline on `https://install.<our-domain>/openwrt.sh` with checksums and a lab-router test run.
