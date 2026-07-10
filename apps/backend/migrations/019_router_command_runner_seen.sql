ALTER TABLE routers ADD COLUMN IF NOT EXISTS command_runner_last_seen_at TIMESTAMPTZ;
