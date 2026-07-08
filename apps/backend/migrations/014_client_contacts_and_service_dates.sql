ALTER TABLE clients ADD COLUMN IF NOT EXISTS service_start_date DATE;
ALTER TABLE clients ADD COLUMN IF NOT EXISTS service_end_date DATE;
ALTER TABLE clients ADD COLUMN IF NOT EXISTS service_indefinite BOOLEAN NOT NULL DEFAULT false;

CREATE TABLE IF NOT EXISTS client_contacts (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id UUID NOT NULL REFERENCES clients(id) ON DELETE CASCADE,
    label TEXT NOT NULL DEFAULT 'Связь',
    value TEXT NOT NULL,
    sort_order INTEGER NOT NULL DEFAULT 100,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_client_contacts_client_sort ON client_contacts(client_id, sort_order, created_at);

INSERT INTO client_contacts(client_id, label, value, sort_order)
SELECT id, 'Телефон', phone, 10 FROM clients
WHERE phone IS NOT NULL AND trim(phone) <> ''
AND NOT EXISTS (SELECT 1 FROM client_contacts cc WHERE cc.client_id = clients.id AND cc.label = 'Телефон' AND cc.value = clients.phone);

INSERT INTO client_contacts(client_id, label, value, sort_order)
SELECT id, 'Telegram', telegram, 20 FROM clients
WHERE telegram IS NOT NULL AND trim(telegram) <> ''
AND NOT EXISTS (SELECT 1 FROM client_contacts cc WHERE cc.client_id = clients.id AND cc.label = 'Telegram' AND cc.value = clients.telegram);
