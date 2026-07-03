# Phase 5C.6.4 Lab Router Install Result Audit Report

Date: 2026-07-03

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `origin/UI-control-panel-ulukman`
- Starting commit: `4fd2b0624d75db7481d2629413aa077ccb288149`
- Production deploy marker during audit: `fbeb820`
- Production backend version during audit: `0.5.1-observation`

## Summary

Status: PASS_WITH_CAVEATS.

The separate lab Xiaomi AX3000T real install proved the CG-NAT-safe onboarding path:

- local operator-run install only
- outbound HTTPS enrollment
- outbound command polling
- root-only router token storage
- `vpn-agent` service running
- watchdog service running
- no inbound SSH requirement after install
- no WAN/firewall/network changes reported

The install is not yet a final profile-path success. The lab router has no assigned/applied profile in this phase, so the original healthcheck reported `profile_path_failed`. Phase 5C.6.4 hardened the installer to report this condition as `profile_pending` when `--profile-assigned no` is in effect.

Phase 5D remains NO-GO.

## Operator-Run Lab Cleanup Result

The operator ran cleanup on the separate lab AX3000T only.

- result: PASS
- backup directory: `/root/edgelink-lab-preinstall-backup-20260703-144446`
- old `/etc/vpn-agent` moved: yes
- old `/usr/bin/vpn-agent` moved: yes
- old `/usr/bin/vpn-agent-apply` moved: yes
- old `/etc/init.d/vpn-agent` moved: yes
- stale `/etc/config/podkop` moved: yes
- network/firewall/WAN changes: no
- cleanup status: complete

No production router was used or contacted.

## Operator-Run Lab Install Result

The operator ran the staging installer on the separate lab AX3000T only.

- installer URL: `https://install.ulukman.top/staging/openwrt.sh`
- channel: `stable`
- execute mode: yes
- install base URL: `https://install.ulukman.top/staging`
- OpenWrt release: `24.10.7`
- target/model: Xiaomi AX3000T lab router
- package manager: `opkg`
- DNS check: ok
- backend reachability check: ok
- manifest fetch: ok
- manifest publishable execute: `true`
- pre-install Podkop package/init/config/running detection: no
- Podkop installed by mirrored/pinned installer: yes
- installed Podkop version observed by operator: `v0.7.20-r1`
- `sing-box` installed by Podkop: yes
- installed `sing-box` version observed by operator: `1.12.22-r1`
- router registered: yes
- router token stored root-only: yes
- `vpn-agent` installed: yes
- watchdog installed: yes
- agent services enabled: yes
- install final status: `installed_cgnat_safe`
- network/firewall/WAN changes: no
- inbound SSH required after install: no

Operator-observed caveats:

- Podkop installer prompted for Russian LuCI language package selection.
- `opkg` reported conffile conflicts for stale `sing-box` config paths and wrote `-opkg` files.
- `podkop_status=not_running` after install.
- healthcheck reported `profile_path_failed`.

## Operator Post-Install Verification

Read-only operator output showed:

- network/firewall/WAN changes: no
- OpenWrt version: `24.10.7`
- model: `Xiaomi Mi Router AX3000T`
- board: `xiaomi,mi-router-ax3000t`
- kernel: `6.6.141`
- architecture: `aarch64`
- Podkop package installed: yes
- Podkop init present: yes
- Podkop service status: not running
- `sing-box` package installed: yes
- `sing-box` process: running
- `127.0.0.1:2080` listener: present
- `vpn-agent` script/init: present
- `vpn-agent` service: running
- watchdog script/init: present
- watchdog service: running
- `/etc/vpn-agent/config`: present, contents not printed
- backend reachable: yes
- last command poll status: `ok_no_command`
- secrets printed: no

Interpretation:

- The substrate install succeeded: Podkop package/init exists, `sing-box` runs, listener exists, agent and watchdog are active.
- `profile_path_failed` is expected until a lab-only profile is assigned and applied, because the healthcheck validates that the proxy path changes egress IP.
- `podkop_status=not_running` still requires follow-up before any production-like go-live decision. With no profile applied, this is a caveat, not a Phase 5D approval blocker to bypass.

## Backend Lab State Readback

Readback was performed from the production backend database only. No production router SSH was used.

Enrollment `00a15468-524e-4980-a725-54661d690560`:

- status: `used`
- used_at: `2026-07-03 14:48:07.082067+00:00`
- router_id: `6ae7ac37-3547-4d3f-89f4-1e6c4777d3f5`
- token hash present: yes
- max_uses: `1`
- used_count: `0`
- expires_at: `2026-07-04 01:29:10.218426+00:00`
- client: `Lab / Installer Validation`
- site: `Lab Router Site`
- router name from enrollment: `Lab AX3000T OpenWrt 24.10.7`
- plaintext enrollment token printed or committed: no

Lab router DB row:

- router_id: `6ae7ac37-3547-4d3f-89f4-1e6c4777d3f5`
- name: `OpenWrt`
- status: `waiting_config`
- podkop_status: `podkop_stopped`
- sing_box_status: unset in deployed backend row
- last_healthcheck_status: unset in deployed backend row
- last_seen_at: `2026-07-03 15:24:22.525193+00:00`
- agent token hash present: yes
- applied_config_version: unset

Lab queues/incidents/audit:

- queued commands: `0`
- running commands: `0`
- stale queued/running commands: `0`
- open incidents: `0`
- warning incidents: `0`
- critical incidents: `0`
- lab audit actions: `router_enrolled:1`
- `router_install_result` audits since lab install: `0`
- audit token-like hits since lab install: `0`
- audit raw access URL hits since lab install: `0`

Caveat:

- The deployed backend is still `fbeb820`, not the Phase 5C.6.1 backend. Its enrollment path used legacy compatibility, so `status=used` was set but `used_count` remained `0`.
- The operator-run installer logged `install_result_reported=yes`, but backend audit readback showed no `router_install_result` audit. Phase 5C.6.4 fixed future installer output so it reports the actual POST result instead of always logging success.

## Production Safety Readback

Production server state:

- deploy marker: `fbeb820`
- backend container: up and healthy
- frontend container: up
- postgres container: up and healthy
- redis container: up and healthy
- caddy container: up
- backend `/health`: `{"status":"ok"}`
- backend `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Production router DB readback:

- last_healthcheck_status: `success_verified`
- applied_config_version: `4`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- router status: `podkop_running`
- podkop_status: `podkop_running`
- last_seen_at: `2026-07-03 15:24:29.815337+00:00`

Production safety counters since lab install start:

- production queued commands: `0`
- production running commands: `0`
- production stale queued/running commands: `0`
- production open incidents: `0`
- provider refresh/PATCH audit count: `0`
- production router apply count: `0`
- new profile/config versions greater than `4`: `0`

Automation guardrails:

- policy count: `1`
- all policies dry-run: true
- all policies dry-run-only: true
- kill switch enabled: true
- global automation enabled: false
- auto refresh allowed: false
- auto push allowed: false
- scope allowlist rows: `0`
- active automation locks: `0`
- stuck automation locks: `0`

## Diagnosis

`profile_path_failed`:

- The healthcheck validates a full profile path through `127.0.0.1:2080` and compares proxy/direct egress.
- No lab profile assignment/apply was performed in this phase.
- Therefore `profile_path_failed` is not evidence that CG-NAT onboarding failed.
- Future installs now report `profile_pending` when no profile is assigned.
- If `--profile-assigned yes` is used later, `profile_path_failed` remains a real failure.

`podkop_status=not_running`:

- Podkop package/init exists, but the service did not report running.
- `sing-box` runs and the mixed listener is present.
- This needs lab-only follow-up before any go-live decision: inspect Podkop service status/logs and then assign/apply a lab-only profile if explicitly approved.
- No production profile/apply/provider action was performed for this diagnosis.

Install-result reporting:

- The old staging installer ignored POST failures to `/api/router/install-result` and always logged `install_result_reported=yes`.
- Backend audit readback contradicted that log.
- The installer now records `install_result_reported=yes` only when the POST returns success; otherwise it logs `install_result_reported=no` while leaving the local install intact.

## Installer Hardening

Updated `scripts/openwrt-install.sh`:

- Added `--podkop-luci-ru yes|no`, default `no`, to answer the Podkop Russian LuCI prompt non-interactively.
- Added `--podkop-remove-https-dns-proxy yes|no`, default `no`, to fail closed instead of hanging if Podkop prompts about conflicting `https-dns-proxy`.
- Added stale `sing-box` config detection before Podkop install.
- Backs up `/etc/config/sing-box` and `/etc/sing-box/config.json` only when config exists and `sing-box` package/process are absent.
- Added dry-run/install fields: `sing_box_config_present`, `sing_box_package_installed`, `sing_box_running`, `stale_sing_box_config_present`, `stale_sing_box_config_without_package`, `stale_sing_box_config_backup_planned`.
- Added `--profile-assigned yes|no`, default `no`.
- Added install-stage semantics: `profile_pending` is reported when raw health is `profile_path_failed` and no profile is assigned.
- Preserves raw health as `raw_health_status` / `profile_path_status` in the install-result payload.
- Reports Podkop backend status as `podkop_running`, `podkop_stopped`, or `podkop_missing`, not a vague `podkop_installed` string.
- Tracks actual install-result POST success in `install_result_reported`.

## Staging Artifact Status

Artifacts were rebuilt and republished to the existing staging install path only.

- install URL: `https://install.ulukman.top/staging/openwrt.sh`
- manifest URL: `https://install.ulukman.top/staging/openwrt/stable/manifest.json`
- checksums URL: `https://install.ulukman.top/staging/checksums.stable.txt`
- staging root `/staging/`: HTTP `404`, no directory listing

Build context:

```text
OUTPUT_DIR=/tmp/opencode/phase5c64-openwrt-artifacts
INSTALL_BASE_URL=https://install.ulukman.top/staging
CHANNEL=stable
PODKOP_INSTALLER_FILE=install-artifacts/sources/podkop-install.sh
```

Validation:

- publishable_execute: `true`
- checksum validation: passed
- public URL fetch and local artifact comparison: passed
- artifact shell syntax: passed
- artifact total size: `70148` bytes

Key SHA256 values:

- `openwrt.sh`: `6a2b0d4987ff6c85917edda315b13ebf2802831062ca9c8319a348f6356cc571`
- `manifest.json`: `3bfda0127255fb219017fe2f3102cb5528693b49dfc1ce9fa7ad614e59530ffb`
- `checksums.stable.txt`: `8c1dae869371a0515178807e431cdf0ee3adc8ab1e0959bc5b42e1121140f4eb`
- `podkop-install.sh`: `292da42b060f2eea935de80e3dd9ace4bb980a9559afb1af175f4468b7c9263f`

## Validation

Completed before final commit:

- `sh -n scripts/openwrt-install.sh`: passed
- `sh -n scripts/openwrt-healthcheck.sh`: passed
- `bash -n scripts/build-openwrt-install-artifacts.sh`: passed
- artifact builder: passed
- generated `openwrt.sh` syntax: passed
- generated artifact checksum validation: passed
- staging publish: passed
- public staging URL validation: passed
- staging root no-directory-listing check: passed
- artifact secret scan: passed
- changed-file secret scan: passed
- public export dry-run: passed with `secret_hits=0`, `private_hits=0`, `reconstruction_hits=0`, `source_map_hits=0`
- `git diff --check`: passed

Backend tests were not run because no backend code was changed in Phase 5C.6.4.

## Safety

- Production router used: no.
- Production router SSH: no.
- Lab router install executed by automation: no.
- Additional lab install executed by automation in Phase 5C.6.4: no.
- Provider refresh/PATCH: no.
- Production router apply queued: no.
- Production profile/config version created: no.
- Scheduled refresh enabled: no.
- Mass push run: no.
- Broad automation started: no.
- WAN/firewall/network changed by this phase: no.
- Production install-domain root publish: no.
- Phase 5D started: no.

## Recommendations

- Keep Phase 5D as NO-GO.
- Do not use the production router for remaining lab verification.
- Deploy the Phase 5C.6.1 backend before expecting production-like `pending` enrollment semantics and persisted install-result audits.
- For final lab success, perform a separately approved lab-only profile assignment/apply, then require `success_verified` on the lab router.
- Before any production one-line install approval, run one more lab dry-run/execute with the hardened installer to verify non-interactive Podkop prompt handling and stale `sing-box` config backup behavior.
- Full GitHub independence remains incomplete until Podkop runtime package/default-config dependencies are mirrored or explicitly accepted.
