import test from "node:test";
import assert from "node:assert/strict";
import { resourceChangeMark } from "../src/utils/operationSummary.js";

test("live scan, pending deployment and ordinary diff stay distinct", () => {
  const mark = (payload) => resourceChangeMark({ payload: { action: "diff", ...payload } });
  assert.equal(mark({ scan: "drift", drift_status: "clean" }).text, "in sync");
  assert.equal(mark({ scan: "drift", drift_status: "drift" }).text, "live drift");
  assert.equal(mark({ scan: "drift", drift_status: "error" }), null);
  const plan = mark({ selected_services: ["web"], excluded_services: ["db"] });
  assert.equal(plan.text, "1 pending");
  assert.match(plan.title, /Excluded: db/);
  assert.equal(mark({ selected_services: [], removed_services: ["old"] }).text, "review removals");
  assert.equal(mark({ changed: true }).text, "changed");
});
