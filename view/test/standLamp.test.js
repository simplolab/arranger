import test from "node:test";
import assert from "node:assert/strict";
import {
  failingDeployedServices,
  isLampChange,
  isRunningLamp,
  isStandChange,
  standFailureLinkTitle,
  standFailureOperationId,
  standFailureSpansSeveralOperations,
  standLamp,
  standLampAction,
  standStatusTitle,
} from "../src/utils/standLamp.js";

test("a failed smoke test is not a stand change", () => {
  const testRun = { event_type: "test.finished", action: "smoke", status: "failed" };
  assert.equal(isStandChange(testRun), false);
  assert.equal(isLampChange(testRun), false);
  assert.equal(isRunningLamp(testRun), false);
});

test("a stand stays red while a deployed service's last apply failed", () => {
  const pairs = [
    { environment: "review", service: "web" },
    { environment: "review", service: "scheduled" },
    { environment: "other", service: "web" },
  ];
  assert.deepEqual(
    failingDeployedServices("review", ["web", "scheduled"], pairs, {
      snapshotKnown: true,
    }),
    ["web", "scheduled"]
  );
  assert.deepEqual(
    failingDeployedServices("review", ["scheduled"], pairs, { snapshotKnown: true }),
    ["scheduled"]
  );
  assert.equal(standLamp("ok", 1), "failed");
  assert.equal(standLamp("ok", 0), "ok");
  assert.equal(standLamp("running", 2), "running");
  assert.equal(standLamp("failed", 0), "failed");
  assert.equal(
    standStatusTitle("ok", 0, "apply"),
    "Last apply succeeded, and every deployed service's last apply succeeded"
  );
  assert.equal(
    standStatusTitle("ok", 0, "delete"),
    "Last delete succeeded"
  );
  assert.equal(
    standStatusTitle("ok", 0, "delete", { snapshotKnown: true, deployedCount: 0 }),
    "Last delete succeeded and left nothing deployed"
  );
  assert.equal(
    standStatusTitle("ok", 0, "delete", { snapshotKnown: true, deployedCount: 2 }),
    "Last delete succeeded, and every deployed service's last apply succeeded"
  );
  assert.equal(
    standStatusTitle("ok", 0, ""),
    "Last apply or delete succeeded, and every deployed service's last apply succeeded"
  );
  assert.equal(standLampAction({ last_mutating_operation: { action: "delete", event_type: "deployment.finished" } }), "delete");
  assert.equal(standLampAction({ last_operation: { action: "smoke", event_type: "test.finished" } }), "");
  assert.equal(standStatusTitle("idle", 0), "No apply or delete in the last 90 days");
  assert.equal(standStatusTitle("failed", 0), "Last apply or delete failed");
  assert.equal(standStatusTitle("running", 0), "An apply, delete, or diff is running");
  assert.equal(standStatusTitle("failed", 2), "2 deployed services still failing");
});

test("without a snapshot every red name for the stand counts", () => {
  const pairs = [{ environment: "review", service: "web" }];
  assert.deepEqual(failingDeployedServices("review", [], pairs), ["web"]);
  assert.deepEqual(failingDeployedServices("review", [], null), []);
});

test("a red stand links to the latest operation that left it red", () => {
  const env = {
    name: "review",
    last_operation: { operation_id: "later-ok", action: "apply", event_type: "deployment.finished", status: "succeeded" },
    last_mutating_operation: {
      operation_id: "later-ok",
      action: "apply",
      event_type: "deployment.finished",
      status: "succeeded",
    },
  };
  const pairs = [
    { environment: "review", service: "web", operation_id: "failed-apply" },
    { environment: "review", service: "scheduled", operation_id: "failed-apply" },
    { environment: "other", service: "web", operation_id: "someone-else" },
  ];
  assert.equal(
    standFailureOperationId(env, { status: "failed", failing: ["web", "scheduled"] }, pairs),
    "failed-apply"
  );
  const older = {
    environment: "review",
    service: "scheduled",
    operation_id: "another-apply",
    occurred_at: "2026-10-13T08:35:36Z",
  };
  const newer = {
    environment: "review",
    service: "web",
    operation_id: "failed-apply",
    occurred_at: "2026-10-13T08:35:39Z",
  };
  const split = { status: "failed", failing: ["web", "scheduled"] };
  assert.equal(standFailureOperationId(env, split, [newer, older]), "failed-apply");
  assert.equal(standFailureOperationId(env, split, [older, newer]), "failed-apply");
  assert.equal(standFailureSpansSeveralOperations(env, split, [older, newer]), true);
  assert.equal(
    standFailureLinkTitle("2 deployed services still failing", true),
    "2 deployed services still failing. Opens the latest of those operations."
  );
  assert.equal(standFailureSpansSeveralOperations(env, { status: "failed", failing: ["web", "scheduled"] }, pairs), false);
  assert.equal(
    standFailureLinkTitle("2 deployed services still failing", false),
    "2 deployed services still failing. Opens that operation."
  );
  assert.equal(
    standFailureOperationId(env, split, [newer, { ...older, operation_id: "" }]),
    null
  );
  assert.equal(standFailureOperationId(env, { status: "ok", failing: [] }, pairs), null);
  assert.equal(
    standFailureOperationId(
      {
        name: "preview1",
        last_mutating_operation: {
          operation_id: "namespace-fail",
          action: "apply",
          event_type: "deployment.finished",
          status: "failed",
        },
      },
      { status: "failed", failing: [] },
      []
    ),
    "namespace-fail"
  );
  assert.equal(
    standFailureOperationId(env, { status: "failed", failing: [] }, []),
    null
  );
});

test("apply and delete paint the stand, a running diff stays amber", () => {
  assert.equal(isStandChange({ event_type: "deployment.finished", action: "apply" }), true);
  assert.equal(isStandChange({ event_type: "deployment.finished", action: "delete" }), true);
  assert.equal(isRunningLamp({ event_type: "deployment.diff", action: "diff", status: "running" }), true);
  assert.equal(isLampChange({ event_type: "terraform.finished", action: "deploy" }), true);
});

import { standTornDown } from "../src/utils/standLamp.js";

const OP = (action, status, extra = {}) => ({
  event_type: "deployment.finished",
  action,
  status,
  ...extra,
});

const TORN_DOWN_CASES = [
  ["successful delete is the last change", { last_mutating_operation: OP("delete", "succeeded") }, true],
  ["a failed delete leaves the namespace up", { last_mutating_operation: OP("delete", "failed") }, false],
  ["a later successful apply brings it back", { last_mutating_operation: OP("apply", "succeeded") }, false],
  ["a running delete is not done yet", { last_mutating_operation: OP("delete", "running") }, false],
  ["a test run after the delete does not count", { last_mutating_operation: OP("delete", "succeeded"), last_operation: { event_type: "test.finished", action: "smoke", status: "failed" } }, true],
  ["no operation at all", {}, false],
];

for (const [name, env, expected] of TORN_DOWN_CASES) {
  test(`standTornDown: ${name}`, () => assert.equal(standTornDown(env), expected));
}
