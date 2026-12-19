import test from "node:test";
import assert from "node:assert/strict";
import { arrangerRun } from "../src/utils/arrangerRun.js";

const SHA = "abcdef0123456789abcdef0123456789abcdef01";
const COMMIT_URL = `https://github.com/simplolab/arranger/commit/${SHA}`;

test("a run on a branch shows the branch and the short commit, linked to GitHub", () => {
  const run = arrangerRun({ arranger_git_ref: SHA, arranger_git_branch: "main" });
  assert.equal(run.text, "main · abcdef0");
  assert.equal(run.href, COMMIT_URL);
  assert.match(run.title, new RegExp(SHA));
});

test("a detached checkout (branch reads HEAD) shows the commit, not HEAD", () => {
  const run = arrangerRun({ arranger_git_ref: SHA, arranger_git_branch: "HEAD", arranger_requested_ref: SHA });
  assert.equal(run.text, "abcdef0");
  assert.equal(run.href, COMMIT_URL);
});

test("a rollback to a tag keeps the tag the run asked for beside the commit", () => {
  const run = arrangerRun({ arranger_git_ref: SHA, arranger_git_branch: "HEAD", arranger_requested_ref: "v1.4.0" });
  assert.equal(run.text, "v1.4.0 · abcdef0");
});

test("a short requested sha is not shown as a name", () => {
  const run = arrangerRun({ arranger_git_ref: SHA, arranger_git_branch: "HEAD", arranger_requested_ref: "abcdef0" });
  assert.equal(run.text, "abcdef0");
});

test("git's own failure words are not a branch or a commit", () => {
  const run = arrangerRun({ arranger_git_ref: "unknown Git Ref", arranger_git_branch: "unknown Git Branch" });
  assert.equal(run, null);
});

test("a branch with no recorded commit shows the branch and no link", () => {
  const run = arrangerRun({ arranger_git_ref: null, arranger_git_branch: "feature/x" });
  assert.equal(run.text, "feature/x");
  assert.equal(run.href, "");
});

test("a commit with no branch shows the commit alone", () => {
  const run = arrangerRun({ arranger_git_ref: SHA });
  assert.equal(run.text, "abcdef0");
});

test("nothing recorded, or no execution, shows nothing", () => {
  assert.equal(arrangerRun({}), null);
  assert.equal(arrangerRun(null), null);
  assert.equal(arrangerRun(undefined), null);
});
