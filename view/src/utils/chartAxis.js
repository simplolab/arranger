/** Zero-based ticks for a count chart. The top is at least the data max. */
export function chartAxis(dataMax) {
  const raw = Math.max(1, Number.isFinite(dataMax) ? dataMax : 1);
  const rough = Math.max(raw / 4, 1);
  const pow = 10 ** Math.floor(Math.log10(rough));
  const n = rough / pow;
  const frac = n <= 1 ? 1 : n <= 2 ? 2 : n <= 5 ? 5 : 10;
  const step = frac * pow;
  const top = Math.ceil(raw / step) * step;
  const ticks = [];
  for (let value = top; value >= 0; value -= step) ticks.push(value);
  return { top, ticks };
}
