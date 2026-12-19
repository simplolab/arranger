import test from "node:test";
import assert from "node:assert/strict";
import { findingsLatestLine, toFindingPoints } from "../src/utils/driftDaily.js";

test("scan findings are stacks, and the other three are failed runs that day", () => {
  const points = toFindingPoints(
    [
      {
        day: "2026-10-01",
        run_id: "nightly-2026-10-01",
        stacks_drift: 2,
        stacks_error: 1,
      },
      {
        day: "2026-10-02",
        run_id: null,
        stacks_drift: 0,
        stacks_error: 0,
      },
    ],
    [
      {
        day: "2026-10-01",
        series: {
          "terraform.deploy": { failed: 2, succeeded: 1, operations: 3 },
          "deployment.apply": { failed: 4, succeeded: 8, operations: 12 },
          "deployment.delete": { failed: 1, succeeded: 0, operations: 1 },
          "deployment.diff": { failed: 9, succeeded: 0, operations: 9 },
          "test.smoke": { failed: 1, succeeded: 2, operations: 3 },
        },
      },
      {
        day: "2026-10-02",
        series: {
          "deployment.apply": { failed: 3, succeeded: 0, operations: 3 },
        },
      },
    ],
    (day) => day.slice(5)
  );

  assert.deepEqual(points[0], {
    label: "10-01",
    scanned: true,
    values: { drift: 3, terraform: 2, kubernetes: 5, tests: 1 },
  });
  assert.equal(points[1].scanned, false);
  assert.deepEqual(points[1].values, {
    drift: 0,
    terraform: 0,
    kubernetes: 3,
    tests: 0,
  });
});

test("a missed scan still shows kubernetes failures that day", () => {
  const [point] = toFindingPoints(
    [{ day: "2026-10-03", run_id: null }],
    [
      {
        day: "2026-10-03",
        series: { "deployment.apply": { failed: 2, succeeded: 0, operations: 2 } },
      },
    ],
    (day) => day
  );
  assert.equal(point.scanned, false);
  assert.deepEqual(point.values, {
    drift: 0,
    terraform: 0,
    kubernetes: 2,
    tests: 0,
  });
});

test("diffs and generates are not kubernetes or terraform failures", () => {
  const [point] = toFindingPoints(
    [{ day: "2026-10-03", run_id: "nightly", stacks_drift: 1, stacks_error: 0 }],
    [
      {
        day: "2026-10-03",
        series: {
          "deployment.diff": { failed: 4, succeeded: 0, operations: 4 },
          "deployment.generate": { failed: 2, succeeded: 0, operations: 2 },
          "terraform.diff": { failed: 3, succeeded: 0, operations: 3 },
          "terraform.destroy": { failed: 1, succeeded: 0, operations: 1 },
        },
      },
    ],
    (day) => day
  );
  assert.deepEqual(point.values, {
    drift: 1,
    terraform: 1,
    kubernetes: 0,
    tests: 0,
  });
});

test("the latest line is the last day, including failed runs when there was no scan", () => {
  const points = toFindingPoints(
    [
      {
        day: "2026-10-28",
        run_id: "nightly-2026-10-28",
        stacks_drift: 5,
        stacks_error: 0,
      },
      { day: "2026-10-29", run_id: null },
    ],
    [
      {
        day: "2026-10-28",
        series: { "deployment.apply": { failed: 1, succeeded: 0, operations: 1 } },
      },
      {
        day: "2026-10-29",
        series: {
          "deployment.apply": { failed: 2, succeeded: 0, operations: 2 },
          test: { failed: 1, succeeded: 0, operations: 1 },
        },
      },
    ],
    (day) => day.slice(5)
  );
  assert.equal(
    findingsLatestLine(points),
    "Latest 10-29: no scan, 0 terraform failed, 2 kubernetes failed, 1 tests failed."
  );
});

test("the latest line lists scan and failed runs on a scanned day", () => {
  const points = toFindingPoints(
    [
      {
        day: "2026-10-28",
        run_id: "nightly-2026-10-28",
        stacks_drift: 5,
        stacks_error: 0,
      },
    ],
    [
      {
        day: "2026-10-28",
        series: {
          "terraform.deploy": { failed: 0, succeeded: 4, operations: 4 },
          "deployment.apply": { failed: 2, succeeded: 10, operations: 12 },
          test: { failed: 1, succeeded: 3, operations: 4 },
        },
      },
    ],
    (day) => day.slice(5)
  );
  assert.equal(
    findingsLatestLine(points),
    "Latest 10-28: 5 stacks not in sync, 0 terraform failed, 2 kubernetes failed, 1 tests failed."
  );
});
