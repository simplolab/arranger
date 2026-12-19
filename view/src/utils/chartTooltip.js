/**
 * Hover text of the bar charts in Statistics. A column says everything about
 * its day; a segment says only its own series, so a hover on one colour does
 * not read out the others.
 */

/** `parts` is `[{ label, value }]`; series with no value are left out. */
export function columnTooltip(point, parts) {
  const named = parts.filter((part) => part.value > 0);
  if (point.scanned === false) {
    if (!named.length) return `${point.label}: no scan`;
    return `${point.label}: no scan, ${named.map((p) => `${p.label} ${p.value}`).join(", ")}`;
  }
  if (!named.length) return `${point.label}: nothing`;
  return `${point.label}: ${named.map((p) => `${p.label} ${p.value}`).join(", ")}`;
}

/** One segment of a column: the day and that series' count. */
export function segmentTooltip(point, part) {
  const day = point.scanned === false ? `${point.label}: no scan` : point.label;
  return point.scanned === false ? `${day}, ${part.label} ${part.value}` : `${day}: ${part.label} ${part.value}`;
}
