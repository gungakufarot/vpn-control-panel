ALTER TABLE routers ADD COLUMN IF NOT EXISTS podkop_url_field TEXT;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS mixed_proxy_port INTEGER;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS sing_box_status TEXT;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS direct_ip INET;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS proxy_ip INET;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS last_healthcheck_status TEXT;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS last_healthcheck_at TIMESTAMPTZ;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS last_apply_status TEXT;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS last_apply_at TIMESTAMPTZ;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS last_backup_path TEXT;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS applied_config_version INTEGER;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS applied_vpn_config_id UUID REFERENCES vpn_configs(id) ON DELETE SET NULL;

UPDATE routers SET podkop_url_field = 'podkop.main.proxy_string' WHERE podkop_url_field IS NULL;
UPDATE routers SET mixed_proxy_port = 2080 WHERE mixed_proxy_port IS NULL;

ALTER TABLE commands ADD COLUMN IF NOT EXISTS config_version INTEGER;
ALTER TABLE commands ADD COLUMN IF NOT EXISTS backup_path TEXT;
ALTER TABLE commands ADD COLUMN IF NOT EXISTS result_status TEXT;
ALTER TABLE commands ADD COLUMN IF NOT EXISTS started_at TIMESTAMPTZ;

ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS synced_external_change BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS last_external_change_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_commands_router_status_created ON commands(router_id, status, created_at);
