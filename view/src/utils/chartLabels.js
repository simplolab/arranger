/**
 * Which days of a bar chart get a date label under it: every `step` days from
 * the first, the first and the last always, and no label crowds the next. The
 * step is the smallest that keeps a chart to at most `maxLabels` labels, so a
 * 7-day chart labels every day and a 90-day one every fifteenth.
 */
export function axisLabelIndexes(count, maxLabels = 7) {
  if (!Number.isInteger(count) || count < 1) return [];
  if (count === 1) return [0];
  const step = Math.max(1, Math.ceil((count - 1) / (maxLabels - 1)));
  const last = count - 1;
  const every = [];
  for (let i = 0; i < last; i += step) every.push(i);
  // A label one step short of the last day would crowd it: the last one wins.
  if (every.length && last - every[every.length - 1] < step) every.pop();
  return [...every, last];
}
