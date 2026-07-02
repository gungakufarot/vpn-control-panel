# Phase 5C.6.2 Lab Router Dry-Run Link Report

Date: 2026-07-02

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `origin/UI-control-panel-ulukman`
- Artifact source commit: `312a7627d16e83ca963e287069f691a62eb8f6f5`
- Production deploy marker: `fbeb820`

## Summary

Status: PASS.

Staging OpenWrt install artifacts were generated from the current CG-NAT-safe onboarding code, published under the install-domain staging path, and validated by public URL fetch plus checksum verification. A separate lab enrollment record was created for the lab AX3000T OpenWrt 24.x router. The plaintext enrollment token is not stored in this report or git.

No installer was executed by automation. No `--execute` command was run. Production router was not used.

## Production Safety Precheck

Production marker and services before publishing:

- deploy marker: `fbeb820`
- backend: `running healthy`
- frontend: `running`
- postgres: `running healthy`
- redis: `running healthy`
- caddy: `running`
- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Production router state from backend DB, without SSHing to the production router:

- health_status: `success_verified`
- applied_config_version: `4`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- last_seen age at check: `3` seconds
- router status: `podkop_running`
- Podkop status: `podkop_running`
- latest backend-stored health result: `success_verified`

Production router direct service checks were not run because this phase explicitly forbids SSHing into or touching the production router. The safety gate used backend/server evidence only.

Queue/incidents:

- queued commands: `0`
- running commands: `0`
- stale active commands: `0`
- open incidents: `0`
- warning incidents: `0`
- critical incidents: `0`

Guardrails:

- policy count: `1`
- mode=dry_run: yes
- dry_run_only=true: yes
- kill_switch_enabled=true: yes
- global_automation_enabled=false: yes
- auto_refresh_allowed=false: yes
- auto_push_allowed=false: yes
- allowlists empty: yes
- active locks: `0`
- stuck locks: `0`
- scheduled refresh queued/running: `0`
- mass push queued/running: `0`

Post-publish public endpoint check remained healthy:

- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`
- caddy: running after recreate

## Artifact Generation

Build command context:

```text
OUTPUT_DIR=/tmp/opencode/phase5c62-openwrt-artifacts
INSTALL_BASE_URL=https://install.ulukman.top/staging
CHANNEL=stable
PODKOP_INSTALLER_FILE=install-artifacts/sources/podkop-install.sh
```

Generated artifacts:

- top-level installer: `/tmp/opencode/phase5c62-openwrt-artifacts/openwrt.sh`
- manifest: `/tmp/opencode/phase5c62-openwrt-artifacts/openwrt/stable/manifest.json`
- checksums: `/tmp/opencode/phase5c62-openwrt-artifacts/checksums.stable.txt`
- mirrored Podkop installer: included
- standalone healthcheck: included
- standalone uninstall: included
- `vpn-agent`: included
- `vpn-agent-watchdog`: included
- `vpn-agent-apply`: included
- init scripts: included

Artifact validation:

- publishable_execute: `true`
- manifest validation: passed
- missing manifest fields: `0`
- checksum validation: passed
- artifact shell syntax: passed
- artifact secret scan: passed
- artifact total size: `62757` bytes

Key SHA256 values:

- `openwrt.sh`: `9233b5b8881965659db41eedfc52c14a6513e68e46f580f44fb1e959223605e8`
- `manifest.json`: `ca7b459a6cf72e4fb5a8c81770e79a518c439265ad7dcb3963b87164999d1d1a`
- `checksums.stable.txt`: `70727bdfc2d3b7df07985dcc9a7820dd22c3cb2497bd87d49516b90b1ebc3133`
- `podkop-install.sh`: `292da42b060f2eea935de80e3dd9ace4bb980a9559afb1af175f4468b7c9263f`
- `vpn-agent`: `a19ce34b24311ae135686bd235ad9a5956deaa6a4923b7c17a93074da967d223`
- `vpn-agent-watchdog`: `46c5c2e6a92ded1a5ba3af425c1b09e6ffce7f26a519ca3a942fa2de82b9b593`
- `vpn-agent-apply`: `688cdadcb35be29748533f5bff881a723f20dd8da8a18fd78fa1a74b8b7e421a`
- `vpn-agent.init`: `4b7282f31e73f638808ba7aa68f6a6b3fa867c95b7542251fc83b32ccfc17557`
- `vpn-agent-watchdog.init`: `4ecab81c5e1d3246bf838ad45457f1908e29839388d6c3fed99c07ddf6c03f26`

## Published Staging URLs

Published under the install-domain staging path only:

- install URL: `https://install.ulukman.top/staging/openwrt.sh`
- manifest URL: `https://install.ulukman.top/staging/openwrt/stable/manifest.json`
- checksums URL: `https://install.ulukman.top/staging/checksums.stable.txt`
- staging root directory listing: not exposed; `/staging/` returns `404`

Publishing implementation:

- Added Caddy `handle_path /staging/*` file-server route for `install.ulukman.top`.
- Added read-only Caddy volume mount: `/srv/edgelink-install-staging:/srv/edgelink-install-staging:ro`.
- Copied validated artifacts to `/srv/edgelink-install-staging`.
- Recreated only the Caddy container to apply the new mount/config.
- No DNS changes were made.
- The broad root install endpoint was not used for this lab staging publish.

URL validation:

- `curl -fsSL https://install.ulukman.top/staging/openwrt.sh`: passed
- `curl -fsSL https://install.ulukman.top/staging/openwrt/stable/manifest.json`: passed
- `curl -fsSL https://install.ulukman.top/staging/checksums.stable.txt`: passed
- fetched artifact checksum verification: passed

## Lab Enrollment

Lab enrollment record:

- created: yes
- enrollment id: `e5e28ad3-5f78-4dc2-9227-acf6f6b0904f`
- client scope: `Lab / Installer Validation`
- site scope: `Lab Router Site`
- router name: `Lab AX3000T OpenWrt 24.x`
- purpose: `Phase 5C.6.2 dry-run / installer validation`
- token status: `pending`
- max_uses: `1`
- used_count: `0`
- expires_at: `2026-07-03T19:22:08.191235+00:00`
- token hash present in backend: yes
- router_id assigned: no
- router_token generated: no
- plaintext token stored in this report: no
- plaintext token committed to git: no

Token masked form for operator coordination:

- `5C62_DrYRun_***0Gj4Nd`

## Masked Dry-Run One-Liner

The committed report stores only a masked command:

```text
wget -O /tmp/edgelink-install.sh https://install.ulukman.top/staging/openwrt.sh && sh /tmp/edgelink-install.sh --panel-url https://api.ulukman.top --enrollment-token '5C62_DrYRun_***0Gj4Nd' --channel stable --dry-run
```

The unmasked one-line dry-run command is intentionally returned only in the operator-facing final response for this phase.

## Safety

- Production router used: no.
- Production router SSH: no.
- Lab router installer executed by automation: no.
- `--execute` run: no.
- Podkop installed on lab router: no.
- `sing-box` installed: no.
- `vpn-agent` enabled/started on lab router: no.
- Watchdog enabled/started on lab router: no.
- WAN/firewall/network changed: no.
- Provider refresh/PATCH: no.
- Router apply queued: no.
- Production profile/config version created: no.
- Active canary run: no.
- Simulated failure canary run: no.
- Scheduled refresh enabled: no.
- Mass push run: no.
- Broader automation started: no.
- Phase 5D started: no.

## Scans And Checks

Shell syntax:

- generated `openwrt.sh`: passed
- generated `openwrt-healthcheck.sh`: passed
- generated `openwrt-uninstall.sh`: passed
- generated mirrored `podkop-install.sh`: passed
- generated `vpn-agent`: passed
- generated `vpn-agent-watchdog`: passed
- generated `vpn-agent-apply`: passed
- local artifact builder: passed

Artifact secret scan:

- raw access URL hits: `0`
- provider key hits: `0`
- router token value hits: `0`
- APP_MASTER_KEY hits: `0`
- rclone/restic secret hits: `0`
- private key block hits: `0`
- private domain hits excluding intended install/API domains: `0`
- long token-like value hits: `0`

Public export dry-run:

- technology_terms_allowed: `true`
- secret_hits: `0`
- private_hits: `0`
- reconstruction_hits: `0`
- source_map_hits: `0`
- scan_status: `passed`
- publish_status: `not_published`

Changed-file/report secret scan:

- raw access URL hits: `0`
- provider key value hits: `0`
- router token value hits: `0`
- APP_MASTER_KEY value hits: `0`
- rclone/restic secret value hits: `0`
- bearer secret hits: `0`
- private key block hits: `0`
- private domain hits excluding intended public install/API domains: `0`
- long token-like value hits: `0`
- plaintext enrollment token hits: `0`

`git diff --check`:

- passed

## Caveats

- Production backend deploy marker remains `fbeb820`; the Phase 5C.6.1 backend code is not deployed in this phase.
- The installer command is dry-run only, so it will not exchange the enrollment token.
- Real execute mode remains unauthorized and may require deploying the Phase 5C.6.1 backend changes before use.
- The mirrored Podkop installer is pinned, but it still has runtime GitHub dependencies for Podkop release packages/default config unless those are mirrored or explicitly accepted.
- Production router direct checks were intentionally not performed because this phase forbids SSHing into or touching the production router.

## Blockers

- Real lab-router install remains blocked until the operator runs the dry-run locally and the output is reviewed.
- Phase 5D remains blocked.

## Recommendations

- Operator may run lab-router dry-run now: yes.
- Lab-router real install: NO-GO.
- Install-domain production root publish: NO-GO.
- Phase 5D: NO-GO.
- Next exact task: operator runs the one-line `--dry-run` command locally on the separate lab AX3000T router and returns the full dry-run output for review.
