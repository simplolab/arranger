/**
 * Whether a stand's snapshot has anything deployed besides `namespace`.
 *
 * `known` is false when this stand has no index at all. `services` null with
 * `missing` false is a read that failed, so the stand stays listed. A job counts.
 * A namespace by itself does not.
 */
export function standIsOccupied({ known, services, missing = false }) {
  if (!known || missing) return false;
  if (!services) return true;
  return services.some((row) => {
    const name = row?.service;
    return Boolean(name) && name !== "namespace";
  });
}
