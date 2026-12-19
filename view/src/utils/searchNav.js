/** Next active result index, wrapping at both ends; -1 when there is nothing to pick. */
export function moveActive(active, delta, count) {
  if (!count) return -1;
  const current = Math.min(Math.max(active, 0), count - 1);
  return (current + delta + count) % count;
}
