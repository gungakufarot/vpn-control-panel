ALTER TABLE routers ADD COLUMN IF NOT EXISTS current_external_ip INET;
UPDATE routers SET current_external_ip = external_ip WHERE current_external_ip IS NULL AND external_ip IS NOT NULL;
