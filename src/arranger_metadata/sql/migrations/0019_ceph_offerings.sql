-- What CEPH_CLUSTERS_INVENTORY says beyond a fixed pool list.
-- rbd_pool_template is a pattern such as kube-{tenant}. rgw_* is the object
-- gateway. NULL when that cluster does not declare it.
ALTER TABLE arranger_metadata.ceph_clusters
    ADD COLUMN IF NOT EXISTS rbd_pool_template TEXT;

-- statement
ALTER TABLE arranger_metadata.ceph_clusters
    ADD COLUMN IF NOT EXISTS rgw_endpoint TEXT;

-- statement
ALTER TABLE arranger_metadata.ceph_clusters
    ADD COLUMN IF NOT EXISTS rgw_browse_url TEXT;
