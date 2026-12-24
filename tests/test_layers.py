from dataclasses import replace
import json
from pathlib import Path

import pytest
import yaml

from arranger_cdk8s.manifests import generate
from arranger_cdktn.lifecycle import check_distinct_states, synthesize
from arranger_cdktn.stacks import DataStack
from arranger_core.configuration import (
    ProjectConfig,
    StackConfig,
    StackOutput,
    TenantConfig,
)
from arranger_core.context import Project, Stack, Tenant, load_project
from arranger_tasks import tf

CONFIG = Path(__file__).parents[1] / "examples" / "layered_project.py"


def test_layered_stacks_consume_cluster_outputs_and_the_cdk8s_chart(tmp_path):
    project = load_project(str(CONFIG))
    cluster, app = project.stack_order("example", "kubernetes-app")
    assert cluster.name == "kind-cluster"
    assert app.dependencies == ("kind-cluster",)
    cluster_path = synthesize(cluster, tmp_path)
    base = json.loads(cluster_path.read_text())
    target = json.loads(synthesize(app, tmp_path).read_text())
    assert base["resource"]["kind_cluster"]["cluster"]["name"] == "arranger-local"
    assert set(base["output"]) == {"context_name", "kubeconfig_path"}
    remote = target["data"]["terraform_remote_state"]["kind-cluster"]
    assert remote["config"]["path"] == str(
        cluster_path.parent / base["terraform"]["backend"]["local"]["path"]
    )
    provider = target["provider"]["kubernetes"]
    assert provider == {
        "config_path": "${data.terraform_remote_state.kind-cluster.outputs.kubeconfig_path}",
        "config_context": "${data.terraform_remote_state.kind-cluster.outputs.context_name}",
    }
    manifests = target["resource"]["kubernetes_manifest"]
    assert len(manifests) == 4
    for environment in project.environments:
        rendered = generate(project, environment.name, (), tmp_path)
        for obj in yaml.safe_load_all(rendered.read_text()):
            key = f"{environment.name}-{obj['kind'].lower()}-{obj['metadata']['name']}"
            assert manifests[key]["manifest"] == obj
            assert manifests[key]["depends_on"] == [
                f"kubernetes_namespace_v1.{environment.name}"
            ]


def test_deploy_shared_prerequisite_once_and_stop_on_failure(monkeypatch, tmp_path):
    project = Project(
        tenants=(Tenant("example"), Tenant("other")),
        stacks=(
            Stack("app", "example", DataStack, dependencies=("left", "right")),
            Stack("left", "example", DataStack, dependencies=("base",)),
            Stack("right", "example", DataStack, dependencies=("base",)),
            Stack("base", "example", DataStack),
            Stack("unrelated", "example", DataStack),
            Stack("base", "other", DataStack),
        ),
    )
    monkeypatch.setattr(tf, "load_project", lambda _: project)
    calls = []

    def execute(stack, action, engine, output, *, approve):
        assert stack.tenant == "example" and approve
        calls.append(stack.name)
        if stack.name == "right":
            raise RuntimeError("unavailable")

    monkeypatch.setattr("arranger_cdktn.lifecycle.execute", execute)
    with pytest.raises(RuntimeError, match="unavailable"):
        tf.deploy.body(
            None,
            "example",
            "app",
            output=tmp_path,
            approve=True,
            with_dependencies=True,
        )
    assert calls == ["base", "left", "right"]
    calls.clear()
    tf.deploy.body(None, "example", "app", output=tmp_path, approve=True)
    assert calls == ["app"]


def test_output_links_enforce_tenant_and_cycle_checks():
    tenant = TenantConfig(
        "example",
        stacks=("state-record", "local-module"),
        stack_settings={
            "local-module": StackConfig(
                inputs={"source": StackOutput("state-record", "module-path")}
            )
        },
    )
    other = TenantConfig("other", stacks=("state-record",))
    with pytest.raises(ValueError, match="Unknown stack dependency"):
        ProjectConfig(
            tenants=(replace(tenant, stacks=("local-module",)), other)
        ).resolve()
    cycle = replace(
        tenant,
        stack_settings={
            **tenant.stack_settings,
            "state-record": StackConfig(
                inputs={"records": StackOutput("local-module", "records")}
            ),
        },
    )
    with pytest.raises(ValueError, match="dependency cycle"):
        ProjectConfig(tenants=(cycle,)).resolve()


def test_detect_state_collisions_before_applying_a_layer(tmp_path):
    project = load_project(str(CONFIG))
    stacks = project.stack_order("example", "kubernetes-app")
    check_distinct_states(stacks, tmp_path)
    for shared in (
        {"local": {"path": "../shared.tfstate"}},
        {"s3": {"bucket": "shared", "key": "same"}},
    ):
        with pytest.raises(ValueError, match="share a Terraform state"):
            check_distinct_states(
                tuple(replace(stack, backend=shared) for stack in stacks), tmp_path
            )


def test_cnpg_operator_is_a_tenant_stack_above_the_cluster(tmp_path):
    project = load_project(
        str(Path(__file__).parents[1] / "examples" / "cnpg_project.py")
    )
    cluster, operator = project.stack_order("demo", "k8s-operator-stack")
    assert cluster.name == "kind-cluster"
    assert operator.tenant == "demo"
    assert operator.dependencies == ("kind-cluster",)
    rendered = json.loads(synthesize(operator, tmp_path).read_text())
    assert rendered["provider"]["helm"]["kubernetes"] == {
        "config_path": "${data.terraform_remote_state.kind-cluster.outputs.kubeconfig_path}",
        "config_context": "${data.terraform_remote_state.kind-cluster.outputs.context_name}",
    }
    release = rendered["resource"]["helm_release"]["cnpg"]
    assert release["chart"] == "cloudnative-pg"
    assert release["version"] == "0.30.0"
    assert {s.name for s in project.services_for("preview")} == {
        "postgres",
        "release-board",
    }
    assert {s.name for s in project.services_for("review")} == {
        "postgres",
        "release-board",
    }


def test_cnpg_operator_settings_are_selected_per_tenant(tmp_path):
    from arranger_conf import BasicTfConf
    from arranger_core.configuration import ByTenant

    class TfConf:
        class Defaults(BasicTfConf):
            ALL_STACKS = ["k8s-operator-stack"]
            HELM_CONFIG_PATH = "/tmp/example-kubeconfig"
            HELM_CONFIG_CONTEXT = "example"
            K8S_OPERATOR_STACK_CONFIG = {
                "cnpg": {
                    "namespace": "operators-a",
                    "helm_chart_version": "0.30.0",
                    "replica_count": 1,
                }
            }

        class Alpha(Defaults):
            pass

        class Beta(Defaults):
            K8S_OPERATOR_STACK_CONFIG = {
                "cnpg": {
                    "namespace": "operators-b",
                    "helm_chart_version": "0.29.2",
                    "replica_count": 2,
                }
            }

        class Empty(Defaults):
            K8S_OPERATOR_STACK_CONFIG = {}

    project = ProjectConfig.from_tf_conf(TfConf)
    for tenant, namespace, version, replicas in (
        ("alpha", "operators-a", "0.30.0", 1),
        ("beta", "operators-b", "0.29.2", 2),
    ):
        ctx = ByTenant(project, tenant)
        assert ctx.k8s_operator_stack_config["cnpg"]["namespace"] == namespace
        rendered = json.loads(
            synthesize(ctx.stack("k8s-operator-stack"), tmp_path).read_text()
        )
        release = rendered["resource"]["helm_release"]["cnpg"]
        assert release["namespace"] == namespace
        assert release["version"] == version
        assert json.loads(release["values"][0])["replicaCount"] == replicas
    empty = json.loads(
        synthesize(
            ByTenant(project, "empty").stack("k8s-operator-stack"), tmp_path
        ).read_text()
    )
    assert "helm_release" not in empty.get("resource", {})
