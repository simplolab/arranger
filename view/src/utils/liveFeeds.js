/** How often feeds no visible page is showing still refresh, for the sidebar. */
export const SLOW_REFRESH_MS = 5 * 60 * 1000;

/** The open operations journal re-reads this often, ahead of the shared page interval. */
export const JOURNAL_REFRESH_MS = 10 * 1000;

/**
 * Whether a poll tick should re-read the statistics. They are heavy for the
 * API and move slowly, so they wait for the slow round; the Refresh button and
 * a first load (`loadedAt` 0) do not.
 */
export function statsPollDue({ loadedAt = 0, now = Date.now(), force = false } = {}) {
  return force || now - loadedAt >= SLOW_REFRESH_MS;
}

/**
 * How long until the next poll. The operations journal is 10 seconds, or the
 * shared interval when that is already shorter. Every other page uses the
 * shared interval.
 */
export function refreshIntervalMs(page, refreshSeconds) {
  const shared = refreshSeconds * 1000;
  return page === "operations" ? Math.min(JOURNAL_REFRESH_MS, shared) : shared;
}

/**
 * Which shared feeds one poll tick re-reads besides the catalog sync and the
 * environment list, which the header and the sidebar show on every page.
 *
 * A feed is asked for every tick only on the page that shows it. The stack
 * page shows the nightly scan and the stack list, so those two refresh with
 * it. Elsewhere it
 * waits for the slow round: the drift scan runs nightly, and the sidebar's
 * still-failing marks, stack list, and which stands have services can lag a
 * few minutes. The tiles' counts appear on the environments page alone, so no
 * slow round reads them.
 */
export function liveFeeds(page, { force = false, slowDue = false, stacksRunning = false } = {}) {
  const round = force || slowDue;
  const findings = page === "findings";
  return {
    pulse: force || page === "operations",
    drift: round || findings || page === "stack" || page === "tenant-stacks",
    stacks: round || findings || page === "stack" || page === "tenant-stacks" || stacksRunning,
    redServices: round || findings || page === "environment",
    redTests: round || findings,
    snapshots: round,
  };
}
