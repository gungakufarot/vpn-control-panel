ALTER TABLE commands ADD COLUMN IF NOT EXISTS deleted_at TIMESTAMPTZ;

CREATE INDEX IF NOT EXISTS idx_commands_deleted_status_created ON commands(deleted_at, status, created_at);
