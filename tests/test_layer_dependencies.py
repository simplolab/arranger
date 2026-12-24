from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import subprocess

import pytest

from arranger_core.configuration import (
    ClusterConfig,
    EnvironmentConfig,
    ProjectConfig,
    ServiceConfig,
    TenantConfig,
)
from arranger_core.context import (
    Environment,
    Project,
    Readiness,
    Service,
    Stack,
    Tenant,
    load_project,
)
from arranger_core.layers import layer_plan
from arranger_globals import ByEnvironment
from arranger_metadata.catalog import catalog_rows
from arranger_tasks import layers

CONFIG = str(Path(__file__).parents[1] / "examples/cnpg_project.py")


def test_board_in_two_environments_shares_only_the_platform():
    project = load_project(CONFIG)
    plan = layer_plan(project, ("preview", "review", "preview"), ("release-board",))
    assert [s.name for s in plan.stacks] == ["kind-cluster", "k8s-operator-stack"]
    assert [(s.environment, s.name) for s in plan.services] == [
        ("preview", "postgres"),
        ("review", "postgres"),
        ("preview", "release-board"),
        ("review", "release-board"),
    ]
    steps = list(plan.steps(project))
    assert steps[1]["depends_on"] == ["kind-cluster"]
    assert steps[2]["requires_infra"] == {"cnpg": "k8s-operator-stack"}
    assert steps[4]["depends_on"] == ["postgres"]
    assert [check["condition"] for check in steps[1]["wait"]] == [
        "Established",
        "rollout",
    ]
    assert steps[1]["wait"][1]["namespace"] == "cnpg-system"
    for step in steps[2:]:
        assert step["wait"][0]["namespace"] == step["environment"]
        assert step["wait"][0]["name"] == step["service"]
    db = layer_plan(project, ("review",), ("postgres",))
    assert [(s.environment, s.name) for s in db.services] == [("review", "postgres")]
    edges = catalog_rows(project)["dependency"]
    assert {
        (a, b, kind, env, target) for a, b, kind, _, _, env, target, _ in edges
    } == {
        (a, b, kind, env, target)
        for env in ("preview", "review")
        for a, b, kind, target in [
            ("postgres", "cnpg", "requires_infra", "k8s-operator-stack"),
            ("release-board", "postgres", "depends_on", ""),
        ]
    }


def test_provider_must_be_unique_within_the_environment_tenant():
    project = load_project(CONFIG)
    cluster, operator = layer_plan(project, ("preview",), ("postgres",)).stacks
    with pytest.raises(ValueError, match="cnpg.*found 0"):
        replace(project, stacks=(cluster, replace(operator, provides={})))
    with pytest.raises(ValueError, match="cnpg.*found 2"):
        replace(project, stacks=(*project.stacks, replace(operator, name="duplicate")))
    other = Stack("operators", "other", object, provides={"cnpg": ()})
    extended = replace(
        project,
        tenants=(*project.tenants, Tenant("other")),
        stacks=(*project.stacks, other),
    )
    assert extended.infra_stack("demo", "cnpg") == operator
    with pytest.raises(ValueError, match="cnpg.*found 0"):
        replace(extended, stacks=(cluster, other))


@pytest.mark.parametrize(
    ("override", "expected"),
    [(None, ("cnpg",)), ([], ()), (["external"], ("external",))],
)
def test_environment_checks_override_chart_without_leaking_into_chart_parameters(
    override, expected
):
    config = ProjectConfig(
        tenants=(TenantConfig("demo", cluster="shared"),),
        clusters=(ClusterConfig("shared"),),
        environments=(
            EnvironmentConfig(
                "qa",
                "demo",
                "qa-db",
                ("postgres",),
                {"postgres": ServiceConfig(parameters={"dependency_checks": override})},
            ),
        ),
    )
    service = ByEnvironment(config, "qa").service("postgres")
    assert service.dependency_checks == expected
    assert "dependency_checks" not in service.parameters


def test_prevent_cross_tenant_or_overlapping_targets_and_duplicate_ownership():
    env = Environment("one", "demo", "same")
    project = Project(
        tenants=(Tenant("demo"), Tenant("second")),
        environments=(
            env,
            Environment("two", "second", "other"),
            Environment("three", "demo", "same"),
        ),
    )
    for name, message in [("two", "one tenant"), ("three", "distinct namespace")]:
        with pytest.raises(ValueError, match=message):
            layer_plan(project, ("one", name), ("all-services",))
    managed = load_project(str(Path(CONFIG).with_name("layered_project.py")))
    with pytest.raises(ValueError, match="already managed"):
        layer_plan(managed, ("preview",), ("web",))


def test_unrelated_stacks_are_excluded_and_existing_cluster_is_explicit(tmp_path):
    project = Project(
        tenants=(Tenant("team"),),
        environments=(Environment("dev", "team", "sandbox"),),
        stacks=(Stack("base", "team", object), Stack("unused", "team", object)),
        services=(Service("web", "dev", object, dependency_checks=("base",)),),
    )
    plan = layer_plan(project, ("dev",), ("web",))
    assert [s.name for s in plan.stacks] == ["base"]
    with pytest.raises(ValueError, match="kubeconfig-file"):
        layers._target(plan, tmp_path, None, None)
    with pytest.raises(ValueError, match="approve"):
        layers.deploy.body(None, environment="dev", services="web")
    with pytest.raises(ValueError, match="cannot be overridden"):
        layers._target(
            layer_plan(load_project(CONFIG), ("preview",), ("postgres",)),
            tmp_path,
            "other",
            "ctx",
        )


def test_database_wait_failure_stops_application(monkeypatch, tmp_path):
    project = load_project(CONFIG)
    plan = layer_plan(project, ("preview",), ("release-board",))
    kube, context, _ = layers._target(plan, tmp_path, None, None)
    kube.parent.mkdir(parents=True)
    monkeypatch.setattr(layers, "load_project", lambda _: project)
    kube.write_text(
        f"contexts: [{{name: {context}, context: {{cluster: local}}}}]\n"
        "clusters: [{name: local, cluster: {server: 'https://127.0.0.1:12345'}}]"
    )
    calls = []
    monkeypatch.setattr(
        "arranger_cdktn.lifecycle.execute",
        lambda stack, *a, **kw: calls.append(stack.name),
    )
    monkeypatch.setattr(
        layers, "execute_manifest", lambda env, names, *a, **kw: calls.extend(names)
    )

    def run(args, **kwargs):
        assert args[:5] == ["kubectl", "--kubeconfig", str(kube), "--context", context]
        calls.append(args[-2])
        if "clusters.postgresql.cnpg.io/postgres" in args:
            assert args[5:7] == ["--namespace", "preview"]
            raise subprocess.CalledProcessError(1, args)

    monkeypatch.setattr(layers, "subprocess", SimpleNamespace(run=run))
    with pytest.raises(subprocess.CalledProcessError):
        layers.deploy.body(
            None,
            config=CONFIG,
            environment="preview",
            services="release-board",
            output=tmp_path,
            approve=True,
        )
    assert calls == [
        "kind-cluster",
        "k8s-operator-stack",
        "crd/clusters.postgresql.cnpg.io",
        "deployment/cnpg-helm-cloudnative-pg",
        "postgres",
        "clusters.postgresql.cnpg.io/postgres",
    ]


def test_kind_verification_and_wait_validation(tmp_path):
    cluster = load_project(CONFIG).stack("demo", "kind-cluster")
    kube = tmp_path / "config"
    kube.write_text(
        "contexts: [{name: test, context: {cluster: other}}]\nclusters: [{name: other, cluster: {server: 'https://example.org:443'}}]"
    )
    with pytest.raises(ValueError, match="loopback"):
        cluster.construct.validate_kubernetes_target(kube, "test")
    with pytest.raises(ValueError, match="named resource"):
        Stack(
            "operator",
            "demo",
            object,
            provides={"db": (Readiness("deployment", "rollout"),)},
        )
    with pytest.raises(ValueError, match="environment namespace"):
        Service(
            "db",
            "qa",
            object,
            readiness=(Readiness("deployment", "rollout", namespace="prod"),),
        )
