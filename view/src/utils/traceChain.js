/** The CLI runs of one operation chain, as the operation page lists them. */
export function chainSteps(trace) {
  return (trace?.invocations ?? []).map((row) => ({
    invocationId: row.invocation_id,
    task: row.task_name,
    status: row.status,
    parentId: row.parent?.id ?? null,
    origin: row.origin,
  }));
}
