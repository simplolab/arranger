/**
 * Night-by-night findings for Statistics. Violet is the fleet scan.
 * Terraform / kubernetes / tests are failed mutating runs that day, from
 * `/stats/activity`. Still-red-right-now stays on the Findings tab.
 */

const TERRAFORM_FAILED = ["terraform.deploy", "terraform.destroy"];
const KUBERNETES_FAILED = ["deployment.apply", "deployment.delete"];

function failedOn(series, keys) {
  return keys.reduce((sum, key) => sum + (series?.[key]?.failed || 0), 0);
}

function failedTests(series) {
  return Object.entries(series || {}).reduce((sum, [key, counts]) => {
    return String(key).startsWith("test") ? sum + (counts.failed || 0) : sum;
  }, 0);
}

export function toFindingPoints(driftDays, activityDays, labelForDay) {
  const byDay = new Map((activityDays || []).map((entry) => [entry.day, entry.series || {}]));
  return (driftDays || []).map((entry) => {
    const scanned = Boolean(entry.run_id);
    const series = byDay.get(entry.day) || {};
    return {
      label: labelForDay(entry.day),
      scanned,
      values: {
        drift: scanned ? (entry.stacks_drift || 0) + (entry.stacks_error || 0) : 0,
        terraform: failedOn(series, TERRAFORM_FAILED),
        kubernetes: failedOn(series, KUBERNETES_FAILED),
        tests: failedTests(series),
      },
    };
  });
}

/** Caption under Findings per day: the last day in the window, in plain words. */
export function findingsLatestLine(points) {
  const latest = (points || []).at(-1);
  if (!latest) return "No days in this window.";
  const v = latest.values;
  const scan = latest.scanned
    ? `${v.drift} stacks not in sync`
    : "no scan";
  return `Latest ${latest.label}: ${scan}, ${v.terraform} terraform failed, ${v.kubernetes} kubernetes failed, ${v.tests} tests failed.`;
}
