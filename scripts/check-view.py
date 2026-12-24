"""Verify the assembled View through the same HTTP origin as the browser."""

import json
import sys
from urllib.request import build_opener, ProxyHandler

origin = sys.argv[1]
client = build_opener(ProxyHandler({}))


def get(path):
    with client.open(origin + "/api/v1/" + path, timeout=10) as response:
        return json.load(response)


with client.open(origin + "/operations", timeout=10) as page:
    assert b'type="module"' in page.read()
assert get("health")["catalog_service_count"] == 1
assert get("catalog/syncs/latest")["kubernetes_cluster_count"] == 1
(tenant,) = get("tenants")
assert tenant["name"] == "example" and tenant["cluster_name"] == "arranger-local"
assert set(tenant["tf_stacks"]) == {"kind-cluster", "kubernetes-app"}
assert {env["name"] for env in get("environments")} == {"preview", "review"}
(service,) = get("services")
assert service["name"] == "web"
assert service["source_file"] == "src/arranger_cdk8s/arranger_services/web.py"
assert set(service["environments"]) == {"preview", "review"}
assert {s["id"]: s["source_file"] for s in get("terraform/stacks")} == {
    "kind-cluster": "src/arranger_cdktn/arranger_terraform_stacks/kind_cluster_stack.py",
    "kubernetes-app": "src/arranger_cdktn/arranger_terraform_stacks/kubernetes_app_stack.py",
}
(edge,) = get("terraform/stack-dependencies")
assert (edge["stack_a"], edge["stack_b"]) == ("kubernetes-app", "kind-cluster")
operations = get("operations?scope=diff")["items"]
assert len(operations) == 7, len(operations)
tool_ops = get("operations?kind=tool&scope=diff")["items"]
assert len(tool_ops) == 3
assert not get("operations?kind=tool&scope=mutating")["items"]
checks = get("operations?kind=tool&environment=preview&service=web")["items"]
assert len(checks) == 2
assert {row["status"] for row in checks} == {"failed", "succeeded"}
for row in checks:
    payload = row["payload"]
    assert payload["tool"] == "jq" and payload["action"] == "verify"
    assert payload["tenant"] == "example" and payload["services"] == ["web"]
    assert payload["exit_code"] == (1 if row["status"] == "failed" else 0)
    run = get("task-invocations/" + row["invocation_id"])
    assert run["tool"] == "jq" and run["status"] == row["status"]
    assert run["task_name"] == "tools.check-inventory"
    trace = get("traces/" + run["trace_id"])
    assert row["operation_id"] in json.dumps(trace)
    assert "private-input-marker" not in json.dumps([row, run, trace])
    assert "missing.json" not in json.dumps([row, run, trace])
assert not get("operations?scope=mutating")["items"]
for operation in operations:
    events = get("operations/" + operation["operation_id"])["events"]
    assert [event["status"] for event in events] == ["running", operation["status"]]
    invocation = get("task-invocations/" + operation["execution"]["invocation_id"])
    assert invocation["operation_ids"] == [operation["operation_id"]]
(git_run,) = get("task-invocations?command=tools.version")["items"]
assert git_run["task_name"] == "tools.version" and git_run["status"] == "succeeded"
assert git_run["tool"] == "git"
assert get("stats/inventory")["days"][-1]["terraform_stack_count"] == 2
print(
    "Verified catalog, layer dependency, journal, CLI audit and statistics through View."
)
