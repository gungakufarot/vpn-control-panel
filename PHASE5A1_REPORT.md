# Phase 5A.1 Report

Date: 2026-06-29

Repository: `https://github.com/gungakufarot/vpn-control-panel`

Branch: `UI-control-panel-ulukman`

Product name: `EdgeLink Manager`

Deployment path: `/opt/vpn-control-panel`

Router target used: `root@192.168.1.1:22`

## Status

Phase 5A.1 is complete.

Extended dry-run watchdog observation, fresh backup, disaster-recovery/secrets verification, SMTP capability check, public version metadata cleanup, UI pre-Phase5B review, and full validation were completed.

No active auto-refresh, automatic provider PATCH, automatic profile push, mass push, scheduled refresh, WAN/PPPoE change, `/etc/config/network` change, `/etc/config/firewall` change, private repo publishing, raw access URL reveal, or Phase 5B work was performed.

## Commits

- Starting HEAD: `650e704 Add phase 5A completion report`.
- Phase 5A.1 version metadata commit: `15749f9 Update neutral observation version`.
- Server deployment marker after Phase 5A.1: `/opt/vpn-control-panel/.deploy-commit = 15749f9`.
- This report records final Phase 5A.1 verification after runtime deployment.

## Server Preflight

Server preflight passed.

```text
backend=healthy
frontend=running
postgres=healthy
redis=healthy
caddy=running
public_health={"status":"ok"}
public_version_before_cleanup={"name":"edgelink-manager","version":"0.3.0-phase3e"}
deploy_marker_before_cleanup=aa295f0
```

Watchdog policy remained dry-run-only before any Phase 5A.1 work:

```text
policy_enabled=True
policy_mode=dry_run
policy_fail_threshold_seconds=30
policy_check_interval_seconds=10
policy_cooldown_seconds=300
policy_max_attempts_per_window=3
policy_attempt_window_seconds=900
policy_min_devices_down=1
policy_auto_refresh_allowed=False
policy_auto_push_allowed=False
policy_dry_run_only=True
```

## Fresh Backup

- Command: `/opt/vpn-control-panel/scripts/backup-now.sh`.
- Result: success.
- Backup timestamp: `20260629T151150Z`.
- Latest snapshot ID: `f212b2f3`.
- Restic snapshot listing verified `f212b2f3` as latest.
- No backup secrets were printed.

## Extended Watchdog Dry-Run Statistics

Statistics period start:

```text
2026-06-29T12:25:24.461959+00:00
```

Final dry-run statistics:

```text
watchdog_health_success_count=772
watchdog_health_failure_count=4
open_incidents=0
acknowledged_incidents=0
resolved_incidents=2
profile_path_failed_incidents=1
wan_down_incidents=1
backend_unreachable_incidents=0
sing_box_down_incidents=0
mixed_listener_missing_incidents=0
dry_run_would_refresh_decisions=1
cooldown_blocks=2
attempt_limit_blocks=1
provider_patch_events_since_phase5a=0
apply_commands_since_phase5a=0
```

Incidents created during Phase 5A validation remained resolved and were simulation-only:

```text
incident_1=profile_path_failed:resolved:occurrences=3:failed_seconds=30:reason=dry_run_would_be_blocked_by_attempt_limit
incident_2=wan_down:resolved:occurrences=1:failed_seconds=30:reason=health_status_not_eligible
```

False-positive assessment:

```text
false_positive_open_incidents=0
real_watchdog_false_incidents=0
simulation_incidents_resolved=2
assessment=healthy dry-run observation remains stable; no non-simulated incident is open
```

## Provider And Push Safety

Provider PATCH from watchdog:

```text
called=no
evidence=provider_patch_events_since_phase5a=0
```

Automatic apply from watchdog:

```text
called=no
evidence=apply_commands_since_phase5a=0
```

Mass push:

```text
called=no
```

## Router Verification

Non-mutating router healthcheck passed:

```text
health_status=success_verified
direct_ip=94.143.198.167
proxy_ip=77.90.60.67
direct_proxy_distinct=true
sing_box_status=running
listener_127_0_0_1_2080=true
backend_health=ok
applied_config_version=2
watchdog_service_status=running
```

Backend router state:

```text
router_status=podkop_running
router_podkop_status=podkop_running
router_sing_box_status=running
router_last_healthcheck_status=success_verified
router_applied_config_version=2
router_watchdog_status=healthy
router_watchdog_consecutive_failures=0
router_watchdog_last_health_status=success_verified
router_watchdog_failed_seconds=0
```

Cron check:

```text
podkop_list_update_cron=present
old_failover_cron=absent
```

Router config safety:

```text
podkop_profile_changed=no
/etc/config/network_changed=no
/etc/config/firewall_changed=no
WAN_or_PPPoE_changed=no
```

## DR And Secrets Verification

Latest snapshot `f212b2f3` was restored into a temporary verification directory and removed after checks.

Restored backup coverage:

```text
dr_restore_path_present=true
dr_database_dump_present=true
dr_env_file_present=true
dr_compose_file_present=true
dr_migrations_present=true
dr_master_key_present=true
dr_master_key_mode_octal=0o600
dr_dump_has_clients_table=true
dr_dump_has_secrets_table=true
dr_env_mentions_restic=true
dr_env_mentions_database=true
dr_compose_mounts_master_key_dir=true
dr_compose_mounts_rclone_config_ro=true
```

Restored encrypted secret coverage:

```text
dr_restored_secret_rows=13
dr_provider_credential_secret_rows=2
dr_access_url_secret_rows=11
```

Non-destructive decrypt verification:

```text
dr_secret_decrypt_probe_success=true
dr_secret_decrypt_probe_type=provider_credential
dr_secret_value_printed=false
dr_temp_restore_removed=true
```

This proves restored DB data and restored app master key can decrypt restored encrypted secrets. No decrypted value was printed.

## Version Metadata Cleanup

The old public version value was replaced with neutral observation metadata.

Code/package metadata changed:

```text
backend app_version=0.5.1-observation
frontend package version=0.5.1-observation
```

Server `.env` non-secret `APP_VERSION` line was updated without printing `.env` contents.

Runtime public endpoints after cleanup:

```text
public_health={"status":"ok"}
public_version={"name":"edgelink-manager","version":"0.5.1-observation"}
deploy_marker=15749f9
```

`/health` remains minimal and `/version` remains neutral.

## SMTP Status

SMTP check:

```text
smtp_enabled=False
smtp_configured=False
password_reset_email_available=False
email_change_confirmation_available=False
```

Decision:

```text
smtp_enabled_in_phase5a1=no
recovery_mode=CLI-only
emergency_cli_recovery=documented_in_UI_and_existing_cli
```

SMTP was not enabled because credentials/configuration are not present.

## UI/UX Pre-Phase5B Check

Automation UI was reviewed and remains suitable for Phase 5A.1:

```text
dry_run_mode_visible=true
active_mode_unavailable_and_disabled=true
last_watchdog_check_visible=true
last_health_classification_visible=true
incidents_visible=true
dry_run_decision_reason_visible=true
restricted_terms_in_frontend_bundle=0
```

No wording change was required beyond neutral version metadata.

## Validation

Local validation:

```text
python3 -m py_compile apps/backend/app/main.py apps/backend/app/cli.py: passed
backend pytest suite: 16 passed, 4 skipped
npm run build: passed
OpenWrt shell syntax checks: passed
frontend restricted-term scan: no hits
frontend source maps: none
public export dry-run: term_hits=0, secret_hits=0, scan_status=passed, publish_status=not_published
```

Deployed frontend scan:

```text
deployed_frontend_assets=assets/index-CpD0t5o-.js,assets/index-JRhvTruZ.css
deployed_frontend_forbidden_hits=
deployed_frontend_sourcemaps=
```

Runtime validation after deploy:

```text
backend=healthy
frontend=running
postgres=healthy
redis=healthy
caddy=running
watchdog_status=running
health_status=success_verified
```

## Blockers

No Phase 5A.1 blockers remain.

## Phase 5B Recommendation

Phase 5B is safe to start only after explicit confirmation, and only as a guarded design/implementation phase. Actual auto-refresh execution should remain disabled until Phase 5B acceptance criteria explicitly approve it.

Recommended Phase 5B gates:

```text
1. keep dry-run-only as the default and rollback-safe path as mandatory
2. require explicit policy flip for any active automation
3. keep provider PATCH blocked unless policy and acceptance criteria both allow it
4. keep automatic push blocked unless policy and acceptance criteria both allow it
5. add a kill switch before enabling any active automation
6. continue checking provider_patch_events=0 and apply_commands_from_watchdog=0 until active automation is explicitly approved
```
