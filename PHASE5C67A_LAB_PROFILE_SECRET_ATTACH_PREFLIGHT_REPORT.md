# Phase 5C.6.7A Lab Profile Secret Attach Preflight Report

Date: 2026-07-04

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `origin/UI-control-panel-ulukman`
- Starting commit: `86a3376 Add lab profile assignment apply plan`
- Production deploy marker during preflight: `fbeb820`
- Production backend version during preflight: `0.5.1-observation`

## Status

Status: BLOCKED_NEEDS_LAB_SECRET.

The temporary lab-only profile/channel/router scope exists and remains isolated, but no approved lab-only raw connection URL was available through an approved secret intake method. No encrypted connection URL was attached. No apply command was queued.

## Safe Secret Intake

Approved intake methods checked:

- local root-only file `/root/edgelink-lab-profile-url.txt`: absent
- backend-host root-only file `/root/edgelink-lab-profile-url.txt`: absent
- local one-shot environment variable `EDGELINK_LAB_PROFILE_URL`: absent
- backend admin secret setter / echo-disabled prompt: not used because no secret was provided in this phase

Secret handling result:

- lab-only raw URL provided: no
- raw URL printed: no
- raw URL logged: no
- raw URL committed: no
- decrypted URL printed: no
- temporary file removed/shredded: not applicable, no file existed
- encrypted URL stored: no
- apply queued: no

Decision:

- do not invent a URL
- do not reuse production VPN config
- do not use production provider credentials
- stop before apply

## Lab Scope State

Lab router:

- router_id: `287f951d-dd0e-4de9-8d30-9871e9380164`
- client: `Lab / Installer Validation`
- site: `Lab Router Site`
- router status: `waiting_config`
- podkop_status: `podkop_stopped`
- sing_box_status: unset in backend row
- last_healthcheck_status: unset in backend row
- last_seen_at: `2026-07-03 20:15:38.596288+00:00`
- applied_config_version: unset
- applied_vpn_config_id: unset

Lab channel:

- channel_id: `640513d1-b067-460d-9cb4-b49c9c90d577`
- channel_code: `lab-ax3000t-temp-5c67`
- label: `Lab AX3000T Temporary Profile Channel 5C.6.7`
- assigned_vpn_config_id: `0e269274-17a1-40b7-95eb-4ab22ff96be2`

Lab profile placeholder:

- profile_id: `0e269274-17a1-40b7-95eb-4ab22ff96be2`
- title: `TEMP LAB-ONLY AX3000T profile placeholder 5C.6.7`
- source_type: `manual_lab_placeholder`
- status: `lab_pending_secret`
- config_version: `1`
- encrypted connection URL present: no
- masked URL present: no
- provider credential attached: no

Router-channel binding:

- binding_id: `15cfd0ac-d7a7-4010-a690-280f8e6ac9d2`
- is_primary: true
- status: `active`

## Scope-Isolated Preflight

Scope checks after failed secret intake:

- router target exact: yes
- channel target exact: yes
- profile target exact: yes
- binding target exact: yes
- channel active primary router binding count: `1`
- profile assigned channel count: `1`
- wrong-router apply commands in last hour: `0`
- provider credential attached to profile: no
- encrypted URL secret attached: no
- lab profile config version remains `1`: yes
- lab queued commands: `0`
- lab running commands: `0`
- lab stale queued/running commands: `0`
- lab queued/running apply commands: `0`
- lab open incidents: `0`
- lab warning incidents: `0`
- lab critical incidents: `0`
- audit secret-like hits in last hour: `0`

Apply readiness:

- enabled: false
- remaining blockers:
- `router_status_not_podkop_running`
- `podkop_status_not_running`
- `podkop_url_field_not_confirmed`
- `mixed_proxy_port_not_2080`
- `assigned_vpn_config_has_no_encrypted_url`
- `last_healthcheck_not_proxy_verified`
- `sing_box_down`

Expected blocker cleared after a valid lab secret is attached:

- `assigned_vpn_config_has_no_encrypted_url`

Expected blockers before actual apply:

- Podkop and `sing-box` may remain stopped until the lab apply command writes the profile and starts services.
- Last healthcheck may remain not proxy-verified until `profile_assigned=yes` and a real profile path succeeds.

## Production Safety Readback

Production router state:

- last_healthcheck_status: `success_verified`
- applied_config_version: `4`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- router status: `podkop_running`
- podkop_status: `podkop_running`
- last_seen_at: `2026-07-03 20:15:40.091096+00:00`

Production queues and incidents:

- queued commands: `0`
- running commands: `0`
- stale queued/running commands: `0`
- open incidents: `0`
- warning incidents: `0`
- critical incidents: `0`

Production/provider counters:

- production provider refresh/PATCH since last phase: `0`
- production apply commands since last phase: `0`
- new production profile/config versions since last phase: `0`

## Prepared Next Action, Not Executed

To unblock Phase 5C.6.7A, provide the lab-only raw connection URL through one approved secret intake method.

Recommended file method on the backend host:

```text
/root/edgelink-lab-profile-url.txt
```

Requirements for the file:

- owned by root
- mode `0600` or stricter
- contains exactly one lab-only connection URL
- not a production profile URL
- not a provider credential
- not committed to git
- removed after encrypted storage succeeds

Once provided, the next safe action is:

- read the file without printing it
- validate only scheme/fingerprint, without printing the raw value
- store the encrypted secret only on profile `0e269274-17a1-40b7-95eb-4ab22ff96be2`
- update profile status from `lab_pending_secret` to `lab_ready`
- keep provider credential null
- remove the temporary file
- rerun scope preflight
- do not queue apply until explicit approval

## Apply Plan Status

Apply command status:

- prepared as executable command: no
- queued: no
- reason: encrypted lab-only URL is still missing

Future apply must still satisfy:

- target router exactly `287f951d-dd0e-4de9-8d30-9871e9380164`
- use only channel `640513d1-b067-460d-9cb4-b49c9c90d577`
- use only profile `0e269274-17a1-40b7-95eb-4ab22ff96be2`
- queue exactly one apply command
- create router-local backup before modifying Podkop config
- verify Podkop running
- verify `sing-box` running
- verify listener `127.0.0.1:2080`
- verify health_status `success_verified`
- recheck production safety after apply

## Safety

- Phase 5D started: no
- production router touched: no
- production router SSH: no
- production apply queued: no
- production provider refresh/PATCH: no
- production profile/config version created: no
- production VPN config used: no
- production provider credentials used: no
- raw connection URL printed: no
- decrypted URL printed: no
- router token printed: no
- provider credentials printed: no
- APP_MASTER_KEY printed: no
- secrets committed: no
- apply queued: no

## Validation

Completed for this report-only phase:

- safe secret intake availability check: passed, no secret found
- backend metadata check for scope isolation: passed
- production safety readback: passed
- raw URL retrieval: not performed
- provider credential retrieval: not performed
- apply queue: not modified
- changed-file secret scan: passed
- plaintext raw URL scan: passed
- token/router-token scan: passed
- `git diff --check`: passed

## Recommendations

- Queue lab apply: NO-GO until a real lab-only encrypted connection URL is attached and preflight is rerun.
- Backend deploy: GO later as a separate controlled phase for `/api/router/install-result` and pending enrollment semantics; not required for this blocked secret attach.
- Production installer publish: NO-GO.
- Phase 5D: NO-GO.
