/** A counter for people: `58,680`, not `58680`. Anything that is not a number is a dash. */
export function formatCount(value, locale) {
  if (typeof value !== "number" || !Number.isFinite(value)) return "—";
  return value.toLocaleString(locale);
}
