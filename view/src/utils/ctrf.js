/** Read a CTRF document the way the operations list paints it. */

export function ctrfSummary(ctrf) {
  return ctrf?.results?.summary || null;
}

export function ctrfTestsByStatus(ctrf, status) {
  return (ctrf?.results?.tests || []).filter((test) => test.status === status);
}

export function shortTestName(name) {
  const [file, test] = String(name || "").split("::");
  const base = file.split("/").slice(-2).join("/");
  return test ? `${base}::${test}` : base;
}

export function formatCtrfDuration(ms) {
  if (!Number.isFinite(ms) || ms <= 0) return "0s";
  if (ms < 1000) return `${Math.round(ms)}ms`;
  if (ms < 60000) return `${(ms / 1000).toFixed(1)}s`;
  const minutes = Math.floor(ms / 60000);
  const seconds = Math.round((ms % 60000) / 1000);
  return `${minutes}m ${seconds}s`;
}

export function barPercents(summary) {
  const total = Math.max(1, summary?.tests || 0);
  return {
    passed: (100 * (summary?.passed || 0)) / total,
    failed: (100 * (summary?.failed || 0)) / total,
    skipped: (100 * (summary?.skipped || 0)) / total,
  };
}
