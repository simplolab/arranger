/**
 * Finished k8s applies and deletes, read off the activity days the page
 * already has. Failed runs count; a diff or a generate does not.
 */
export function k8sMutations(days) {
  if (!Array.isArray(days)) return null;
  let apply = 0;
  let remove = 0;
  const perDay = days.map((entry) => {
    const applies = entry?.series?.["deployment.apply"]?.operations || 0;
    const deletes = entry?.series?.["deployment.delete"]?.operations || 0;
    apply += applies;
    remove += deletes;
    return { day: entry.day, operations: applies + deletes };
  });
  return { operations: apply + remove, apply, delete: remove, days: perDay };
}
