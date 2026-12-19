/**
 * Clock time of a finished drift scan, or the fact that one is still going.
 *
 * `finished_at` while stacks are still running is the last stack that
 * answered, not the end of the scan.
 */
export function driftScanState(run) {
  const running = Number.isFinite(run?.stacks_running) ? run.stacks_running : 0;
  if (running > 0) {
    return { phase: "running", at: run?.started_at || null, running };
  }
  if (run?.finished_at) {
    return { phase: "finished", at: run.finished_at, running: 0 };
  }
  return { phase: "unknown", at: null, running: 0 };
}
