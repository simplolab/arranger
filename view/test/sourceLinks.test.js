import test from "node:test";
import assert from "node:assert/strict";
import { gitlabBlobHref, gitlabCommitHref, gitlabTreeHref, tenantSecretsHref } from "../src/utils/gitlabRef.js";
import { stackSourceRows } from "../src/utils/stackSource.js";

test("source links work on GitHub without a configured GitLab instance", () => {
  const base = "https://github.com/simplolab/arranger";
  const repo = { gitlab_url: base };
  assert.equal(gitlabCommitHref(repo, "abcdef0"), base + "/commit/abcdef0");
  assert.equal(gitlabTreeHref(repo, "main"), base + "/tree/main");
  assert.equal(gitlabBlobHref(repo, "main", "../local"), "");
  assert.equal(tenantSecretsHref("example"), "");
  const rows = stackSourceRows({ source_file: "examples/layered_project.py" });
  assert.equal(rows[0].files[0].href, base + "/blob/main/examples/layered_project.py");
  assert.equal(rows[1].files[0].href, base + "/blob/main/src/arranger_core/registry.py");
});

test("configured GitLab repositories keep their native links", () => {
  const repo = { gitlab_url: "https://git.example.org/team/project.git" };
  assert.equal(gitlabBlobHref(repo, "main", "a b.py"), "https://git.example.org/team/project/-/blob/main/a%20b.py");
});
