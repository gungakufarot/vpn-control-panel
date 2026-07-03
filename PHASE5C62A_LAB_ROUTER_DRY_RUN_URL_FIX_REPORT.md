# Phase 5C.6.2A Lab Router Dry-Run URL Fix Report

Date: 2026-07-03

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `UI-control-panel-ulukman`
- Source commit before this fix: `188ebf6a7c825c80d077e254c7abdeda08ddfefd`
- Production deploy marker observed for backend: `0.5.1-observation` via public `/version`

## Previous Phase 5C.6.2 Dry-Run Summary

- Lab target: separate lab AX3000T OpenWrt router, not the production router.
- Command without `--manifest-url`: downloaded `https://install.ulukman.top/staging/openwrt.sh`, then failed because generated `openwrt.sh` defaulted to `https://install.example-control.test`.
- Command with explicit `--manifest-url`: completed dry-run successfully.
- Dry-run result confirmed outbound-only model, no WAN/firewall/network changes, no router registration, and no service start in dry-run.
- Lab dry-run detections requiring clarification: `podkop_installed=yes`, `sing_box_verified=no`, `vpn_agent_installed_current=yes`, `watchdog_installed_current=no`.

## Root Cause

- `scripts/build-openwrt-install-artifacts.sh` copied `scripts/openwrt-install.sh` directly into published `openwrt.sh`.
- The copied installer retained the placeholder default `install_base_url` value.
- The manifest itself was already generated with the staging URL, but the simple one-line command did not pass `--manifest-url`, so the installer resolved the manifest from the wrong placeholder base URL.

## Fix

- Builder now generates `openwrt.sh` with the selected `INSTALL_BASE_URL` embedded.
- Source installer default is now staging-safe instead of placeholder-based.
- Installer help documents `--install-base-url` as the override for the primary install artifact base URL.
- `vpn-agent-healthcheck` no longer carries a placeholder `api.example-control.test` fallback; absent `API_BASE` now reports backend unreachable instead of probing a fake domain.

Published staging values:

- `install_base_url`: `https://install.ulukman.top/staging`
- Manifest URL: `https://install.ulukman.top/staging/openwrt/stable/manifest.json`
- Checksums URL: `https://install.ulukman.top/staging/checksums.stable.txt`

## Rebuilt And Republished Artifacts

- Build output: `/tmp/opencode/phase5c62a-openwrt-artifacts`
- Channel: `stable`
- Mirrored Podkop installer included: yes
- `publishable_execute`: `true`
- Republished staging path on control-panel host: `/srv/edgelink-install-staging`
- Public install URL: `https://install.ulukman.top/staging/openwrt.sh`
- Public manifest URL: `https://install.ulukman.top/staging/openwrt/stable/manifest.json`
- Public checksums URL: `https://install.ulukman.top/staging/checksums.stable.txt`

## Artifact Validation

- Public `openwrt.sh` fetch: passed
- Public manifest fetch: passed
- Public checksums fetch: passed
- Public fetched checksum validation: passed
- Manifest validation: passed
- `publishable_execute`: `true`
- Podkop installer sha256 present: yes
- Generated `openwrt.sh` default: `https://install.ulukman.top/staging`
- `install.example-control.test` hits in published runtime artifacts: `0`
- `example-control.test` hits in published runtime artifacts: `0`

Shell syntax:

- Generated `openwrt.sh`: passed
- Generated `openwrt-healthcheck.sh`: passed
- Generated `openwrt-uninstall.sh`: passed
- Generated mirrored `podkop-install.sh`: passed
- Generated `vpn-agent`: passed
- Generated `vpn-agent-apply`: passed
- Generated `vpn-agent-healthcheck`: passed
- Generated `vpn-agent-watchdog`: passed
- Generated init scripts: passed
- Source OpenWrt scripts: passed
- Builder `bash -n`: passed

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

Changed-file secret scan:

- Raw access URL hits: `0`
- Provider key hits: `0`
- Router token value hits: `0`
- `APP_MASTER_KEY` hits: `0`
- rclone/restic secret hits: `0`
- Private key block hits: `0`
- Long token-like value hits after fixed error-string allowlist: `0`
- Plaintext enrollment token hits in committed files: `0`

`git diff --check`: passed.

## Fresh Lab Enrollment

- Created: yes
- Fresh enrollment id: `21fbb463-8f38-45ec-bd9d-6f9667fd542c`
- Status: `pending`
- `max_uses`: `1`
- `used_count`: `0`
- Expiration: `2026-07-03T23:42:04.329977+00:00`
- Token stored hashed: yes
- Plaintext token stored in this report: no
- Plaintext token committed: no
- Previous Phase 5C.6.2 token id `e5e28ad3-5f78-4dc2-9227-acf6f6b0904f` revoked: yes

## Lab-Router State Clarification

Automation did not SSH into the lab router. The current state below is based on the operator-provided dry-run output only and must be confirmed with read-only inventory before any real install.

Dry-run interpretation:

- Podkop status: `podkop_installed=yes` reported by installer; likely genuine package/service/config presence, but not independently confirmed.
- sing-box status: `sing_box_verified=no`; installer did not find `sing-box` by command, service status, or PID. It may be missing, stopped, or present without the expected service/process signals.
- EdgeLink vpn-agent status: `vpn_agent_installed_current=yes`; likely `/usr/bin/vpn-agent` or `/etc/init.d/vpn-agent` exists. It may be a genuine stale EdgeLink file or a false-positive name collision.
- Watchdog status: `watchdog_installed_current=no`; installer did not detect watchdog service or binary.
- Clean enough for real install: no, not until inventory confirms what the existing Podkop and vpn-agent files are.
- Real install recommendation: do not use `--force` yet. First run read-only inventory. If vpn-agent files are stale EdgeLink leftovers, prefer explicit cleanup/uninstall before real install. Use `--force` only after confirming the existing files are safe to overwrite.

Read-only lab-router inventory commands for the operator:

```sh
cat /etc/openwrt_release
ubus call system board
opkg list-installed | grep -i podkop || true
/etc/init.d/podkop status 2>/dev/null || true
uci show podkop 2>/dev/null | sed -E 's#(url|password|token|key|secret)=.*#\1=<redacted>#g' || true
opkg list-installed | grep -i sing-box || true
pgrep -af sing-box || true
ss -lntup 2>/dev/null | grep -E '127.0.0.1:2080|:2080' || true
ls -l /usr/bin/vpn-agent /usr/bin/vpn-agent-watchdog /usr/bin/vpn-agent-apply /etc/init.d/vpn-agent /etc/init.d/vpn-agent-watchdog 2>/dev/null || true
test -f /etc/vpn-agent/config && echo "vpn-agent-config=present" || echo "vpn-agent-config=absent"
```

Do not print `/etc/vpn-agent/config` contents. Do not print tokens. Do not print raw URLs.

## Safety

- `--execute` run: no
- Real install run: no
- Production router used: no
- Production router SSH: no
- Production router changed: no
- Lab router mutated by automation: no
- WAN/firewall/network changed: no
- Podkop installed on lab router: no
- sing-box installed: no
- vpn-agent enabled or started: no
- watchdog enabled or started: no
- Provider refresh/PATCH run: no
- Router apply queued: no
- New production profile/config version created: no
- Active canary run: no
- Simulated failure canary run: no
- Scheduled refresh enabled: no
- Mass push run: no
- Phase 5D started: no

## Final Operator Command

Masked command only; plaintext token is returned only in the operator-facing final response.

```text
wget -O /tmp/edgelink-install.sh https://install.ulukman.top/staging/openwrt.sh && sh /tmp/edgelink-install.sh --panel-url https://api.ulukman.top --enrollment-token '<TOKEN>' --channel stable --dry-run
```

No `--manifest-url` is required.

## Recommendation

- Rerun lab-router dry-run now: yes.
- Lab-router real install: NO-GO until read-only inventory clarifies Podkop, sing-box, and existing vpn-agent files.
- Install-domain production root publish: NO-GO in this phase; staging only was fixed and republished.
- Phase 5D: NO-GO.
