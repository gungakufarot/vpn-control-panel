# Phase 5C.6 Mirrored Podkop Installer Lab Dry-Run Report

Date: 2026-07-02

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `origin/UI-control-panel-ulukman`
- Starting commit: `7a653df Add phase 5C.5.1 deploy hardening report`
- Production deploy marker: `fbeb820`

## Result

Status: BLOCKED_NO_LAB_ROUTER.

The Podkop installer was mirrored and pinned, install artifacts were regenerated with `publishable_execute=true`, and artifact validation passed. No lab-router dry-run was performed because no separate lab OpenWrt router was available or confirmed. The current production router was not used.

Phase 5D was not started.

## Production Precheck

Production precheck passed before artifact work.

Server:

- deploy marker: `fbeb820`
- backend: `running healthy`
- frontend: `running`
- postgres: `running healthy`
- redis: `running healthy`
- caddy: `running`
- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Router DB state:

- health_status: `success_verified`
- applied_config_version: `4`
- watchdog_status: `healthy`
- consecutive failures: `0`
- sing-box status: `running`
- router status: `podkop_running`
- Podkop status: `podkop_running`

Router read-only healthcheck:

- healthcheck status: `success_verified`
- backend health from router: `ok`
- listener `127.0.0.1:2080`: present
- sing-box running: yes
- vpn-agent enabled/running: yes/yes
- vpn-agent-watchdog enabled/running: yes/yes

Queue/incidents:

- queued commands: `0`
- running commands: `0`
- stale non-terminal commands: `0`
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
- active_enabled_at inactive/null: yes
- allowlist total: `0`
- active locks: `0`
- stuck locks: `0`

## Podkop Mirror And Pin

Official source:

- source URL: `https://raw.githubusercontent.com/itdoginfo/podkop/refs/heads/main/install.sh`
- upstream ref: `refs/heads/main`
- upstream commit: `a64923db5a3bd57ee3d48449ed2a9e85ccb35bc1`
- pinned URL: `https://raw.githubusercontent.com/itdoginfo/podkop/a64923db5a3bd57ee3d48449ed2a9e85ccb35bc1/install.sh`
- retrieved at: `2026-07-02T11:11:33Z`
- sha256: `292da42b060f2eea935de80e3dd9ace4bb980a9559afb1af175f4468b7c9263f`
- size: `11152` bytes
- first line: `#!/bin/sh`
- mirrored path: `install-artifacts/sources/podkop-install.sh`
- metadata path: `PODKOP_INSTALLER_PINNED.md`
- executed during phase: no

Static review summary:

- Mentions/checks `sing-box`: yes.
- It may remove old/incompatible `sing-box` package versions.
- It installs Podkop packages from the latest upstream Podkop GitHub release during execution.
- It updates package lists using `opkg` or `apk`.
- It checks OpenWrt version and overlay space.
- It requires internet access during execution.
- It references GitHub API/release/raw endpoints at runtime.
- It may download the default Podkop config from GitHub when upgrading older Podkop versions.

Important caveat:

The pinned mirror removes runtime dependence on GitHub raw for the installer script itself, but it does not fully remove GitHub/network dependencies during Podkop installation. Full production hardening still needs package/default-config mirroring, an accepted documented network requirement, or a fallback mirror strategy.

## Artifact Builder

Build command:

```bash
OUTPUT_DIR=/tmp/opencode/phase5c6-openwrt-artifacts INSTALL_BASE_URL=https://install.example-control.test CHANNEL=stable PODKOP_INSTALLER_FILE=install-artifacts/sources/podkop-install.sh scripts/build-openwrt-install-artifacts.sh
```

Build result:

- generated: yes
- output directory: `/tmp/opencode/phase5c6-openwrt-artifacts`
- artifact directory: `/tmp/opencode/phase5c6-openwrt-artifacts/openwrt/stable`
- `openwrt.sh`: generated
- manifest: `/tmp/opencode/phase5c6-openwrt-artifacts/openwrt/stable/manifest.json`
- checksums: `/tmp/opencode/phase5c6-openwrt-artifacts/checksums.stable.txt`
- agent files included: yes
- init scripts included: yes
- mirrored Podkop installer included: yes
- publishable_execute: `true`
- artifact size: `47288` bytes

Generated files:

- `checksums.stable.txt`
- `openwrt.sh`
- `openwrt/stable/manifest.json`
- `openwrt/stable/podkop-install.sh`
- `openwrt/stable/vpn-agent`
- `openwrt/stable/vpn-agent-apply`
- `openwrt/stable/vpn-agent-healthcheck`
- `openwrt/stable/vpn-agent.init`
- `openwrt/stable/vpn-agent-watchdog`
- `openwrt/stable/vpn-agent-watchdog.init`

Key artifact SHA256 values:

- `openwrt.sh`: `8f5981794c41959d9fe8b0d4ade876a377c7a44b5e8609e6ec13b74c733b5ecc`
- `manifest.json`: `643db4d639e66859ed4ed85eff9881c37c2b00f3a58c3e3a25ec0836fd95ccc7`
- `podkop-install.sh`: `292da42b060f2eea935de80e3dd9ace4bb980a9559afb1af175f4468b7c9263f`
- `checksums.stable.txt`: `b25adfe80d8b104b70987df7dd27d39ef259865fe659801019eaec23c2d38caa`

## Artifact Validation

Shell syntax:

- `openwrt.sh`: passed
- mirrored `podkop-install.sh`: passed
- `vpn-agent`: passed
- `vpn-agent-apply`: passed
- `vpn-agent-healthcheck`: passed
- `vpn-agent-watchdog`: passed
- `vpn-agent.init`: passed
- `vpn-agent-watchdog.init`: passed
- `scripts/build-openwrt-install-artifacts.sh`: passed

Checksum verification:

- every file listed in `checksums.stable.txt` exists: yes
- every listed sha256 matches: yes

Manifest validation:

- required fields present: yes
- channel: `stable`
- publishable_execute: `true`
- Podkop installer sha256 included: yes
- agent/init file sha256 values included: yes
- missing field count: `0`

Artifact secret scan:

- raw access URL hits: `0`
- provider key hits: `0`
- router token value hits: `0`
- APP_MASTER_KEY hits: `0`
- rclone/restic secret hits: `0`
- private key block hits: `0`
- long token-like value hits: `0`
- private domains/accounts hits: `0`
- production secret values: `0`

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

Changed-file/report secret scan:

- raw access URL hits: `0`
- provider key value hits: `0`
- router token value hits: `0`
- APP_MASTER_KEY value hits: `0`
- rclone/restic secret value hits: `0`
- bearer secret hits: `0`
- private key block hits: `0`
- private domain/account hits: `0`
- long token-like value hits: `0`

`git diff --check`: passed after report creation and final scan.

## Lab-Router Dry-Run

Performed: no.

Reason: no separate lab OpenWrt router is available or confirmed.

Checks performed:

- Current production router was explicitly not used.
- No `LAB_ROUTER` or separate lab OpenWrt target is configured in `.env.example` or current docs.
- Historical target `192.168.2.1` was probed read-only over SSH and was not reachable.

Result:

- status: `BLOCKED_NO_LAB_ROUTER`
- production router used: no
- dry-run command executed on router: no
- mutations performed: no
- installer executed: no
- Podkop installer executed: no
- service enable/start on lab router: no
- registration token exchange: no

## Safety

- provider refresh/PATCH: `0`
- router apply queued: `0`
- new profile/config version created: `0`
- WAN/firewall/network changed: no
- production router config changed: no
- production router installer run: no
- production install-domain publish/upload: no
- DNS changed: no
- scheduled refresh enabled: no
- mass push run: no
- active canary run: no
- simulated failure canary run: no
- incidents deleted: no
- audit logs deleted: no
- Phase 5D started: no

## Final Production Health

Final production readback remained healthy:

- deploy marker: `fbeb820`
- backend: `running healthy`
- frontend: `running`
- postgres: `running healthy`
- redis: `running healthy`
- caddy: `running`
- public `/health`: `{"status":"ok"}`
- public `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`
- router health_status: `success_verified`
- applied_config_version: `4`
- watchdog_status: `healthy`
- consecutive failures: `0`
- sing-box status: `running`
- last_seen age at check: `11` seconds
- queued/running/stale commands: `0/0/0`
- open/warning/critical incidents: `0/0/0`
- guardrails dry-run/kill-switched: yes
- allowlist total: `0`
- active/stuck locks: `0/0`

## Caveats

- The mirrored installer is third-party code and was not executed.
- The mirrored installer still downloads packages/config from GitHub runtime endpoints.
- `publishable_execute=true` means the artifact builder has all required local files and checksums; it does not mean production install is approved.
- No lab-router dry-run could be run because no separate lab router was available.
- No install-domain publishing was performed.

## Blockers

- `BLOCKED_NO_LAB_ROUTER`: a separate lab OpenWrt router is required for dry-run validation.
- Full GitHub independence is not complete until Podkop release package dependencies and default config are mirrored or the runtime GitHub dependency is explicitly accepted.
- Real installer execution remains blocked until dry-run passes on a separate lab router.

## Recommendations

- Lab-router real install execution: NO-GO.
- Install-domain publishing: NO-GO for production; local artifacts are publishable by builder gate, but not approved without lab-router dry-run and runtime dependency decision.
- Full restore drill: NO-GO until a temporary-server restore is scheduled and executed.
- Phase 5D: NO-GO.
- Next exact task: provision or identify a separate lab OpenWrt router, confirm it is not linked to the production customer/router record, then run `scripts/openwrt-install.sh --dry-run` against that lab router using placeholder/test registration data and the generated local artifacts. Do not run `--execute` until the dry-run report is reviewed.
