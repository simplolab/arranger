/**
 * What a list shows right now. Rows already on screen win over a refresh or a
 * failed refresh, so the list never blinks away; "empty" is only ever the
 * answer of a request that finished.
 */
export function listState({ loading = false, count = 0, error = null }) {
  if (count > 0) return "rows";
  if (loading) return "loading";
  if (error) return "error";
  return "empty";
}
