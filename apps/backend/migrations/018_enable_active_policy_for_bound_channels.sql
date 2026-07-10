INSERT INTO channel_automation_policies(
    internet_channel_id,
    enabled,
    mode,
    fail_threshold_seconds,
    check_interval_seconds,
    cooldown_seconds,
    max_attempts_per_window,
    attempt_window_seconds,
    min_devices_down,
    auto_refresh_allowed,
    auto_push_allowed,
    dry_run_only,
    global_automation_enabled,
    kill_switch_enabled,
    allowed_client_ids,
    allowed_site_ids,
    allowed_router_ids,
    allowed_channel_ids,
    allowed_profile_ids,
    active_enabled_at
)
SELECT
    ic.id,
    true,
    'active',
    15,
    5,
    120,
    3,
    900,
    1,
    true,
    true,
    false,
    true,
    false,
    CASE WHEN ic.client_id IS NULL THEN '{}'::uuid[] ELSE ARRAY[ic.client_id]::uuid[] END,
    CASE WHEN ic.site_id IS NULL THEN '{}'::uuid[] ELSE ARRAY[ic.site_id]::uuid[] END,
    array_agg(DISTINCT r.id)::uuid[],
    ARRAY[ic.id]::uuid[],
    ARRAY[ic.assigned_vpn_config_id]::uuid[],
    now()
FROM internet_channels ic
JOIN vpn_configs vc ON vc.id = ic.assigned_vpn_config_id AND coalesce(vc.status, 'assigned') <> 'disabled'
JOIN router_channel_bindings rcb ON rcb.internet_channel_id = ic.id AND rcb.status = 'active'
JOIN routers r ON r.id = rcb.router_id AND coalesce(r.status, 'active') NOT IN ('disabled', 'blocked')
WHERE coalesce(ic.status, 'active') <> 'disabled'
  AND ic.assigned_vpn_config_id IS NOT NULL
GROUP BY ic.id
ON CONFLICT (internet_channel_id) DO UPDATE
SET enabled = true,
    mode = 'active',
    fail_threshold_seconds = 15,
    check_interval_seconds = 5,
    cooldown_seconds = 120,
    max_attempts_per_window = 3,
    attempt_window_seconds = 900,
    min_devices_down = 1,
    auto_refresh_allowed = true,
    auto_push_allowed = true,
    dry_run_only = false,
    global_automation_enabled = true,
    kill_switch_enabled = false,
    allowed_client_ids = excluded.allowed_client_ids,
    allowed_site_ids = excluded.allowed_site_ids,
    allowed_router_ids = excluded.allowed_router_ids,
    allowed_channel_ids = excluded.allowed_channel_ids,
    allowed_profile_ids = excluded.allowed_profile_ids,
    active_enabled_at = coalesce(channel_automation_policies.active_enabled_at, now()),
    updated_at = now()
WHERE channel_automation_policies.enabled = false
   OR channel_automation_policies.mode <> 'active'
   OR channel_automation_policies.auto_refresh_allowed = false
   OR channel_automation_policies.auto_push_allowed = false
   OR channel_automation_policies.dry_run_only = true
   OR channel_automation_policies.global_automation_enabled = false
   OR channel_automation_policies.kill_switch_enabled = true;
