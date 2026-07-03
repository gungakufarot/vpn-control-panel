# Phase 5C.6.7 Lab Profile Assignment Apply Plan

Date: 2026-07-04

## Repository

- Repository: `https://github.com/gungakufarot/vpn-control-panel`
- Branch: `origin/UI-control-panel-ulukman`
- Starting commit: `5f059af Refine clean lab install health semantics`
- Production deploy marker during planning: `fbeb820`
- Production backend version during planning: `0.5.1-observation`

## Status

Status: BLOCKED_NEEDS_LAB_PROFILE_SOURCE.

The clean lab AX3000T is ready for a lab-only profile assignment/apply phase, but no approved lab-only profile source exists in the backend. No apply command was queued. No production provider refresh, production profile version, production router command, scheduled refresh, mass push, or broad automation was run.

## Current Lab Router State

Lab router target:

- router_id: `287f951d-dd0e-4de9-8d30-9871e9380164`
- router name: `OpenWrt`
- client: `Lab / Installer Validation`
- site: `Lab Router Site`
- status: `waiting_config`
- podkop_status: `podkop_stopped`
- sing_box_status: unset in backend row
- last_healthcheck_status: unset in backend row
- last_seen_at: `2026-07-03 19:37:24.278994+00:00`
- agent token hash present: yes
- applied_config_version: unset
- applied_vpn_config_id: unset
- watchdog_status: `disabled`
- watchdog_consecutive_failures: `0`

Operator-confirmed lab state from Phase 5C.6.6:

- `vpn-agent` running: yes
- watchdog init service running: yes
- backend reachable: yes
- command polling works: `ok_no_command`
- profile assigned: no
- Podkop package installed: yes
- `sing-box` package installed: yes
- Podkop running: no, expected until profile assignment
- `sing-box` process/listener: not running/missing, expected until profile assignment
- no WAN/firewall/network changes: yes
- no inbound SSH required: yes
- no secrets printed: yes

Lab queue and incidents:

- lab queued commands: `0`
- lab running commands: `0`
- lab stale queued/running commands: `0`
- lab queued/running apply commands: `0`
- lab open incidents: `0`
- lab warning incidents: `0`
- lab critical incidents: `0`

Lab channel/binding state:

- lab-scoped internet channels found: `0`
- lab-scoped assigned channels found: `0`
- lab-scoped active channels found: `0`
- lab router active channel bindings: `0`
- conclusion: the lab router has no active primary channel/profile binding yet

## Production Safety Readback

Production router readback:

- last_healthcheck_status: `success_verified`
- applied_config_version: `4`
- watchdog_status: `healthy`
- watchdog_consecutive_failures: `0`
- sing_box_status: `running`
- router status: `podkop_running`
- podkop_status: `podkop_running`
- last_seen_at: `2026-07-03 19:37:31.105872+00:00`

Production queues and incidents:

- queued commands: `0`
- running commands: `0`
- stale queued/running commands: `0`
- open incidents: `0`
- warning incidents: `0`
- critical incidents: `0`

Safety counters since Phase 5C.6.6:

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
- allowlists count: `0`
- active locks: `0`
- stuck locks: `0`

Backup state:

- recent successful backup count within 24 hours: `1`
- note: this is a platform backup signal, not a router-local Podkop backup

## Lab-Only Profile Source Status

Sanitized backend inspection checked only labels, scope, status, and secret-presence booleans. No raw access URLs or provider credentials were fetched or printed.

Backend totals:

- total VPN configs: `11`
- configs with lab/test/qa/sandbox label evidence: `0`
- configs owned by lab client provider account: `0`
- configs assigned to lab-scoped channel: `0`
- configs with encrypted connection URL secret: `11`
- free or available configs: `10`
- total StealthSurf/provider accounts: `1`
- provider accounts owned by lab client: `0`
- provider accounts with lab/test/qa/sandbox label evidence: `0`

Approved lab-only profile source:

- found: no
- source type: none
- scope: none
- safe to use: no
- secrets printed: no

Rejected sources:

- production client profiles: rejected
- production provider credentials: rejected
- production router config: rejected
- unlabeled or cross-client configs: rejected
- raw access URLs without explicit lab scope: rejected

Decision:

- no approved lab-only profile source exists now
- lab profile assignment/apply is blocked until an operator provides or approves a dedicated lab-only source

## Required Input To Unblock

One of the following must be provided or created in a separate approved step:

- dedicated lab-only StealthSurf/provider config URL/token
- dedicated lab-only static outbound config
- dedicated backend test profile already present and clearly labeled lab-only
- temporary non-production profile provided by the operator for this exact lab test

The source must be scoped to:

- client: `Lab / Installer Validation`
- site: `Lab Router Site`
- router_id: `287f951d-dd0e-4de9-8d30-9871e9380164`

The source must not be shared with production clients, production providers, production routers, or any cross-client config.

## Scope Isolation Checks

Required before any future apply:

- command target router id exactly equals `287f951d-dd0e-4de9-8d30-9871e9380164`
- router client/site exactly equals `Lab / Installer Validation` / `Lab Router Site`
- lab internet channel is created or selected under the lab site only
- lab profile is created or selected under the lab client/site only
- provider credential, if any, is lab-owned or explicitly approved for lab testing only
- `router_channel_bindings` active primary binding count for the lab channel equals `1`
- `internet_channels.assigned_vpn_config_id` equals the lab profile id only
- production router id is absent from all queued commands
- production provider credential is absent from the lab profile
- production config version remains `4`
- production queues remain zero
- active automation remains disabled

Current scope isolation status:

- router target exact: yes
- profile target exact: no approved profile exists
- provider credential lab-only: no approved provider exists
- cross-scope risk if applying now: yes
- decision: do not apply

## Backup And Rollback Plan

Backup expectations before future apply:

- verify platform backup status is ready
- capture current lab router DB row
- capture lab queue state
- capture lab incident state
- capture current Podkop package/init/status
- capture current `sing-box` package/process/listener status
- capture current `/etc/config/podkop` presence without printing contents
- capture current `/etc/sing-box/config.json` presence without printing contents
- capture current router applied_config_version/profile state
- ensure `vpn-agent-apply` will create a local backup before modifying Podkop config

Rollback expectations:

- failed apply must affect only the lab router
- failed apply must not touch production router, production profile, or provider refresh
- failed apply should restore previous lab Podkop config if a previous valid backup exists
- if no previous valid profile exists, failed apply should leave the lab router in `profile_pending` or clean no-profile state
- failed apply may create or update a lab-only incident only
- no provider refresh should be triggered automatically
- rollback failure is a hard stop and requires manual lab-only investigation

Current rollback readiness:

- platform backup signal: available, recent successful backup count `1`
- router-local pre-apply backup: not yet created for this future profile apply
- rollback method: use `vpn-agent-apply` rollback behavior plus operator-provided read-only verification after command completion
- apply allowed now: no, profile source missing

## Proposed Apply Plan After Unblock

This is a plan only. It was not executed.

Step 1: Operator provides or approves a dedicated lab-only profile source.

Step 2: Create or select a lab-only VPN config without printing the raw URL.

- API path if manual static source is approved: `POST /api/vpn-configs/manual`
- required fields: lab-only title, protocol, raw connection URL supplied privately by operator
- required post-check: `connection_url_secret_id` present and only `connection_url_masked` visible
- do not use production provider refresh

Step 3: Create or select one lab-only internet channel.

- API path if needed: `POST /api/internet-channels`
- scope: lab client/site only
- label/code must clearly include lab-only wording
- no production provider credential linkage

Step 4: Bind the lab router to the lab channel.

- API path: `POST /api/routers/287f951d-dd0e-4de9-8d30-9871e9380164/bind-channel`
- payload target: lab channel id only
- expected result: one active primary binding for the lab router

Step 5: Assign the lab-only VPN config to the lab channel.

- API path: `POST /api/internet-channels/{lab_channel_id}/assign-vpn-config`
- payload: lab-only vpn_config_id only
- expected result: channel assigned profile equals lab profile id

Step 6: Run apply readiness and preflight checks.

- API path: `GET /api/routers/287f951d-dd0e-4de9-8d30-9871e9380164/apply-readiness`
- expected result may require initial-provision path because current no-profile state is not proxy-verified
- if current endpoint blocks initial apply due no prior `success_verified`, use a specifically reviewed initial provisioning command path, not production automation

Step 7: Queue exactly one lab router apply command only after all scope checks pass.

- preferred endpoint for already-bound current config: `POST /api/routers/287f951d-dd0e-4de9-8d30-9871e9380164/commands/apply-current-config`
- required confirmation: explicit lab-only approval
- target router id must equal lab router id only
- command type should be `apply_connection_url` or an explicitly reviewed `initial_provision_podkop_profile`
- no command should be queued for production router

Step 8: Let outbound polling execute the command.

- expected router polling state: command picked up by `vpn-agent`
- no inbound SSH required
- no WAN/firewall/network changes expected outside Podkop/sing-box profile config

Step 9: Verify result.

- command result: success
- Podkop package/init present
- Podkop running
- `sing-box` running
- listener `127.0.0.1:2080` present
- health_status: `success_verified`
- applied_config_version advanced only for lab router/profile
- lab queue cleared
- lab incidents reviewed
- production router remains `success_verified` with version `4`
- no secrets printed

## Success Criteria

- approved lab-only profile source exists
- command queued only for router `287f951d-dd0e-4de9-8d30-9871e9380164`
- agent picks up the command via outbound polling
- apply result is success
- Podkop package/init present and service running
- `sing-box` running
- listener `127.0.0.1:2080` present
- health_status is `success_verified`
- applied_config_version advances only for lab router/profile
- lab queue clears
- production queue remains zero
- production router remains `success_verified` on config version `4`
- no provider refresh/PATCH occurs
- no secrets or raw access URLs are printed

## Failure And Stop Criteria

- no approved lab-only profile source
- command target is not exactly the lab router id
- profile source uses production provider credentials
- production profile/config version is created
- production provider refresh/PATCH occurs
- raw URL, provider secret, router token, or app secret is printed
- listener is missing after `profile_assigned=yes`
- `sing_box_down` after `profile_assigned=yes`
- command becomes stale queued/running
- rollback fails
- production queue/incidents change unexpectedly
- production router health is no longer `success_verified`

## Exact Actions Prepared For Later

No executable apply command was prepared because the phase is blocked by missing lab-only profile source.

Prepared future action checklist:

- confirm approved lab-only profile source and scope
- create/select lab-only VPN config
- create/select lab-only internet channel
- bind lab router to lab channel
- assign lab-only VPN config to lab channel
- run apply-readiness and exact scope verification
- queue one apply command for lab router only after explicit approval
- verify outbound polling and `success_verified`
- verify production safety after command completion

## Validation

Completed for this report-only phase:

- sanitized backend metadata inspection: passed
- production safety readback: passed
- raw access URL retrieval: not performed
- provider credential retrieval: not performed
- apply queued: no
- `git diff --check`: passed
- changed-file secret scan: passed
- plaintext token/router-token scan: passed

## Recommendations

- Lab profile assignment/apply: NO-GO until an approved lab-only profile source is provided.
- Backend deploy: GO as a separate controlled phase later for `/api/router/install-result` and pending enrollment semantics, but not required to write this plan and not performed now.
- Production installer publish: NO-GO.
- Phase 5D: NO-GO.
- Next exact task: operator provides a dedicated lab-only profile source or approves creating a temporary lab-only static profile, then run the scope-isolated preflight again before any apply command is queued.
