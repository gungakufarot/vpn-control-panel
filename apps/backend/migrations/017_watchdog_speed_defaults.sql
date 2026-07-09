ALTER TABLE channel_automation_policies ALTER COLUMN fail_threshold_seconds SET DEFAULT 15;
ALTER TABLE channel_automation_policies ALTER COLUMN check_interval_seconds SET DEFAULT 5;
ALTER TABLE channel_automation_policies ALTER COLUMN cooldown_seconds SET DEFAULT 120;

UPDATE channel_automation_policies
SET fail_threshold_seconds = 15,
    check_interval_seconds = 5,
    cooldown_seconds = 120,
    updated_at = now()
WHERE fail_threshold_seconds >= 30
   OR check_interval_seconds >= 10
   OR cooldown_seconds >= 300;
