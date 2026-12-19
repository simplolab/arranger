/**
 * The release slot of a production environment, read from its labels.
 *
 * Arranger writes `release_slot` (holder), `release_slot_ticket`,
 * `release_slot_at` and `release_slot_until`; held is decided at read time as
 * `now < until`. Expired labels stay until the next `take` or `free`, so the
 * page must say expired rather than trust the holder name.
 *
 * Returns `null` when there is no holder or no parsable `until`.
 */
export const RELEASE_SLOT_LABELS = new Set([
  "release_slot",
  "release_slot_ticket",
  "release_slot_at",
  "release_slot_until",
]);

export function formatSlotDuration(ms) {
  const minutes = Math.floor(Math.abs(ms) / 60000);
  if (minutes < 1) return "<1m";
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  if (!hours) return `${rest}m`;
  return rest ? `${hours}h${rest}m` : `${hours}h`;
}

function utcClock(ms) {
  if (!Number.isFinite(ms)) return null;
  const date = new Date(ms);
  const hh = String(date.getUTCHours()).padStart(2, "0");
  const mm = String(date.getUTCMinutes()).padStart(2, "0");
  return `${hh}:${mm} UTC`;
}

export function releaseSlot(env, now = Date.now()) {
  const labels = env?.labels || {};
  const holder = typeof labels.release_slot === "string" ? labels.release_slot.trim() : "";
  const until = typeof labels.release_slot_until === "string" ? Date.parse(labels.release_slot_until) : NaN;
  if (!holder || !Number.isFinite(until)) return null;

  const ticket = typeof labels.release_slot_ticket === "string" ? labels.release_slot_ticket.trim() : "";
  const takenAt = typeof labels.release_slot_at === "string" ? Date.parse(labels.release_slot_at) : NaN;
  const state = now < until ? "held" : "expired";
  const text =
    state === "held"
      ? `release slot: ${holder} · ${formatSlotDuration(until - now)} left`
      : `release slot expired ${formatSlotDuration(now - until)} ago · ${holder}`;
  const title = [
    ticket,
    utcClock(takenAt) && `taken ${utcClock(takenAt)}`,
    `until ${utcClock(until)}`,
  ]
    .filter(Boolean)
    .join(" · ");

  return { state, holder, ticket, takenAt, until, text, title };
}
