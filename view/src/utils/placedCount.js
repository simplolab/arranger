/**
 * How many catalog places a kind is listed in.
 * A service counts once per environment in that environment's service list.
 * A stack counts once per tenant in that tenant's stack list.
 * Repeated names on one row count once. A missing list means the catalog
 * did not say, so the total stays unknown instead of becoming zero.
 */
export function placedCount(rows, key) {
  let total = 0;
  let known = false;
  for (const row of rows || []) {
    if (row?.is_active === false) continue;
    const names = row?.[key];
    if (!Array.isArray(names)) continue;
    known = true;
    total += new Set(names.filter(Boolean)).size;
  }
  return known ? total : null;
}

export function placedLine(count, noun) {
  const n = Number(count) || 0;
  const word = n === 1 ? noun.one : noun.many;
  return `${n.toLocaleString()} ${word}`;
}
