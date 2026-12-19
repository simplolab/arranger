/**
 * When a stand was last touched, for the vacant badge.
 *
 * A touch is the last k8s apply or delete, or the claim `stand.up` writes into
 * the labels as `taken_at` — whichever is newer. The claim is what keeps two
 * `--take-vacant` a minute apart from landing on one stand, so the badge has
 * to honour it or it would show vacant what the CLI has just handed out. A
 * journal newer than the claim means the claim was acted on and the journal
 * is the clock again. With neither, the first catalog sighting.
 *
 * Returns epoch milliseconds, or `null` when there is nothing to count from.
 */
export function vacantClock(env) {
  const candidates = [env?.last_mutating_operation?.occurred_at, env?.labels?.taken_at]
    .map((value) => (typeof value === "string" ? Date.parse(value) : NaN))
    .filter(Number.isFinite);
  if (candidates.length) return Math.max(...candidates);
  const seen = Date.parse(env?.first_seen_at);
  return Number.isFinite(seen) ? seen : null;
}
