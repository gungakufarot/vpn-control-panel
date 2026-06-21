DROP INDEX IF EXISTS idx_vpn_configs_account_config;
CREATE UNIQUE INDEX idx_vpn_configs_account_config ON vpn_configs(stealthsurf_account_id, stealthsurf_config_id);
