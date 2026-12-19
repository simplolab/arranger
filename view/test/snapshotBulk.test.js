import test from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { bulkSnapshotNames, mergeBulkSnapshots } from "../src/utils/snapshotBulk.js";

const read = (rel) => readFileSync(new URL(`../src/${rel}`, import.meta.url), "utf8");

const body = {
  environments: { alpha: { healthy: true, services: [] }, preview1: { healthy: false, services: [] } },
  errors: { preview9: "AccessDenied" },
};

test("the stands of a bulk answer are the read ones and the failed ones, sorted", () => {
  assert.deepEqual(bulkSnapshotNames(body), ["alpha", "preview1", "preview9"]);
});

test("a malformed bulk answer names no stands instead of throwing", () => {
  assert.deepEqual(bulkSnapshotNames(null), []);
  assert.deepEqual(bulkSnapshotNames({}), []);
  assert.deepEqual(bulkSnapshotNames({ environments: [], errors: "x" }), []);
});

test("a merge stores each snapshot, clears its error, and records a failed stand's reason", () => {
  const before = {
    indexes: { alpha: null },
    errors: { alpha: "old failure" },
  };
  const { indexes, errors } = mergeBulkSnapshots(before, body, bulkSnapshotNames(body));
  assert.equal(indexes.alpha, body.environments.alpha);
  assert.equal(errors.alpha, null);
  assert.equal(indexes.preview1, body.environments.preview1);
  assert.equal(indexes.preview9, null);
  assert.equal(errors.preview9, "AccessDenied");
});

test("a merge touches only the wanted stands and skips the ones being reloaded", () => {
  const known = { healthy: true, services: [{ service: "kept" }] };
  const before = { indexes: { alpha: known, other: known }, errors: {} };
  const { indexes } = mergeBulkSnapshots(before, body, ["preview1", "alpha"], (name) => name === "alpha");
  assert.equal(indexes.alpha, known, "a stand with a read in flight keeps its newer answer");
  assert.equal(indexes.other, known, "a stand outside the wanted list is untouched");
  assert.equal(indexes.preview1, body.environments.preview1);
});

test("a merge does not change what it was given", () => {
  const before = { indexes: {}, errors: {} };
  mergeBulkSnapshots(before, body, bulkSnapshotNames(body));
  assert.deepEqual(before, { indexes: {}, errors: {} });
});

test("the sidebar pass asks the bulk path first and falls back only on 404", () => {
  const store = read("stores/catalogStore.js");
  assert.match(store, /API_ENDPOINTS\.k8sStates\b/);
  assert.match(store, /err\?\.status === 404/);
  assert.match(store, /bulkSnapshotsUnsupported = true/);
  assert.match(store, /mergeBulkSnapshots\(/);
  // The old path stays as the fallback.
  assert.match(store, /runLimited\(targets, SNAPSHOT_CONCURRENCY,/);
});

test("the HTTP client uses the bulk snapshot endpoint", () => {
  const api = read("services/api.js");
  assert.match(api, /k8sStates: "\/api\/v1\/k8s-states"/);
  assert.doesNotMatch(api, /mockApiClient|fakeCatalog/);
});
