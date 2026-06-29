# Phase 4 Report

Date: 2026-06-29

Repository: `https://github.com/gungakufarot/vpn-control-panel`

Branch: `UI-control-panel-ulukman`

Product name: `EdgeLink Manager`

Deployment path: `/opt/vpn-control-panel`

Router target used: `root@192.168.1.1:22`

## Status

Phase 4 is complete.

One selected assigned provider profile was refreshed after explicit admin confirmation, the new access URL was stored encrypted, `config_version` was incremented from `1` to `2`, the updated profile was pushed to the selected test router through the existing backup/apply/rollback-safe path, and post-refresh reboot health was verified.

No automatic refresh, watchdog automation, multi-device mass push, provider refresh without confirmation, network/firewall/WAN/PPPoE change, old failover cron enablement, raw access URL reveal, or Phase 5 work was performed.

## Commits

- Phase 4 runtime code: `8c60a45 Add phase 4 manual profile refresh`.
- Server deployment marker: `/opt/vpn-control-panel/.deploy-commit = 8c60a45`.
- This report records the final Phase 4 verification after runtime deployment.

## Server Preflight

- Server path `/opt/vpn-control-panel` is a deployed copy, not a git checkout.
- Compose status before Phase 4 work: backend healthy, frontend running, postgres healthy, redis healthy, caddy running.
- Public `/health`: `{"status":"ok"}`.
- Public `/version`: `{"name":"edgelink-manager","version":"0.3.0-phase3e"}`.

## Pre-Work Backup

- Command: `/opt/vpn-control-panel/scripts/backup-now.sh`.
- Result: success.
- Backup timestamp: `20260629T104447Z`.
- Snapshot ID: `85e67577`.
- No backup secrets were printed.

## Code Changes

Backend:

- Added migration `010_phase4_manual_refresh.sql` with refresh timestamp/status/metadata fields for access profiles.
- Added authenticated admin endpoint `POST /api/access-profiles/{profile_id}/manual-refresh`.
- Required explicit `confirm=true` for provider refresh.
- Supported `refresh_only` and `refresh_and_push` modes, with Phase 4 using only the selected assigned profile and selected test router.
- Performed provider refresh through the selected provider config only.
- Stored the new access URL through encrypted secret storage and returned only the masked URL.
- Incremented `config_version` after successful refresh.
- Queued the existing `apply_connection_url` router command for safe push with rollback enabled.
- Added manual refresh audit events without raw URL data.

Frontend:

- Added explicit confirmation flow for profile refresh actions.
- Added selected-channel action to refresh and send one profile to one device.
- Kept mass send disabled.
- Updated rollback status wording so `failed_rolled_back` is shown as rollback success instead of generic failure.

## Local Verification Before Deploy

```text
python3 -m py_compile apps/backend/app/main.py apps/backend/app/cli.py: passed
PYTHONPATH=apps/backend pytest apps/backend/tests: 12 passed, 4 skipped
npm run build from apps/frontend: passed
frontend source/dist restricted-term scan: frontend_forbidden_hits=0
```

## Deployment

- Changed files were staged under `/opt/vpn-control-panel/phase4-rsync-staging/` and copied into the deployed paths.
- Backend and frontend containers were rebuilt/recreated.
- Migration status: `010_phase4_manual_refresh.sql` applied.
- Deployed frontend assets:

```text
assets/index-XOvqjAUZ.js
assets/index-1e2JkdNG.css
```

- Deployed frontend source maps: none.
- Deployed frontend restricted-term scan: no hits.

## Pre-Refresh Router Health

Pre-refresh healthcheck command:

```text
command_id=a72324b3-5d81-4be7-ae0b-5ff3b15e1729
result_status=success_verified
listener=127.0.0.1:2080
direct_ip=94.143.197.214
proxy_ip=77.90.60.67
direct_proxy_distinct=true
backend_health=ok
```

Backend state before refresh:

```text
router_status=podkop_running
podkop_status=podkop_running
sing_box_status=running
last_apply_status=success_verified
applied_config_version=1
```

## Safe Provider Sync

Safe provider GET sync before refresh:

```text
account_id=dc3dd79b-80cf-4acb-bfef-66e1ea337925
status=ok
locations_count=29
configs_count=11
changed_configs=0
mode=safe_get_only
```

No provider PATCH was performed during safe GET sync.

## Manual Provider Refresh

Selected Phase 4 objects:

```text
profile_id=7bbfe260-6cd4-4e56-b31d-0da19c8661f9
provider_config_id=221961
provider_account_id=dc3dd79b-80cf-4acb-bfef-66e1ea337925
internet_channel_id=87740697-1496-4ca1-a584-b35dda0b618a
router_id=eea7432f-634e-4411-99bb-af433d35f8aa
```

Manual refresh endpoint result:

```text
http_status=200
status=ok
mode=refresh_and_push
provider_patch_called=yes
selected_profile_only=yes
old_config_version=1
new_config_version=2
old_masked_url=vless://*** len=271
new_masked_url=vless://*** len=271
```

Stored profile state after refresh:

```text
profile_config_version=2
profile_connection_url_masked=vless://*** len=271
profile_external_config_id=221961
profile_stealthsurf_config_id=221961
profile_last_refreshed_at=2026-06-29 11:05:58.934985+00:00
profile_provider_refresh_status=success
```

No raw access URL was printed, committed, shown in UI, returned in the API response, or written to this report.

## Safe Push

Push command created by manual refresh:

```text
command_id=d6571361-d15b-4104-a346-306be89c646f
command_type=apply_connection_url
status=success
result_status=success_verified
backup_path=/etc/vpn-agent/backups/apply-20260629-110624
config_version=2
finished_at=2026-06-29 11:06:47.945883+00:00
```

Router backup verification:

```text
apply_backup_exists=true
```

Rollback result:

```text
rollback_triggered=no
reason=apply_succeeded
```

Backend state after push:

```text
router_status=podkop_running
podkop_status=podkop_running
sing_box_status=running
direct_ip=94.143.197.214
proxy_ip=77.90.60.67
last_healthcheck_status=success_verified
last_apply_status=success_verified
last_backup_path=/etc/vpn-agent/backups/apply-20260629-110624
applied_config_version=2
applied_vpn_config_id=7bbfe260-6cd4-4e56-b31d-0da19c8661f9
```

## Reboot Test

Pre-reboot checks:

```text
cache_path=/tmp/sing-box-cache.db
service_listen_address=127.0.0.1
mixed_proxy_enabled=1
mixed_proxy_port=2080
old_failover_cron=absent
podkop_list_update_cron=present
```

Router reboot result:

```text
ssh_returned_after_seconds=35
```

Post-reboot direct router health:

```text
health_status=success_verified
direct_ip=94.143.198.167
proxy_ip=77.90.60.67
direct_proxy_distinct=true
sing_box_status=running
listener=127.0.0.1:2080
backend_health=ok
cache_path=/tmp/sing-box-cache.db
service_listen_address=127.0.0.1
mixed_proxy_enabled=1
mixed_proxy_port=2080
old_failover_cron=absent
```

The WAN external IP changed during the reboot from `94.143.197.214` to `94.143.198.167`; backend router and channel state were updated after heartbeat and post-reboot healthcheck.

Post-reboot backend healthcheck command:

```text
command_id=022c81fb-2146-4052-8481-376e05f91dc7
command_type=run_healthcheck
status=success
result_status=success_verified
finished_at=2026-06-29 11:09:54.663816+00:00
```

## Backend And UI Status

Final backend router/channel/profile state used by EdgeLink Manager UI:

```text
router_status=podkop_running
current_external_ip=94.143.198.167
podkop_status=podkop_running
sing_box_status=running
direct_ip=94.143.198.167
proxy_ip=77.90.60.67
last_healthcheck_status=success_verified
last_apply_status=success_verified
last_backup_path=/etc/vpn-agent/backups/apply-20260629-110624
applied_config_version=2
channel_current_external_ip=94.143.198.167
profile_config_version=2
profile_connection_url_masked=vless://*** len=271
```

Manual refresh audit events recorded:

```text
manual_profile_refresh_and_push_requested
manual_profile_refresh_provider_call_started
manual_profile_refresh_success
manual_profile_refresh_push_started
manual_profile_refresh_push_success
manual_profile_refresh_reboot_test_started
manual_profile_refresh_reboot_test_success
```

## Runtime Verification

Server/runtime verification after Phase 4:

```text
backend=healthy
frontend=running
postgres=healthy
redis=healthy
caddy=running
public_health={"status":"ok"}
public_version={"name":"edgelink-manager","version":"0.3.0-phase3e"}
deploy_commit=8c60a45
```

Final deployed frontend scan:

```text
frontend_assets=assets/index-1e2JkdNG.css,assets/index-XOvqjAUZ.js
frontend_sourcemaps=
frontend_forbidden_hits=
```

## Acceptance Criteria Status

- Fresh server backup succeeds: passed, snapshot `85e67577`.
- Public `/health` stays minimal: passed.
- Public `/version` stays neutral: passed.
- Safe provider GET sync before refresh: passed.
- Manual provider refresh requires explicit admin confirmation: passed.
- Exactly one selected assigned profile refreshed: passed.
- New access URL stored encrypted and only masked URL exposed: passed.
- `config_version` incremented from `1` to `2`: passed.
- Safe push to selected test router through backup/apply/rollback path: passed.
- Apply result verified as `success_verified`: passed.
- Rollback remains available and was not triggered because apply succeeded: passed.
- Post-refresh reboot test passes: passed.
- Backend/UI state updated after WAN IP change: passed.
- No automatic refresh/watchdog/mass push: passed.
- No old failover cron enablement: passed.
- No network/firewall/WAN/PPPoE changes were made: passed.
- No raw access URLs or secrets are printed/committed: passed for committed files and report.

## Notes

- The OpenWrt health acceptance signal is the agent healthcheck: `/etc/config/podkop` present, `sing-box` running, mixed listener active on `127.0.0.1:2080`, proxy IP distinct from direct IP, and backend health OK.
- `/etc/init.d/podkop status` is not used as the Phase 4 acceptance signal for this Podkop 0.7 setup; the data path remained healthy after reboot through `sing-box` and the mixed listener.

## Blockers

No Phase 4 blockers remain.

## Recommendation For Phase 5

Do not proceed to Phase 5 without explicit confirmation.

Recommended next phase focus:

```text
1. observe the refreshed profile over normal traffic for stability
2. add any automatic provider refresh/watchdog behavior only behind explicit Phase 5 requirements and controls
3. keep mass push disabled until dedicated acceptance criteria exist
4. document Podkop service status semantics separately from agent healthcheck status
```
