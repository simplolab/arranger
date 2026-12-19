-- Versions pinned in the arranger repo at this sync: image build args and
-- Terraform provider bindings, plus a stack id when that stack overrides
-- required_providers.<name>.version. One object per sync, not per service.
ALTER TABLE arranger_metadata.catalog_syncs
    ADD COLUMN IF NOT EXISTS toolchain JSONB;
