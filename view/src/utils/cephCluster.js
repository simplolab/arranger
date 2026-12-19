const SKY = "bg-sky-50 text-sky-800";
const EMERALD = "bg-emerald-50 text-emerald-800";

export function monitorLabel(monitor) {
  const first = String(monitor || "").split(",")[0];
  const parts = first.split(":");
  if (parts.length < 3 || !parts[1]) return String(monitor || "");
  return `${parts[1]}:${parts[2].split("/")[0]}`;
}

export function clusterPills(cluster) {
  const pills = [];
  for (const pool of cluster?.rbd_pools || []) {
    pills.push({ key: `rbd:${pool}`, label: `rbd ${pool}`, tone: SKY });
  }
  if (cluster?.rbd_pool_template) {
    pills.push({
      key: "rbd-template",
      label: `rbd ${cluster.rbd_pool_template}`,
      tone: SKY,
    });
  }
  for (const fs of cluster?.cephfs_filesystems || []) {
    pills.push({ key: `fs:${fs}`, label: `cephfs ${fs}`, tone: EMERALD });
  }
  return pills;
}

export function cephS3(cluster) {
  const endpoint = cluster?.rgw_endpoint || "";
  const href = cluster?.rgw_browse_url || "";
  if (!endpoint && !href) return null;
  return { endpoint, href };
}
