/** The home window chips, as the old `/?days=` carried them. */
const PULSE_DAYS = new Set(["1", "7", "30", "90"]);

const first = (value) => (Array.isArray(value) ? value[0] : value);

/** `/` is gone; its window chip is the page window of Operations, `?days=`. */
export function homeRedirectQuery(query) {
  const days = String(first(query?.days) ?? "");
  return PULSE_DAYS.has(days) ? { days } : {};
}

/** `/stats?tab=catalog|services` moved to `/catalog`; any other query stays. Null when nothing moved. */
export function statsRedirect(query) {
  const tab = first(query?.tab);
  if (tab !== "catalog" && tab !== "services") return null;
  const { tab: _tab, ...rest } = query;
  return { name: "catalog", query: rest };
}
