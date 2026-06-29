ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS last_refreshed_at TIMESTAMPTZ;
ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS provider_refresh_status TEXT;
ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS provider_refresh_metadata JSONB NOT NULL DEFAULT '{}'::jsonb;

CREATE INDEX IF NOT EXISTS idx_vpn_configs_last_refreshed_at ON vpn_configs(last_refreshed_at);
