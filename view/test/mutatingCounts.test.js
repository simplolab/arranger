import test from "node:test";
import assert from "node:assert/strict";
import {
  isReadOnlyAction,
  finishCutQuery,
  mutatingOutcomeRows,
  readOnlyFinishCounts,
} from "../src/utils/mutatingCounts.js";

test("a finish cut is one query for the tile count and for its link", () => {
  assert.deepEqual(finishCutQuery("failedMutating", 30), { status: "failed", scope: "mutating", days: "30" });
  assert.deepEqual(finishCutQuery("succeededReadOnly", 1, { kind: "k8s" }), {
    status: "succeeded",
    scope: "diff",
    days: "1",
    kind: "k8s",
  });
  assert.throws(() => finishCutQuery("nope", 7));
});

test("failed manual runs and failed tests stay in the mutating failures", () => {
  const rows = [
    { series: "deployment.apply", outcome: "change_failed", operations: 58 },
    { series: "build", outcome: "build_failed", operations: 29 },
    { series: "manual", outcome: "manual_failed", operations: 15 },
    { series: "test.smoke", outcome: "read_only_failed", operations: 3 },
    { series: "terraform.plan", outcome: "read_only_failed", operations: 2 },
    { series: "deployment.diff", outcome: "read_only_failed", operations: 9 },
    { series: "deployment.apply", outcome: "succeeded", operations: 900 },
  ];
  const failed = mutatingOutcomeRows(rows).filter((row) => row.outcome !== "succeeded");
  assert.ok(failed.length > 0);
  assert.deepEqual(
    failed.map((row) => [row.outcome, row.operations]),
    [
      ["change_failed", 58],
      ["build_failed", 29],
      ["manual_failed", 15],
      ["test_failed", 3],
      ["other_failed", 2],
    ]
  );
  assert.equal(readOnlyFinishCounts(rows).failed, 9);
});

test("statistics splits successful and failed diffs and generates", () => {
  assert.deepEqual(
    readOnlyFinishCounts([
      { series: "deployment.diff", outcome: "succeeded", operations: 300 },
      { series: "deployment.generate", outcome: "succeeded", operations: 40 },
      { series: "terraform.diff", outcome: "succeeded", operations: 24 },
      { series: "deployment.diff", outcome: "read_only_failed", operations: 9 },
      { series: "deployment.generate", outcome: "read_only_failed", operations: 1 },
      { series: "deployment.apply", outcome: "succeeded", operations: 900 },
      { series: "deployment.apply", outcome: "change_rejected", operations: 4 },
    ]),
    { succeeded: 364, failed: 10 }
  );
  assert.deepEqual(readOnlyFinishCounts(null), { succeeded: 0, failed: 0 });
});

test("synth and generate leave deployed infrastructure unchanged", () => {
  const rows = [
    { series: "terraform.synth", outcome: "succeeded", operations: 2 },
    { series: "deployment.generate", outcome: "succeeded", operations: 2 },
  ];
  assert.deepEqual(mutatingOutcomeRows(rows), []);
  assert.deepEqual(readOnlyFinishCounts(rows), { succeeded: 4, failed: 0 });
});

test("initialization and validation stay out of deployment counts", () => {
  for (const action of ["init", "validate", "synth"]) {
    assert.equal(isReadOnlyAction(action), true);
    const rows = [{ series: `terraform.${action}`, outcome: "read_only_failed", operations: 1 }];
    assert.deepEqual(mutatingOutcomeRows(rows), []);
    assert.deepEqual(readOnlyFinishCounts(rows), { succeeded: 0, failed: 1 });
  }
  assert.equal(isReadOnlyAction("deploy"), false);
});
