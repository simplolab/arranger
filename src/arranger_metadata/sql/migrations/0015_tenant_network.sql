-- Addresses and cluster size copied from arranger config at catalog sync.
-- View-API only reads this. Absent on a tenant that has no subnet of its own.
ALTER TABLE arranger_metadata.tenants
    ADD COLUMN IF NOT EXISTS network JSONB;
