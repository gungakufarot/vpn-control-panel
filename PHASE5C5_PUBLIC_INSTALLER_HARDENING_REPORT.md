# Phase 5C.5 Public Installer Hardening Report

Date: 2026-07-02

## Result

Phase 5C.5 public/installer hardening completed for repository code, scripts, docs, and tests.

Status: PASS for repository hardening.

Production deployment status: NOT DEPLOYED in this phase.

Phase 5D status: NOT STARTED.

## Scope Completed

- Updated public-facing project metadata to `0.5.1-observation` and Phase `5C.4` examples.
- Removed stale private defaults from `.env.example`, README smoke-test examples, backend settings defaults, OpenWrt config examples, and docs under `docs/`.
- Replaced provider-assuming backup defaults with configurable repository resolution.
- Generalized backend backup status probing away from direct `gdrive:` assumptions.
- Replaced stale Phase 2 restore helper text with a manual-safe restore helper that prints no secrets.
- Hardened OpenWrt installer toward lab-ready install-domain operation.
- Added install artifact builder for OpenWrt channel manifests and checksums.
- Removed router token fields from agent result/incident POST bodies.
- Added raw URL helper-file cleanup and retention behavior on router apply.
- Updated public export model from restricted-term clean-room to honest sanitized public vocabulary.
- Added backend regression tests for Authorization-header router auth and token-field sanitization.

## Backup Hardening

Scripts now resolve restic storage in this order:

- `RESTIC_REPOSITORY`.
- `BACKUP_RESTIC_REPOSITORY`.
- `BACKUP_RCLONE_REMOTE` plus `BACKUP_RESTIC_PATH`.

Updated scripts:

- `scripts/backup-now.sh`.
- `scripts/backup-status.sh`.
- `scripts/backup-restore-test.sh`.
- `scripts/test-restore.sh`.
- `scripts/backup-retention.sh`.
- `scripts/restore-server.sh`.

Backend backup status now derives the configured remote/repository path and reports `backup_remote_configured` while retaining the old compatibility field.

`scripts/backup-cleanup-broken-gdrive.sh` remains explicitly provider-specific legacy repair tooling, not the generic backup model.

## OpenWrt Installer Hardening

`scripts/openwrt-install.sh` now supports:

- `--install-base-url`.
- `--manifest-url`.
- `--podkop-install-url`.
- `--channel stable|beta`.
- Dry-run default.
- Execute mode with one-time registration token exchange.
- Channel manifest fetch from the install domain.
- SHA256 verification for downloaded agent scripts and init scripts.
- SHA256 verification for the mirrored/pinned Podkop installer before execution.
- Podkop-first flow with sing-box verification after Podkop.
- No separate sing-box install.
- No WAN/firewall/PPPoE/general network mutation.
- Router ID and router agent token storage only after `/api/router/enroll` succeeds.

`scripts/build-openwrt-install-artifacts.sh` now builds:

- `openwrt.sh`.
- `openwrt/<channel>/manifest.json`.
- OpenWrt agent scripts.
- OpenWrt init scripts.
- `checksums.<channel>.txt`.

The builder marks manifests `publishable_execute=false` unless a mirrored/pinned Podkop installer file is provided.

## Router Token Hardening

Agent scripts continue to send `Authorization: Bearer` headers.

Removed token fields from POST bodies in:

- `scripts/openwrt/vpn-agent`.
- `scripts/openwrt/vpn-agent-apply`.
- `scripts/openwrt/vpn-agent-watchdog`.

Backend body-token fallback remains for migration compatibility, but new tests prove valid header auth takes precedence and body token fields are not stored in command result JSON, incident details, last-event JSON, router state params, or audit metadata.

## Raw URL Backup Policy

`scripts/openwrt/vpn-agent-apply` now:

- Keeps `/etc/vpn-agent/backups` and per-apply backup directories root-only.
- Keeps masked Podkop diagnostics.
- Keeps `old-url.masked.txt` for diagnostics.
- Never posts raw old URL data to the backend.
- Deletes `old-url.raw` and raw diagnostic files after successful apply plus health observation.
- Deletes stale raw helper files after `RAW_URL_RETENTION_DAYS`, default `7`.

## Public Release Model

Decision: use an honest sanitized public release/repository model.

Allowed public vocabulary now includes:

- OpenWrt.
- Podkop.
- sing-box.
- Router agents.
- Proxy profile delivery.
- Backup and restore limitations.

Still prohibited from public release:

- `.env` files.
- Provider API keys.
- Router tokens.
- Raw access URLs.
- rclone config and OAuth tokens.
- Restic password.
- App master key.
- SSH keys.
- DB dumps and backup archives.
- Private domains, IPs, private IDs, customer data, private logs, and private incident/action metadata.
- Private git history unless separately reviewed.

`scripts/public-export.sh` now allows honest technology terms while retaining checks for secrets, private identifiers, raw access URLs, reconstruction helpers, and source maps.

## Documentation Updated

- `README.md`.
- `.env.example`.
- `BACKUP_STORAGE_AND_RETENTION_PLAN.md`.
- `ROUTER_PROVISIONING_PLAN.md`.
- `DISASTER_RECOVERY_AND_MIGRATION_PLAN.md`.
- `PUBLIC_RELEASE_AND_INSTALLATION_PLAN.md`.
- `docs/architecture.md`.
- `docs/disaster-recovery.md`.
- `docs/public-release-plan.md`.
- `docs/smtp.md`.

## Verification

Shell syntax checks:

- `bash -n` passed for changed bash scripts.
- `sh -n` passed for changed OpenWrt scripts.

Backend tests:

```text
71 passed, 4 skipped, 2 warnings
```

Warnings were `httpx` deprecation warnings for raw text upload in the new TestClient regression tests.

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

Artifact builder validation outside the repo tree:

```text
artifact_dir=/tmp/opencode/edgelink-openwrt-artifacts-phase5c5/openwrt/stable
manifest=/tmp/opencode/edgelink-openwrt-artifacts-phase5c5/openwrt/stable/manifest.json
checksums=/tmp/opencode/edgelink-openwrt-artifacts-phase5c5/checksums.stable.txt
publishable_execute=false
warning=podkop_installer_file_missing_manifest_is_dry_run_only
```

Changed-file scan:

```text
changed_file_secret_scan=passed
```

Whitespace check:

```text
git diff --check: passed
```

## Remaining Blockers

Router installer production readiness remains NO-GO until:

- Install-domain artifact hosting is deployed.
- Mirrored/pinned Podkop installer artifact is selected, checksummed, and validated.
- Signature policy is implemented or explicitly deferred.
- Clean lab-router dry-run passes.
- Clean lab-router execute run passes.
- Registration endpoint flow is tested on a clean router.
- Reboot persistence is tested.
- Observation window passes without queue/incident regressions.

Disaster recovery remains PARTIAL until a full temporary-server restore drill passes.

No Phase 5D work, provider refresh, router apply, scheduled refresh, mass push, canary execution, DNS change, WAN/firewall/network change, production deploy, or production secret access was performed in Phase 5C.5.
