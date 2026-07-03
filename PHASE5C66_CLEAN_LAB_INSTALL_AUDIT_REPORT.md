# Phase 5C.6.6 Clean Lab Install Audit Report

Date: 2026-07-04

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `origin/UI-control-panel-ulukman`
- Starting commit: `190f606 Fix noninteractive Podkop install handling`
- Production deploy marker during audit: `fbeb820`
- Production backend version during audit: `0.5.1-observation`

## Summary

Status: PASS_WITH_CAVEATS.

The clean reset lab AX3000T install proved the CG-NAT-safe clean-install path from the staging one-line installer:

- clean OpenWrt dry-run passed
- noninteractive Podkop install completed without prompt loop
- router enrolled through outbound HTTPS
- router token stored root-only on the lab router, contents not printed
- `vpn-agent` installed and running
- watchdog init service installed and running
- backend reachable
- command polling works with `ok_no_command`
- no inbound SSH required after install
- no WAN/firewall/network changes reported
- no secrets printed

Caveats:

- No profile is assigned yet, so Podkop has no outbound/profile and is not running.
- `sing-box` package is installed but no process/listener is running because no profile is assigned.
- Raw health reported `mixed_listener_missing`; Phase 5C.6.6 refined installer semantics so future no-profile installs report `install_stage_status=profile_pending` while preserving the raw health.
- `install_result_reported=no` because deployed backend `fbeb820` returns `404` for `/api/router/install-result`.
- Watchdog service is running, but watchdog logic is disabled because the lab router has no active primary channel/profile binding.

Phase 5D remains NO-GO.

## Clean Dry-Run Result

Operator-reported dry-run result: PASS.

Highlights:

- `install_base_url=https://install.ulukman.top/staging`
- `manifest_fetch=ok`
- `manifest_publishable_execute=true`
- `podkop_luci_ru=no`
- `podkop_remove_https_dns_proxy=no`
- `podkop_install_timeout_seconds=900`
- `profile_assigned=no`
- `openwrt_detected=yes`
- `openwrt_version=24.10.7`
- `architecture=aarch64`
- `package_manager=opkg`
- `dns_ok=1`
- `backend_reachable=1`
- `sing_box_config_present=no`
- `sing_box_package_installed=no`
- `podkop_config_present=no`
- `podkop_package_installed=no`
- `podkop_init_present=no`
- `vpn_agent_installed_current=no`
- `watchdog_installed_current=no`
- `router_registered=no`
- `registration=would_exchange_one_time_enrollment_token_for_router_token`
- `network_firewall_wan_changes=no`
- `final_status=dry_run_complete`

## Clean Execute Result

Operator-reported execute result: PASS_WITH_CAVEATS.

Highlights:

- `interactive_prompt_detected=no`
- `podkop_install_status=completed`
- `podkop_luci_ru_answer=n`
- `podkop_remove_https_dns_proxy_answer=n`
- `podkop_install_timeout_seconds=900`
- `podkop_package_installed=yes`
- `podkop_init_present=yes`
- `podkop_installed=yes`
- `sing_box_verified=yes`
- `router_registered=yes`
- `router_token_stored_root_only=yes`
- `vpn_agent_installed=yes`
- `watchdog_installed=yes`
- `agent_services_enabled=yes`
- `backend_reachable=1`
- `healthcheck_result=mixed_listener_missing`
- `raw_healthcheck_result=mixed_listener_missing`
- `install_stage_status=mixed_listener_missing`, fixed in Phase 5C.6.6 for future installs
- `profile_assigned=no`
- `install_result_reported=no`
- `network_firewall_wan_changes=no`
- `inbound_ssh_required_after_install=no`
- `final_status=installed_cgnat_safe`

## Post-Install Verification Result

Operator-provided read-only verification:

- `network_firewall_wan_changes=no`
- `openwrt_detected=yes`
- `openwrt_version=24.10.7`
- model: `Xiaomi Mi Router AX3000T`
- board_name: `xiaomi,mi-router-ax3000t`
- kernel: `6.6.141`
- architecture: `aarch64`
- `podkop_package_installed=yes`
- `podkop_init_present=yes`
- `podkop_status=not_running`
- `sing_box_package_installed=yes`
- `sing_box_process=not_running`
- `listener_127001_2080=missing`
- `vpn_agent_script_present=yes`
- `vpn_agent_apply_script_present=yes`
- `vpn_agent_init_present=yes`
- `vpn_agent_status=running`
- `watchdog_script_present=yes`
- `watchdog_init_present=yes`
- `watchdog_status=running`
- `/etc/vpn-agent/config`: present, contents not printed
- `backend_reachable=yes`
- `command_poll_state_present=yes`
- `last_poll_at=2026-07-03T18:48:34Z`
- `last_poll_status=ok_no_command`
- `secrets_printed=no`

Recent lab router logs:

- Podkop aborted because no outbound/profile field was configured.
- Watchdog daemon repeatedly printed `watchdog_status=disabled`.

Interpretation:

- This is a valid clean substrate install and CG-NAT enrollment result.
- It is not a profile-path success because no profile is assigned.
- No listener is expected until a real profile is assigned and applied.

## Backend Lab-Router State

Enrollment id: `f6d7efea-a2c5-450f-b302-283ec14191d0`.

Enrollment readback:

- status: `used`
- used_at: `2026-07-03 18:44:24.761369+00:00`
- router_id: `287f951d-dd0e-4de9-8d30-9871e9380164`
- token hash present: yes
- max_uses: `1`
- used_count: `0`, legacy deployed-backend caveat
- expires_at: `2026-07-04 00:04:17.293006+00:00`
- client: `Lab / Installer Validation`
- site: `Lab Router Site`
- router enrollment name: `Phase 5C.6.5A Retry Lab AX3000T OpenWrt 24.10.7`
- internet_channel_id: unset
- plaintext token visible in DB/audit: no

Router readback:

- router record created: yes
- router_id: `287f951d-dd0e-4de9-8d30-9871e9380164`
- name: `OpenWrt`
- status: `waiting_config`
- podkop_status: `podkop_stopped`
- sing_box_status: unset in deployed backend row
- last_healthcheck_status: unset in deployed backend row
- last_healthcheck_at: unset
- last_seen_at: `2026-07-03 19:02:13.575559+00:00`
- agent_version: `0.1.0`
- agent token hash present: yes
- applied_config_version: unset
- management_ip: unset
- not linked to production router: yes
- not linked to production provider credential/profile: yes

Polling and queues:

- command polling observed: yes, via router `last_seen_at` updates and operator `ok_no_command` state
- lab queued commands: `0`
- lab running commands: `0`
- lab stale queued/running commands: `0`
- lab commands since install window: `0`

Incidents:

- lab open incidents: `0`
- lab warning incidents: `0`
- lab critical incidents: `0`

Audit:

- lab audit actions since install: `router_enrolled:1`
- enrollment audits since install window: `1`
- install-result audits since install window: `0`
- audit token-like hits: `0`
- audit raw access URL hits: `0`
- audit provider-secret-like hits: `0`

## Production Safety Readback

Production server state:

- deploy marker: `fbeb820`
- backend `/health`: `{"status":"ok"}`
- backend `/version`: `{"name":"edgelink-manager","version":"0.5.1-observation"}`

Production router DB readback after staging republish:

- last_healthcheck_status: `success_verified`
- applied_config_version: `4`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- router status: `podkop_running`
- podkop_status: `podkop_running`
- last_seen_at: `2026-07-03 19:07:04.108034+00:00`

Production queues and incidents:

- queued commands: `0`
- running commands: `0`
- stale queued/running commands: `0`
- open incidents: `0`
- warning incidents: `0`
- critical incidents: `0`

Safety counters since lab install window `2026-07-03T18:04:17+00:00`:

- provider refresh/PATCH audit count: `0`
- production router apply command count: `0`
- new production profile/config versions greater than `4`: `0`

Automation guardrails:

- policy count: `1`
- dry_run_only: true
- kill_switch_enabled: true
- global_automation_enabled: false
- auto_refresh_allowed: false
- auto_push_allowed: false
- allowlists empty: yes
- active locks: `0`
- stuck locks: `0`

## Profile-Pending Semantics

Clean install with `profile_assigned=no` should not require Podkop to have an outbound or `sing-box` to expose `127.0.0.1:2080` yet.

Expected future installer semantics:

- `raw_healthcheck_result` remains the actual health result, for example `mixed_listener_missing`
- `profile_path_status` remains the raw profile/listener/path status
- `install_stage_status=profile_pending` when no profile is assigned and the only missing piece is profile/listener/proxy path
- `final_status=installed_cgnat_safe` remains valid if enrollment, token storage, agent/watchdog services, backend reachability, polling, packages, and network safety pass

Implemented in `scripts/openwrt-install.sh`:

- when `--profile-assigned no`, these raw statuses now map to `profile_pending` for install-stage status:
- `profile_path_failed`
- `mixed_listener_missing`
- `proxy_listener_missing`
- `sing_box_down`

If `--profile-assigned yes`, those statuses remain failures and should not be hidden.

Staging was rebuilt and republished after this semantics fix.

## Watchdog Disabled Semantics

Observed on lab router:

- init service status: running
- watchdog daemon output: `watchdog_status=disabled`

Code interpretation:

- `vpn-agent-watchdog` asks `/api/router/watchdog-policy` for router policy.
- The client prints `watchdog_status=disabled` when `ENABLED != 1`.
- Backend `watchdog_policy_for_router` returns disabled defaults with reason `channel_not_bound` if the router has no active primary channel/profile binding.
- This lab router has no profile/channel binding yet.

Conclusion:

- watchdog init service running: yes
- watchdog logic enabled: no
- disabled expected before profile/channel assignment: yes
- no active automation was enabled
- no production policy was changed

Recommendation for future reporting:

- Continue separating watchdog service state from watchdog policy/logic state.
- Do not treat `watchdog_status=disabled` as an install failure for no-profile lab installs.

## Install-Result Reporting Root Cause

Execute output showed:

- `install_result_reported=no`

Endpoint probe:

- dummy POST to deployed backend `/api/router/install-result`: HTTP `404`

Root cause:

- production backend is still deployed at `fbeb820`, which does not expose the newer `/api/router/install-result` endpoint.
- this is not a router auth or network issue; backend `/health` is reachable and command polling works

Required follow-up:

- deploy the Phase 5C.6.1+ backend before expecting production-like install-result persistence
- do not deploy backend in this phase without explicit approval

## Staging Artifact Status After Semantics Fix

Artifacts were rebuilt and republished to the existing staging install path only.

- installer: `https://install.ulukman.top/staging/openwrt.sh`
- manifest: `https://install.ulukman.top/staging/openwrt/stable/manifest.json`
- checksums: `https://install.ulukman.top/staging/checksums.stable.txt`
- staging root `/staging/`: HTTP `404`, no directory listing
- production root installer publish: not performed

Validation:

- local artifact build: passed
- generated installer shell syntax: passed
- generated installer static check: passed
- local artifact checksum validation: passed
- artifact secret scan: passed
- placeholder domain scan: passed
- public staging URL fetch: passed
- public staging artifact comparison against local build: passed
- public staging checksum validation: passed
- public staging static check: passed
- `publishable_execute=true`: passed

Current staging hashes:

- `openwrt.sh`: `5be5b3262fc3dae34079fb9700b4acc38ef5220db618b16b4dda04ff2e6d7ad7`
- `manifest.json`: `589942493fad7152ca76d3e406f89086671dcde9fa7452cccff8395abbb283d5`
- `checksums.stable.txt`: `f9f9d18ed5472d8b21500e9c734983d5d11e0966da14c58ac45d157f9e0a0b57`
- `podkop-install.sh`: `292da42b060f2eea935de80e3dd9ace4bb980a9559afb1af175f4468b7c9263f`

## Safety

- Production router used: no.
- Production router touched: no.
- Production router SSH: no.
- Lab router reset: no.
- Lab installer rerun by automation: no.
- Provider refresh/PATCH: no.
- Production router apply queued: no.
- Production profile/config version created: no.
- Scheduled refresh enabled: no.
- Mass push run: no.
- Broad automation enabled: no.
- Production DNS/WAN/firewall/network changed: no.
- Production root installer published: no.
- Phase 5D started: no.
- Audit logs/incidents deleted: no.
- Secrets printed or committed: no.

## Validation

Completed before final commit:

- `sh -n scripts/openwrt-install.sh`: passed
- `bash -n scripts/check-openwrt-installer-static.sh`: passed
- `bash scripts/check-openwrt-installer-static.sh scripts/openwrt-install.sh`: passed
- artifact builder: passed
- generated `openwrt.sh` syntax: passed
- generated `openwrt.sh` static check: passed
- artifact checksum validation: passed
- staging publish: passed
- public staging URL validation: passed
- public staging static check: passed
- staging root no-directory-listing check: passed
- artifact secret scan: passed
- placeholder scan: passed
- public export dry-run: passed with `secret_hits=0`, `private_hits=0`, `reconstruction_hits=0`, `source_map_hits=0`
- changed-file plaintext token scan: passed
- changed-file value-focused secret scan: passed
- broad changed-file scan found only expected installer variable names, not secret values
- `git diff --check`: passed

Backend tests were not run because no backend code was changed.

## Caveats And Blockers

- `used_count=0` on the used enrollment is a legacy deployed-backend caveat; `status=used` prevents intended reuse in current flow.
- Install-result persistence is blocked until the Phase 5C.6.1+ backend is deployed.
- Lab router has no active primary channel/profile binding, so watchdog logic remains disabled.
- Lab profile path has not been proven yet because no lab profile was assigned/applied.
- Full GitHub independence remains incomplete while the mirrored Podkop installer downloads runtime release packages/default config from GitHub endpoints.

## Recommendations

- Lab profile assignment/apply: GO for a new explicitly approved lab-only phase, using only the lab router and an approved lab-only profile source. Do not use production router or production provider refresh.
- Backend deploy: GO as a separate controlled backend deployment phase to bring `/api/router/install-result` and pending enrollment semantics live; not performed in this audit.
- Production install-domain root publish: NO-GO.
- Production one-line install approval: NO-GO.
- Phase 5D: NO-GO.
- Next exact task: prepare a lab-only profile assignment/apply plan for router `287f951d-dd0e-4de9-8d30-9871e9380164`, including source of the lab profile, queue safety checks, rollback/backup expectations, and success criteria requiring `success_verified` only after `profile_assigned=yes`.
