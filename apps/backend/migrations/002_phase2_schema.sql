CREATE EXTENSION IF NOT EXISTS pgcrypto;

CREATE TABLE IF NOT EXISTS system_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS secrets (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    secret_type TEXT NOT NULL,
    encrypted_value TEXT NOT NULL,
    masked_value TEXT NOT NULL,
    fingerprint TEXT NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS users (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    email TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    role TEXT NOT NULL DEFAULT 'admin',
    status TEXT NOT NULL DEFAULT 'active',
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS user_sessions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    token_hash TEXT NOT NULL UNIQUE,
    expires_at TIMESTAMPTZ NOT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE clients ADD COLUMN IF NOT EXISTS type TEXT NOT NULL DEFAULT 'unknown';
ALTER TABLE clients ADD COLUMN IF NOT EXISTS phone TEXT;
ALTER TABLE clients ADD COLUMN IF NOT EXISTS telegram TEXT;
ALTER TABLE clients ADD COLUMN IF NOT EXISTS email TEXT;

ALTER TABLE sites ADD COLUMN IF NOT EXISTS type TEXT NOT NULL DEFAULT 'other';
ALTER TABLE sites ADD COLUMN IF NOT EXISTS city TEXT;
ALTER TABLE sites ADD COLUMN IF NOT EXISTS address_note TEXT;
ALTER TABLE sites ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'active';

ALTER TABLE internet_channels ADD COLUMN IF NOT EXISTS client_id UUID REFERENCES clients(id) ON DELETE SET NULL;
ALTER TABLE internet_channels ADD COLUMN IF NOT EXISTS code TEXT;
ALTER TABLE internet_channels ADD COLUMN IF NOT EXISTS label TEXT;
ALTER TABLE internet_channels ADD COLUMN IF NOT EXISTS provider_name TEXT;
ALTER TABLE internet_channels ADD COLUMN IF NOT EXISTS wan_label TEXT;
ALTER TABLE internet_channels ADD COLUMN IF NOT EXISTS current_external_ip INET;
ALTER TABLE internet_channels ADD COLUMN IF NOT EXISTS current_asn TEXT;
ALTER TABLE internet_channels ADD COLUMN IF NOT EXISTS current_geo TEXT;
ALTER TABLE internet_channels ADD COLUMN IF NOT EXISTS auto_rotation_enabled BOOLEAN NOT NULL DEFAULT false;
ALTER TABLE internet_channels ADD COLUMN IF NOT EXISTS fail_threshold_seconds INTEGER NOT NULL DEFAULT 30;
ALTER TABLE internet_channels ADD COLUMN IF NOT EXISTS cooldown_seconds INTEGER NOT NULL DEFAULT 120;
ALTER TABLE internet_channels ADD COLUMN IF NOT EXISTS assigned_vpn_config_id UUID;
ALTER TABLE internet_channels ADD COLUMN IF NOT EXISTS last_seen_at TIMESTAMPTZ;

UPDATE internet_channels SET provider_name = provider WHERE provider_name IS NULL AND provider IS NOT NULL;
UPDATE internet_channels SET code = lower(regexp_replace(coalesce(name, provider_name, 'wan') || '-' || substring(id::text from 1 for 8), '[^a-zA-Z0-9-]+', '-', 'g')) WHERE code IS NULL;
UPDATE internet_channels SET label = coalesce(name, provider_name, code) WHERE label IS NULL;

CREATE TABLE IF NOT EXISTS internet_channel_ip_history (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    internet_channel_id UUID NOT NULL REFERENCES internet_channels(id) ON DELETE CASCADE,
    external_ip INET NOT NULL,
    asn TEXT,
    geo TEXT,
    first_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    last_seen_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    seen_by_router_id UUID,
    source TEXT
);

ALTER TABLE routers ADD COLUMN IF NOT EXISTS client_id UUID REFERENCES clients(id) ON DELETE SET NULL;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS name TEXT;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS board TEXT;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS architecture TEXT;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS kernel_version TEXT;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS agent_version TEXT;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS agent_token_hash TEXT;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'new';
ALTER TABLE routers ADD COLUMN IF NOT EXISTS current_external_ip INET;
ALTER TABLE routers ADD COLUMN IF NOT EXISTS current_wan_interface TEXT;
UPDATE routers SET name = hostname WHERE name IS NULL AND hostname IS NOT NULL;
UPDATE routers SET current_external_ip = external_ip WHERE current_external_ip IS NULL AND external_ip IS NOT NULL;

ALTER TABLE router_channel_bindings ADD COLUMN IF NOT EXISTS wan_interface TEXT;
ALTER TABLE router_channel_bindings ADD COLUMN IF NOT EXISTS is_primary BOOLEAN NOT NULL DEFAULT true;
ALTER TABLE router_channel_bindings ADD COLUMN IF NOT EXISTS priority INTEGER NOT NULL DEFAULT 100;
ALTER TABLE router_channel_bindings ADD COLUMN IF NOT EXISTS status TEXT NOT NULL DEFAULT 'active';
ALTER TABLE router_channel_bindings ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT now();

ALTER TABLE stealthsurf_accounts ADD COLUMN IF NOT EXISTS label TEXT;
ALTER TABLE stealthsurf_accounts ADD COLUMN IF NOT EXISTS owner_type TEXT NOT NULL DEFAULT 'my_account';
ALTER TABLE stealthsurf_accounts ADD COLUMN IF NOT EXISTS owner_client_id UUID REFERENCES clients(id) ON DELETE SET NULL;
ALTER TABLE stealthsurf_accounts ADD COLUMN IF NOT EXISTS api_base_url TEXT NOT NULL DEFAULT 'https://api.stealthsurf.net';
ALTER TABLE stealthsurf_accounts ADD COLUMN IF NOT EXISTS api_key_secret_id UUID REFERENCES secrets(id) ON DELETE SET NULL;
ALTER TABLE stealthsurf_accounts ADD COLUMN IF NOT EXISTS api_status TEXT NOT NULL DEFAULT 'unknown';
ALTER TABLE stealthsurf_accounts ADD COLUMN IF NOT EXISTS last_sync_at TIMESTAMPTZ;
ALTER TABLE stealthsurf_accounts ADD COLUMN IF NOT EXISTS renewal_responsible TEXT NOT NULL DEFAULT 'me';
ALTER TABLE stealthsurf_accounts ADD COLUMN IF NOT EXISTS payment_flow TEXT NOT NULL DEFAULT 'client_pays_me';
ALTER TABLE stealthsurf_accounts ADD COLUMN IF NOT EXISTS notes TEXT;
UPDATE stealthsurf_accounts SET label = title WHERE label IS NULL;

CREATE TABLE IF NOT EXISTS stealthsurf_locations (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    stealthsurf_location_id TEXT NOT NULL UNIQUE,
    code TEXT,
    title TEXT,
    caption TEXT,
    ping_ip TEXT,
    is_active BOOLEAN,
    raw_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    last_synced_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS stealthsurf_config_id TEXT;
ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS source_type TEXT NOT NULL DEFAULT 'manual_link';
ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS assigned_internet_channel_id UUID;
ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS title TEXT;
ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS is_online BOOLEAN;
ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS auto_renewal BOOLEAN;
ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS connection_url_secret_id UUID REFERENCES secrets(id) ON DELETE SET NULL;
ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS connection_url_masked TEXT;
ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS config_version INTEGER NOT NULL DEFAULT 1;
ALTER TABLE vpn_configs ADD COLUMN IF NOT EXISTS last_synced_at TIMESTAMPTZ;
UPDATE vpn_configs SET stealthsurf_config_id = external_config_id WHERE stealthsurf_config_id IS NULL AND external_config_id IS NOT NULL;
UPDATE vpn_configs SET title = coalesce(protocol, 'VPN Config') || ' ' || substring(id::text from 1 for 8) WHERE title IS NULL;

CREATE UNIQUE INDEX IF NOT EXISTS idx_vpn_configs_account_config ON vpn_configs(stealthsurf_account_id, stealthsurf_config_id);

CREATE TABLE IF NOT EXISTS enrollment_tokens (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    token_hash TEXT NOT NULL UNIQUE,
    client_id UUID REFERENCES clients(id) ON DELETE SET NULL,
    site_id UUID REFERENCES sites(id) ON DELETE SET NULL,
    internet_channel_id UUID REFERENCES internet_channels(id) ON DELETE SET NULL,
    router_id UUID REFERENCES routers(id) ON DELETE SET NULL,
    status TEXT NOT NULL DEFAULT 'active',
    expires_at TIMESTAMPTZ NOT NULL,
    used_at TIMESTAMPTZ,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    created_by TEXT,
    notes TEXT
);

ALTER TABLE commands ADD COLUMN IF NOT EXISTS internet_channel_id UUID REFERENCES internet_channels(id) ON DELETE SET NULL;
ALTER TABLE commands ADD COLUMN IF NOT EXISTS payload_json JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE commands ADD COLUMN IF NOT EXISTS picked_up_at TIMESTAMPTZ;
ALTER TABLE commands ADD COLUMN IF NOT EXISTS finished_at TIMESTAMPTZ;
ALTER TABLE commands ADD COLUMN IF NOT EXISTS error_message TEXT;

ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS metadata_json JSONB NOT NULL DEFAULT '{}'::jsonb;
ALTER TABLE audit_logs ADD COLUMN IF NOT EXISTS ip_address INET;

ALTER TABLE backups ADD COLUMN IF NOT EXISTS backup_type TEXT DEFAULT 'full';
ALTER TABLE backups ADD COLUMN IF NOT EXISTS destination TEXT;
ALTER TABLE backups ADD COLUMN IF NOT EXISTS file_name TEXT;
ALTER TABLE backups ADD COLUMN IF NOT EXISTS started_at TIMESTAMPTZ;
ALTER TABLE backups ADD COLUMN IF NOT EXISTS finished_at TIMESTAMPTZ;
ALTER TABLE backups ADD COLUMN IF NOT EXISTS error_message TEXT;
ALTER TABLE backups ADD COLUMN IF NOT EXISTS restore_test_status TEXT;
ALTER TABLE backups ADD COLUMN IF NOT EXISTS restore_test_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_enrollment_tokens_status ON enrollment_tokens(status, expires_at);
CREATE INDEX IF NOT EXISTS idx_user_sessions_token_hash ON user_sessions(token_hash);
CREATE INDEX IF NOT EXISTS idx_secrets_type ON secrets(secret_type);
CREATE INDEX IF NOT EXISTS idx_internet_channel_ip_history_channel ON internet_channel_ip_history(internet_channel_id, last_seen_at);
