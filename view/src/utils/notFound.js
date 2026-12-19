/**
 * Whether a page's subject exists. `found` wins over `ready`: a name the
 * data already knows never flips to "not found" while a refresh runs.
 */
export function presence({ ready, found }) {
  if (found) return "found";
  return ready ? "missing" : "loading";
}
