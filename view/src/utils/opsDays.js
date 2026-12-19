/** Shared time-window chips for Operations, service, and environment lists. */
export const OPS_DAYS_OPTIONS = [
  { id: 1, label: "1d" },
  { id: 7, label: "7d" },
  { id: 30, label: "30d" },
  { id: 90, label: "90d" },
  { id: "all", label: "All time" },
];

/** The 7 / 30 / 90 window of Statistics and Catalog, in the shape `DaysWindow` takes. */
export const STATS_DAYS_OPTIONS = [
  { id: 7, label: "7d" },
  { id: 30, label: "30d" },
  { id: 90, label: "90d" },
];

/** The window of every operations list: today. Only Statistics opens on 30 days. */
export const DEFAULT_OPS_DAYS = 1;

/** Missing or junk query → today. `all` stays unbounded. */
export function parseOpsDays(value) {
  const raw = Array.isArray(value) ? value[0] || "" : typeof value === "string" ? value : "";
  if (raw === "all") return "all";
  const n = Number(raw);
  if (Number.isInteger(n) && n >= 1) return n;
  return DEFAULT_OPS_DAYS;
}

export function opsDaysParam(days) {
  return days === "all" ? "all" : String(days || DEFAULT_OPS_DAYS);
}

/** IANA name of the browser clock. The API cuts calendar days in it. */
export function viewerTimezone() {
  return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
}

/**
 * First instant of a `days` window: local midnight today, then `days - 1`
 * midnights back. The API cuts `days` the same way, so a tile and its list agree.
 */
export function calendarWindowStart(days, now = new Date()) {
  const start = new Date(now);
  start.setHours(0, 0, 0, 0);
  start.setDate(start.getDate() - (days - 1));
  return start.getTime();
}

/** Empty-list sentence that names the window the chips are actually using. */
export function emptyOpsText(days, { filtered = false, allTimeEmpty = "No operations recorded" } = {}) {
  if (days === "all") {
    return filtered ? "Nothing matches this filter" : allTimeEmpty;
  }
  const window = days === 1 ? "today" : `in the last ${days} days`;
  return filtered ? `Nothing matches this filter ${window}` : `Nothing ${window}`;
}

/** Service opened on a stand: this stand plus builds, or every stand. */
export const SERVICE_STAND_SCOPE_OPTIONS = [
  { id: "stand", label: "This stand + builds" },
  { id: "all", label: "All stands" },
];

const first = (value) => (Array.isArray(value) ? value[0] || "" : typeof value === "string" ? value : "");

/**
 * `?stand=this|all`; the old `?scope=stand|all` is read when `stand` is absent
 * or unrecognised. Missing or junk → this stand plus builds.
 */
export function parseServiceStandScope(query) {
  const stand = first(query?.stand);
  if (stand === "all") return "all";
  if (stand === "this") return "stand";
  return first(query?.scope) === "all" ? "all" : "stand";
}

/** A window from the address, limited to the chips the page offers; anything else is `fallback`. */
export function parseWindowDays(value, allowed, fallback) {
  const raw = Array.isArray(value) ? value[0] : value;
  const n = typeof raw === "string" && /^\d+$/.test(raw) ? Number(raw) : NaN;
  return allowed.includes(n) ? n : fallback;
}

/** Pages with their own window chips whose address keeps `?days=`. */
const WINDOW_PAGES = new Set(["environment", "service", "service-in-env", "stack", "tenant-stacks", "ansible-host", "ansible-inventory"]);

/**
 * A link to another page of the same kind (another stand, service or stack):
 * the window the reader chose goes along, so clicking around does not reset it.
 */
export function keepPageWindow(to, route) {
  if (!WINDOW_PAGES.has(route?.name)) return to;
  const raw = first(route.query?.days);
  return raw ? withDays(to, parseOpsDays(raw)) : to;
}

/** A link target that carries the window the reader is looking at. An explicit `days` stays. */
export function withDays(to, days) {
  const query = to.query || {};
  if (query.days !== undefined) return to;
  return { ...to, query: { ...query, days: opsDaysParam(days) } };
}
