/**
 * The answer of `GET /api/v1/k8s-states`: every stand's cluster snapshot in one
 * request, `{ environments: { name: snapshot }, errors: { name: reason } }`.
 */

function plainObject(value) {
  return value && typeof value === "object" && !Array.isArray(value) ? value : {};
}

/** Stands the answer speaks about: the ones that were read and the ones that failed. */
export function bulkSnapshotNames(body) {
  const names = new Set([
    ...Object.keys(plainObject(body?.environments)),
    ...Object.keys(plainObject(body?.errors)),
  ]);
  return [...names].sort();
}

/**
 * Fold a bulk answer into the per-stand maps. Only the stands in `targets` are
 * written, and a stand for which `skip(name)` is true (its own read is in
 * flight, so it is newer than this answer) keeps what it has.
 * Returns new maps; the arguments are not changed.
 */
export function mergeBulkSnapshots({ indexes, errors }, body, targets, skip = () => false) {
  const snapshots = plainObject(body?.environments);
  const failures = plainObject(body?.errors);
  const nextIndexes = { ...indexes };
  const nextErrors = { ...errors };
  for (const name of targets) {
    if (skip(name)) continue;
    if (Object.prototype.hasOwnProperty.call(snapshots, name)) {
      nextIndexes[name] = snapshots[name];
      nextErrors[name] = null;
    } else if (Object.prototype.hasOwnProperty.call(failures, name)) {
      nextIndexes[name] = null;
      nextErrors[name] = String(failures[name]);
    }
  }
  return { indexes: nextIndexes, errors: nextErrors };
}
