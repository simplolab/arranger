-- Nullable on purpose: syncs recorded before this column existed must stay
-- distinguishable from a genuine zero when plotted as a time series.
ALTER TABLE arranger_metadata.catalog_syncs
    ADD COLUMN IF NOT EXISTS kubernetes_cluster_count INTEGER;
