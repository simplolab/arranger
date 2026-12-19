/** The `by` address value: one name as a journal row shows it. The API caps it at 200. */
export function parseOpsBy(value) {
  const raw = Array.isArray(value) ? value[0] || "" : typeof value === "string" ? value : "";
  return raw.trim().slice(0, 200);
}

/** The journal link for one name, in the window the Users rubric showed (`all` is all time). */
export function operationsByTo(name, days) {
  return {
    name: "operations",
    query: { by: name, days: days === "all" ? "all" : String(days) },
  };
}
