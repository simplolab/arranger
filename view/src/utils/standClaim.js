/** Labels `inv stand.up` / the reaper write; shown as one line, never as raw chips. */
export const CLAIM_LABELS = new Set(["taken_at", "taken_by", "pool_available"]);

const REAPER = /^stand-reaper(-|$)/;

/** Who took the stand, for a person: the reaper is the `stand.reap` task, not a user. */
export function takenByText(takenBy) {
  if (takenBy && REAPER.test(takenBy)) return "reaped by stand.reap";
  return `taken by ${takenBy || "—"}`;
}

/**
 * `Owner · since 3h ago`, or `reaped by stand.reap · since 3h ago`; null when the
 * stand carries no claim. `relative` turns the ISO stamp into words.
 */
export function claimLine({ labels, owner, relative }) {
  const takenAt = labels?.taken_at;
  if (!takenAt) return null;
  const reaped = REAPER.test(labels.taken_by || "");
  return `${reaped ? takenByText(labels.taken_by) : owner} · since ${relative(takenAt)}`;
}
