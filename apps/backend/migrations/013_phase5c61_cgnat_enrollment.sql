ALTER TABLE enrollment_tokens ADD COLUMN IF NOT EXISTS router_name TEXT;
ALTER TABLE enrollment_tokens ADD COLUMN IF NOT EXISTS max_uses INTEGER NOT NULL DEFAULT 1;
ALTER TABLE enrollment_tokens ADD COLUMN IF NOT EXISTS used_count INTEGER NOT NULL DEFAULT 0;

UPDATE enrollment_tokens SET max_uses = 1 WHERE max_uses IS NULL;
UPDATE enrollment_tokens SET used_count = 0 WHERE used_count IS NULL;

CREATE INDEX IF NOT EXISTS idx_enrollment_tokens_one_time_status
    ON enrollment_tokens(status, expires_at, used_count, max_uses);
