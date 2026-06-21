# OpenWrt Agent Notes

Phase 1 does not install Podkop and does not change router network or firewall settings.

## Router Reality From Phase 0

- OpenWrt 24.10.4 on Xiaomi Mi Router AX3000T.
- `wget`, `uci`, `nslookup`, `ping`, and `ip` are present.
- `curl` and `jq` are absent.
- Podkop is absent and must be reported as `podkop_missing` instead of treated as an installer failure.

## Phase 1 Endpoint

`POST /api/router/enroll/audit` accepts JSON and returns an accepted mock response. It performs no router-side changes.

Example payload:

```json
{
  "hostname": "OpenWrt",
  "model": "Xiaomi Mi Router AX3000T",
  "openwrt_version": "24.10.4",
  "podkop_status": "missing",
  "external_ip": "193.34.225.104",
  "checks": {
    "uci": true,
    "wget": true,
    "jq": false
  }
}
```

## Future Agent Rules

- Use POSIX shell and BusyBox-compatible commands.
- Prefer `wget` over `curl` unless `curl` is detected.
- Do not require `jq` for first enrollment.
- Do not mutate `/etc/config/network`, firewall, or Podkop config in audit mode.
- Save rollback data before any future apply operation.
