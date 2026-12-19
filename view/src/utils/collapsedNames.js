/**
 * Findings lists remember which rows were folded, not which are open: a row
 * nobody touched is open. These two answer for a whole list at once.
 */

/** Whether any of `names` is still open, given the set of folded names. */
export function anyOpen(collapsed, names) {
  return (Array.isArray(names) ? names : []).some((name) => !collapsed.has(name));
}

/** The folded set after Collapse all: what was folded, plus every name of the list. */
export function collapseAllNames(collapsed, names) {
  return new Set([...collapsed, ...(Array.isArray(names) ? names : [])]);
}
