/** A synthetic completion record supplied for Jira tasks without operation history. */
export function isTaskCompletionMarker(operation) {
  return operation?.payload?.historical_task === true;
}

/** Actual manual attempts; completion markers are task metadata, not operations. */
export function realTaskOperations(operations) {
  return operations.filter((operation) => !isTaskCompletionMarker(operation));
}

export function taskCompletionMarker(operations) {
  return operations.find(isTaskCompletionMarker) || null;
}

export function taskActionDigest(operations) {
  const counts = new Map();
  for (const operation of realTaskOperations(operations)) {
    const action = operation.payload?.action || "manual";
    counts.set(action, (counts.get(action) || 0) + 1);
  }
  return [...counts.entries()]
    .map(([action, count]) => (count > 1 ? `${action} ×${count}` : action))
    .join(" · ");
}

export function taskOccurredAt(operations) {
  return operations.reduce(
    (latest, operation) =>
      !latest || new Date(operation.occurred_at) > new Date(latest)
        ? operation.occurred_at
        : latest,
    null
  );
}

function isManualOperation(operation) {
  return String(operation?.event_type || "").split(".")[0] === "manual";
}

/** One feed row per operation. Used when the page is counted in operations, not tickets. */
export function flatOperationRows(operations) {
  return operations.map((operation) => ({
    key: operation.operation_id,
    issue: "",
    ops: [operation],
  }));
}

export function visibleOperationRows(operations, groupIssues = true) {
  return groupIssues ? operationListRows(operations) : flatOperationRows(operations);
}

/**
 * Manual operations sharing a Jira issue render as one task. A completion-only
 * issue remains a task group, while the established single-attempt layout is
 * kept for ordinary manual operations.
 */
export function operationListRows(operations) {
  const rows = [];
  const byIssue = new Map();

  for (const operation of operations) {
    const issue = isManualOperation(operation) ? operation.payload?.issue || "" : "";
    if (!issue) {
      rows.push({ key: operation.operation_id, issue: "", ops: [operation] });
      continue;
    }

    let row = byIssue.get(issue);
    if (!row) {
      row = { key: `issue:${issue}`, issue, ops: [] };
      byIssue.set(issue, row);
      rows.push(row);
    }
    row.ops.push(operation);
  }

  return rows.flatMap((row) => {
    if (row.issue && row.ops.length < 2 && !taskCompletionMarker(row.ops)) {
      return [{ key: row.ops[0].operation_id, issue: "", ops: row.ops }];
    }
    return [row];
  });
}
