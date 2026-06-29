ALTER TABLE incidents ADD COLUMN IF NOT EXISTS incident_type TEXT NOT NULL DEFAULT 'link_health';
ALTER TABLE incidents ADD COLUMN IF NOT EXISTS updated_at TIMESTAMPTZ NOT NULL DEFAULT now();
ALTER TABLE incidents ADD COLUMN IF NOT EXISTS acknowledged_at TIMESTAMPTZ;
ALTER TABLE incidents ADD COLUMN IF NOT EXISTS ignored_at TIMESTAMPTZ;

UPDATE incidents SET updated_at = created_at WHERE updated_at IS NULL;

CREATE INDEX IF NOT EXISTS idx_incidents_router_status ON incidents(router_id, status);
