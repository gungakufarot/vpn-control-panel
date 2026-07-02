# CG-NAT Safe OpenWrt Router Onboarding

Date: 2026-07-02

## Summary

EdgeLink Manager must support customer routers behind CG-NAT. The backend must not rely on inbound SSH, inbound HTTP, port forwarding, public router IPs, or direct server-to-router access after installation.

The supported model is local initial install plus outbound HTTPS from the router to the backend.

## Why Inbound SSH Is Not Required

Many customer routers are behind CG-NAT, ISP firewalls, or private LTE/5G networks. In those networks our server cannot initiate SSH to the router.

EdgeLink avoids that dependency:

- A technician/customer runs the installer locally on the OpenWrt router.
- The router registers to the backend over outbound HTTPS.
- The router receives a long-lived router token during enrollment.
- `vpn-agent` polls the backend for commands over outbound HTTPS.
- `vpn-agent-watchdog` reports health/incidents over outbound HTTPS.
- Router apply is performed by the local `vpn-agent` after it polls a queued backend command.

No inbound SSH is required after installation.

## Admin Flow

An admin creates a router enrollment in the panel with:

- `client_id`
- `site_id`
- router display name
- optional internet channel/profile assignment
- one-time enrollment token
- expiration time
- `max_uses=1`
- `status=pending`

The backend stores only a hash of the enrollment token. The plaintext token is returned once in the create response so the install command can be copied to the technician/customer.

## Local Install Command

The technician/customer runs the command locally on the OpenWrt router:

```sh
wget -O /tmp/edgelink-install.sh https://install.<our-domain>/openwrt.sh
sh /tmp/edgelink-install.sh \
  --panel-url https://api.<our-domain> \
  --enrollment-token <one-time-token> \
  --channel stable
```

Default mode is dry-run. Real installation requires the explicit `--execute` flag.

## Installer Behavior

The installer:

- detects OpenWrt version and architecture
- checks disk, RAM, package manager, DNS, and backend reachability
- fetches the channel manifest from the install domain
- verifies required manifest fields and artifact checksums
- installs Podkop using the mirrored/pinned Podkop installer artifact
- does not install `sing-box` separately
- verifies `sing-box` after Podkop installation
- exchanges the one-time enrollment token for `router_id` and `router_token`
- stores `/etc/vpn-agent/config` with mode `0600`
- installs `vpn-agent`, `vpn-agent-apply`, healthcheck, watchdog, and init scripts
- enables and starts `vpn-agent` and `vpn-agent-watchdog`
- runs local healthcheck
- reports the install result to the backend over outbound HTTPS
- does not modify WAN, firewall, PPPoE, or general network configuration

## After Install

After installation:

- `vpn-agent` polls `/api/router/next-command` using `Authorization: Bearer <router_token>`.
- The backend returns no command or one queued command for that router.
- `vpn-agent` applies allowed commands locally.
- Command results are posted to `/api/router/command-result` over outbound HTTPS.
- `vpn-agent-watchdog` fetches policy from `/api/router/watchdog-policy`.
- Watchdog health and incidents are posted to `/api/router/incidents`.
- Install summaries are posted to `/api/router/install-result`.

Router tokens are not sent in POST bodies by the installed agent/watchdog scripts. They are sent in the `Authorization` header only.

## Command Delivery

Backend operators queue commands in the panel. The backend does not connect to the router. The router picks up commands through outbound polling.

This supports CG-NAT because the only required network direction is router-to-backend HTTPS.

## Health And Watchdog Reports

Health reports check:

- OpenWrt presence/version
- Podkop status
- `sing-box` status
- listener `127.0.0.1:2080` when configured
- backend reachability
- `vpn-agent` service status
- watchdog service status
- local command polling state when available

Reports are sanitized and must not include router tokens, provider credentials, raw access URLs, app master keys, backup credentials, or private keys.

## Troubleshooting Behind CG-NAT

If a router behind CG-NAT does not appear online:

- Confirm the installer was run locally on the router.
- Confirm router WAN has outbound internet.
- Confirm DNS works on the router.
- Confirm HTTPS to the backend is reachable from the router.
- Confirm system time is close enough for TLS validation.
- Confirm the enrollment token is not expired or already used.
- Run `scripts/openwrt-healthcheck.sh --panel-url https://api.<our-domain>` locally on the router.
- Check `/etc/init.d/vpn-agent status` locally.
- Check `/etc/init.d/vpn-agent-watchdog status` locally.
- Check local logs on the router.

Do not troubleshoot CG-NAT routers by expecting inbound SSH from the backend.

## What Still Requires Local Access

Local access is still required for:

- initial installation
- factory reset recovery
- broken WAN recovery
- broken DNS/opkg recovery
- router OS recovery when outbound HTTPS is impossible

## Current Phase 5C.6.1 Policy

- Production router install: NO-GO.
- Lab-router dry-run: GO only after a separate lab OpenWrt router is identified and approved.
- Lab-router execute install: NO-GO until dry-run passes and the runtime Podkop GitHub dependency decision is reviewed.
- Install-domain production publishing: NO-GO in this phase.
- Phase 5D: NO-GO.
