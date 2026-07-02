# Pinned Podkop Installer Artifact

Date: 2026-07-02

## Source

- Source project: Podkop
- Source repository: `https://github.com/itdoginfo/podkop`
- Official installer source URL: `https://raw.githubusercontent.com/itdoginfo/podkop/refs/heads/main/install.sh`
- Upstream ref: `refs/heads/main`
- Upstream commit: `a64923db5a3bd57ee3d48449ed2a9e85ccb35bc1`
- Pinned URL: `https://raw.githubusercontent.com/itdoginfo/podkop/a64923db5a3bd57ee3d48449ed2a9e85ccb35bc1/install.sh`
- Mirrored path: `install-artifacts/sources/podkop-install.sh`
- Mirrored at: `2026-07-02T11:11:33Z`
- SHA256: `292da42b060f2eea935de80e3dd9ace4bb980a9559afb1af175f4468b7c9263f`
- Size: `11152` bytes
- First line: `#!/bin/sh`
- Reviewed by: automation
- Executed during review: no

## Static Review Notes

- The installer is a third-party shell script and must be reviewed again before production execution.
- It supports OpenWrt `opkg` and `apk` package managers.
- It checks OpenWrt compatibility and overlay space.
- It updates package lists during execution.
- It checks and may remove older/incompatible `sing-box` package versions.
- It installs Podkop packages from the latest upstream Podkop GitHub release during execution.
- It may download the default Podkop config from GitHub when upgrading old Podkop versions.
- It requires network access during execution.
- It still has runtime GitHub dependencies unless release packages and default config are also mirrored.

## Production Caveat

This pinned artifact removes runtime dependence on GitHub raw for the installer script itself, but it does not make the Podkop installation fully independent from GitHub.

Before production installer execution, choose one of these strategies:

- Mirror Podkop release package dependencies and default config through the install domain.
- Document and accept the runtime network requirement to GitHub release/API/raw endpoints.
- Add an installer fallback strategy that can use mirrored packages when GitHub is unavailable.

Phase 5C.6 does not execute this installer and does not publish it to the install domain.
