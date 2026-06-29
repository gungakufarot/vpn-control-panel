ALTER TABLE channel_automation_policies ADD COLUMN IF NOT EXISTS global_automation_enabled BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE channel_automation_policies ADD COLUMN IF NOT EXISTS kill_switch_enabled BOOLEAN NOT NULL DEFAULT true;
ALTER TABLE channel_automation_policies ADD COLUMN IF NOT EXISTS allowed_client_ids UUID[] NOT NULL DEFAULT '{}'::uuid[];
ALTER TABLE channel_automation_policies ADD COLUMN IF NOT EXISTS allowed_site_ids UUID[] NOT NULL DEFAULT '{}'::uuid[];
ALTER TABLE channel_automation_policies ADD COLUMN IF NOT EXISTS allowed_router_ids UUID[] NOT NULL DEFAULT '{}'::uuid[];
ALTER TABLE channel_automation_policies ADD COLUMN IF NOT EXISTS allowed_channel_ids UUID[] NOT NULL DEFAULT '{}'::uuid[];
ALTER TABLE channel_automation_policies ADD COLUMN IF NOT EXISTS allowed_profile_ids UUID[] NOT NULL DEFAULT '{}'::uuid[];
ALTER TABLE channel_automation_policies ADD COLUMN IF NOT EXISTS active_enabled_at TIMESTAMPTZ;
ALTER TABLE channel_automation_policies ADD COLUMN IF NOT EXISTS last_active_action_id UUID;
ALTER TABLE channel_automation_policies ADD COLUMN IF NOT EXISTS last_active_state TEXT;
ALTER TABLE channel_automation_policies ADD COLUMN IF NOT EXISTS last_provider_refresh_result JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE channel_automation_policies ADD COLUMN IF NOT EXISTS last_push_result JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE channel_automation_policies ADD COLUMN IF NOT EXISTS last_rollback_result JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE TABLE IF NOT EXISTS automation_actions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id UUID REFERENCES incidents(id) ON DELETE SET NULL,
    router_id UUID REFERENCES routers(id) ON DELETE SET NULL,
    internet_channel_id UUID REFERENCES internet_channels(id) ON DELETE SET NULL,
    vpn_config_id UUID REFERENCES vpn_configs(id) ON DELETE SET NULL,
    policy_id UUID REFERENCES channel_automation_policies(id) ON DELETE SET NULL,
    action_type TEXT NOT NULL DEFAULT 'active_auto_refresh',
    state TEXT NOT NULL DEFAULT 'observed_failure',
    previous_state TEXT,
    state_history JSONB NOT NULL DEFAULT '[]'::jsonb,
    eligibility_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    provider_result_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    push_result_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    rollback_result_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    dry_run BOOLEAN NOT NULL DEFAULT false,
    is_simulation BOOLEAN NOT NULL DEFAULT false,
    actual_refresh_executed BOOLEAN NOT NULL DEFAULT false,
    actual_push_executed BOOLEAN NOT NULL DEFAULT false,
    refresh_started_at TIMESTAMPTZ,
    refresh_finished_at TIMESTAMPTZ,
    push_command_id UUID,
    push_started_at TIMESTAMPTZ,
    push_finished_at TIMESTAMPTZ,
    finished_at TIMESTAMPTZ,
    error_message TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS automation_locks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scope_key TEXT NOT NULL UNIQUE,
    router_id UUID REFERENCES routers(id) ON DELETE CASCADE,
    internet_channel_id UUID REFERENCES internet_channels(id) ON DELETE CASCADE,
    vpn_config_id UUID REFERENCES vpn_configs(id) ON DELETE CASCADE,
    action_id UUID REFERENCES automation_actions(id) ON DELETE SET NULL,
    owner TEXT NOT NULL DEFAULT 'watchdog',
    acquired_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    expires_at TIMESTAMPTZ NOT NULL,
    released_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS automation_counter_resets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    scope_key TEXT NOT NULL,
    router_id UUID REFERENCES routers(id) ON DELETE CASCADE,
    internet_channel_id UUID REFERENCES internet_channels(id) ON DELETE CASCADE,
    vpn_config_id UUID REFERENCES vpn_configs(id) ON DELETE CASCADE,
    reset_after TIMESTAMPTZ NOT NULL DEFAULT now(),
    reason TEXT,
    created_by TEXT,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE automation_decisions ADD COLUMN IF NOT EXISTS decision_mode TEXT NOT NULL DEFAULT 'dry_run';
ALTER TABLE automation_decisions ADD COLUMN IF NOT EXISTS scope_key TEXT;
ALTER TABLE automation_decisions ADD COLUMN IF NOT EXISTS active_action_id UUID REFERENCES automation_actions(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_automation_actions_scope_created ON automation_actions(router_id, internet_channel_id, vpn_config_id, created_at);
CREATE INDEX IF NOT EXISTS idx_automation_actions_state ON automation_actions(state, created_at);
CREATE INDEX IF NOT EXISTS idx_automation_locks_scope ON automation_locks(scope_key, expires_at, released_at);
CREATE INDEX IF NOT EXISTS idx_automation_counter_resets_scope ON automation_counter_resets(scope_key, reset_after);
CREATE INDEX IF NOT EXISTS idx_automation_decisions_mode_scope ON automation_decisions(decision_mode, scope_key, created_at);
