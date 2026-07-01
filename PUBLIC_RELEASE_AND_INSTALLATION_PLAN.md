# Public Release And Installation Plan

Date: 2026-07-01

## GitHub Model

Use GitHub for source control and review, not as the only runtime install path.

Decision for Phase 5C.5:

- Use an honest sanitized public repository/release model, not a misleading restricted-term export.
- Public docs may describe OpenWrt, Podkop, sing-box, proxy profile delivery, router agents, backups, and restore limits.
- Public materials must still exclude secrets, private domains, private IPs, private IDs, raw access URLs, rclone/restic credentials, DB dumps, customer data, and private incident/action logs.

Recommended repository model:

- Private repository or private deployment repository for real operations.
- Public sanitized repository or release artifacts for external review and users.
- No secrets.
- `.env.example` only.
- Example configs only.
- No customer/router/provider identifiers.
- No real private operational domains unless intentionally public.
- No private incident/action logs if IDs or metadata are sensitive.
- No private git history unless history has been separately reviewed.

## Never Public

The following must never be public:

- App master key.
- Provider API keys.
- Router tokens.
- Access URLs.
- rclone config.
- Restic password.
- `.env` files.
- Database dumps.
- Backup repository data.
- Private customer data.
- Real incident/action logs with sensitive IDs or metadata.
- SSH keys.
- OAuth tokens.

## Release Model

Recommended release process:

- Maintain tagged releases.
- Maintain changelog entries.
- Build release artifacts from a clean checkout.
- Publish checksums for install scripts and bundles.
- Sign release artifacts if possible.
- Pin install script versions through metadata.
- Keep current production scripts reviewed before publishing.
- Build OpenWrt artifacts with `scripts/build-openwrt-install-artifacts.sh`.
- Publish `openwrt.sh`, `openwrt/<channel>/manifest.json`, agent scripts, init scripts, a mirrored/pinned Podkop installer, and `checksums.<channel>.txt`.

## Install Hosting

Primary install hosting:

```text
https://install.<our-domain>/openwrt.sh
```

Secondary/mirror:

- GitHub release artifact.
- GitHub source tree for review.

Reason:

- GitHub raw can be blocked or unavailable.
- Our domain/server gives a stable URL, controlled metadata, and operational fallback.

## Recommended README Structure

- Project overview.
- Architecture.
- Quick start.
- Production warning.
- Backup setup.
- Router provisioning.
- Security notes.
- Migration and restore.
- Troubleshooting.
- Release integrity and checksums.

## Public Export Validation

Required scans before publishing:

- Secret scan.
- Private identifier scan.
- Source-map scan.
- Raw access URL scan.
- Long token-like string scan.
- `.env` and ignored-local-file exclusion check.

Current public export dry-run checks include:

- Technology terms allowed check.
- `secret_hits`.
- `private_hits`.
- `reconstruction_hits`.
- `source_map_hits`.

## Install Script Versioning

The hosted install script should:

- Support stable and beta channels.
- Resolve an install metadata document from our domain.
- Verify checksum/signature before executing downloaded components.
- Pin agent/watchdog versions.
- Avoid printing registration tokens.
- Default to dry-run or safe preview if the script is not yet production-ready.

## GitHub Role Versus Our Domain

GitHub role:

- Source code.
- Documentation.
- Issues and review.
- Tags and release history.
- Optional mirror artifacts.

Our domain/server role:

- Stable OpenWrt install URL.
- Panel/API runtime.
- Router registration endpoint.
- Install metadata.
- Signed/checksummed artifacts.
- Operational fallback and redirects.

## Channel Manifest

Manifest URL pattern:

```text
https://install.<our-domain>/openwrt/<stable|beta>/manifest.json
```

Required manifest properties:

- `version`.
- `channel`.
- `publishable_execute`.
- `podkop_install_url`.
- `podkop_install_sha256`.
- `vpn_agent_url` and `vpn_agent_sha256`.
- `vpn_agent_apply_url` and `vpn_agent_apply_sha256`.
- `vpn_agent_healthcheck_url` and `vpn_agent_healthcheck_sha256`.
- `vpn_agent_watchdog_url` and `vpn_agent_watchdog_sha256`.
- Init-script URLs and checksums.

Execute-mode installer must fail closed when required checksums are absent or mismatched.

## Current Readiness

Public GitHub readiness: PARTIAL.

Ready:

- Public export dry-run passes.
- Sanitized public export skeleton exists and now uses the honest OpenWrt/Podkop/sing-box public vocabulary.
- Secret/private/source-map scans are in place.
- Production docs now define release and install hosting model.
- Install artifact builder exists for channel manifests and checksums.

Remaining blockers:

- Hosted install domain pipeline is not yet implemented.
- Release signing/checksums are not yet automated.
- Public README and changelog should be reviewed before an external announcement.
- Installer execute mode still needs clean lab-router validation before production use.
