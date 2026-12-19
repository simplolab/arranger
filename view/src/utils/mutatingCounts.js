export function isReadOnlyAction(action) {
  return ["diff", "generate", "check", "synth", "init", "validate"].includes(action);
}

/** Series excluded from infrastructure changes in Statistics. */
export const READ_ONLY_SERIES = new Set([
  "deployment.diff",
  "deployment.generate",
  "terraform.diff",
  "terraform.synth",
  "terraform.init",
  "terraform.validate",
]);

/**
 * The four finish counts. A tile and the list it opens are the same request:
 * this table is the only place the cut is spelled, so the number cannot drift
 * from the list behind it.
 */
export const FINISH_CUTS = {
  succeededMutating: { status: "succeeded", scope: "mutating" },
  succeededReadOnly: { status: "succeeded", scope: "diff" },
  failedMutating: { status: "failed", scope: "mutating" },
  failedReadOnly: { status: "failed", scope: "diff" },
};

/** Operations query of one cut in a window: the tile's link and its count. */
export function finishCutQuery(cut, days, extra = {}) {
  const spec = FINISH_CUTS[cut];
  if (!spec) throw new Error(`unknown finish cut: ${cut}`);
  return { ...spec, days: String(days), ...extra };
}

/** Successful and failed read-only operations in a Statistics outcome list. */
export function readOnlyFinishCounts(rows) {
  const counts = { succeeded: 0, failed: 0 };
  for (const row of rows || []) {
    if (!READ_ONLY_SERIES.has(row?.series)) continue;
    const operations = row.operations || 0;
    if (row.outcome === "succeeded") counts.succeeded += operations;
    else if (row.outcome === "read_only_failed") counts.failed += operations;
  }
  return counts;
}

/**
 * Outcome rows of mutating work. The API names every failed run that is not a
 * change, a build or a manual task `read_only_failed`, tests included; only a
 * diff, synth or generate is read-only here, the same cut as the operations feed.
 */
export function mutatingOutcomeRows(rows) {
  return (rows || [])
    .filter((row) => !READ_ONLY_SERIES.has(row?.series))
    .map((row) => {
      if (row.outcome !== "read_only_failed") return row;
      const outcome = String(row.series).startsWith("test") ? "test_failed" : "other_failed";
      return { ...row, outcome };
    });
}
