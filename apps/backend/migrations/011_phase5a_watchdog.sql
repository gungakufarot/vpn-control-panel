CREATE TABLE IF NOT EXISTS channel_automation_policies (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    internet_channel_id UUID NOT NULL UNIQUE REFERENCES internet_channels(id) ON DELETE CASCADE,
    enabled BOOLEAN NOT NULL DEFAULT false,
    mode TEXT NOT NULL DEFAULT 'dry_run',
    fail_threshold_seconds INTEGER NOT NULL DEFAULT 30,
    check_interval_seconds INTEGER NOT NULL DEFAULT 10,
    cooldown_seconds INTEGER NOT NULL DEFAULT 300,
    max_attempts_per_window INTEGER NOT NULL DEFAULT 3,
    attempt_window_seconds INTEGER NOT NULL DEFAULT 900,
    min_devices_down INTEGER NOT NULL DEFAULT 1,
    auto_refresh_allowed BOOLEAN NOT NULL DEFAULT false,
    auto_push_allowed BOOLEAN NOT NULL DEFAULT false,
    dry_run_only BOOLEAN NOT NULL DEFAULT true,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE routers ADD COLUMN IF NOT EXISTS watchdog_status TEXT NOT NULL DEFAULT 'disabled';
ALTER TABLE routers ADD COLUMN IF NOT EXISTS watchdog_last_check_at TIMESTAMPTZ;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS watchdog_consecutive_failures INTEGER NOT NULL DEFAULT 0;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS watchdog_last_health_status TEXT;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS watchdog_failed_seconds INTEGER NOT NULL DEFAULT 0;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS watchdog_last_incident_id UUID REFERENCES incidents(id) ON DELETE SET NULL;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS watchdog_last_decision JSONB NOT NULL DEFAULT '{}'::jsonb;

ALTER TABLE incidents ADD COLUMN IF NOT EXISTS occurrence_count INTEGER NOT NULL DEFAULT 1;
ALTER TABLE incidents ADD COLUMN IF NOT EXISTS last_seen_at TIMESTAMPTZ;
ALTER TABLE incidents ADD COLUMN IF NOT EXISTS failed_seconds INTEGER NOT NULL DEFAULT 0;
ALTER TABLE incidents ADD COLUMN IF NOT EXISTS dry_run_decision JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE incidents ADD COLUMN IF NOT EXISTS last_event_json JSONB NOT NULL DEFAULT '{}'::jsonb;

UPDATE incidents SET last_seen_at = coalesce(last_seen_at, updated_at, created_at) WHERE last_seen_at IS NULL;

CREATE TABLE IF NOT EXISTS automation_decisions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id UUID REFERENCES incidents(id) ON DELETE SET NULL,
    router_id UUID REFERENCES routers(id) ON DELETE SET NULL,
    internet_channel_id UUID REFERENCES internet_channels(id) ON DELETE SET NULL,
    vpn_config_id UUID REFERENCES vpn_configs(id) ON DELETE SET NULL,
    decision_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    would_refresh BOOLEAN NOT NULL DEFAULT false,
    blocked_by_policy BOOLEAN NOT NULL DEFAULT false,
    cooldown_active BOOLEAN NOT NULL DEFAULT false,
    attempt_limit_active BOOLEAN NOT NULL DEFAULT false,
    actual_refresh_executed BOOLEAN NOT NULL DEFAULT false,
    actual_push_executed BOOLEAN NOT NULL DEFAULT false,
    reason TEXT,
    source TEXT NOT NULL DEFAULT 'watchdog',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_channel_automation_policies_channel ON channel_automation_policies(internet_channel_id);
CREATE INDEX IF NOT EXISTS idx_incidents_dedup_phase5a ON incidents(internet_channel_id, router_id, incident_type, status);
CREATE INDEX IF NOT EXISTS idx_automation_decisions_channel_created ON automation_decisions(internet_channel_id, created_at);
