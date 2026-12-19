const KNOWN_LABELS = {
  allure: "Allure",
  playwright: "Playwright",
  report: "Report",
};

// report_kind is the contract. Events written before it existed are recognized
// from the command or the URL, and anything else stays a generic Report.
export function reportKind(payload) {
  if (!payload?.report_url) return null;
  const declared = String(payload.report_kind || "").trim().toLowerCase();
  if (declared) return declared;
  const url = String(payload.report_url);
  if (payload.playwright_command || /playwright-report/i.test(url)) {
    return "playwright";
  }
  if (payload.pytest_command || /allure/i.test(url)) return "allure";
  return "report";
}

export function reportLabel(payload) {
  const kind = reportKind(payload);
  if (!kind) return null;
  if (KNOWN_LABELS[kind]) return KNOWN_LABELS[kind];
  return kind.charAt(0).toUpperCase() + kind.slice(1);
}
