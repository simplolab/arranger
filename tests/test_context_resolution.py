from dataclasses import replace
import json
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

from arranger_cdk8s.manifests import generate
from arranger_cdk8s.services import WebService
from arranger_cdktn.lifecycle import synthesize
from arranger_cdktn.stacks import DataStack
from arranger_core.configuration import (
    ByEnvironment,
    ByTenant,
    ClusterConfig,
    EnvironmentConfig,
    ProjectConfig,
    ServiceConfig,
    StackConfig,
    TenantConfig,
)
from arranger_core.context import Environment, Project, Service, Stack, Tenant
from arranger_core.registry import ConstructDefinition, Registries

ROOT = Path(__file__).parents[1]
CONFIG = ROOT / "examples/context_project.py"
IMAGE = "nginx:1.28-alpine"
RECORDS = [{"name": "inventory", "value": "initial"}]
BACKEND = {"local": {"path": "terraform.tfstate"}}


def run_task(name, *args):
    return subprocess.check_output(
        [
            sys.executable,
            "-c",
            "from arranger_tasks import main; main()",
            name,
            "--config",
            str(CONFIG),
            *args,
        ],
        cwd=ROOT,
        text=True,
    )


def test_registered_project_runs_through_discovery_and_synthesis(tmp_path):
    output = tmp_path / "configured"
    inventory = json.loads(run_task("ontology.export"))
    assert [cluster["name"] for cluster in inventory["clusters"]] == ["shared"]
    assert {
        (env["name"], env["cluster"], env["namespace"])
        for env in inventory["environments"]
    } == {("preview", "shared", "preview"), ("review", "shared", "review")}
    assert (
        json.loads(run_task("tf.list-stacks", "--tenant=example"))
        == inventory["stacks"]
    )
    assert [(stack["name"], stack["construct"]) for stack in inventory["stacks"]] == [
        ("state-record", "DataStack")
    ]

    run_task(
        "tf.synth", "--tenant=example", "--stack=state-record", f"--output={output}"
    )
    configured_tf = json.loads(
        (output / "terraform/example/state-record/cdk.tf.json").read_text()
    )
    legacy_stack = Stack(
        "state-record", "example", DataStack, {"records": RECORDS}, backend=BACKEND
    )
    legacy_tf = json.loads(synthesize(legacy_stack, tmp_path / "legacy").read_text())
    assert (
        configured_tf["terraform"]["backend"]
        == legacy_tf["terraform"]["backend"]
        == BACKEND
    )
    assert (
        configured_tf["resource"]["terraform_data"].keys()
        == legacy_tf["resource"]["terraform_data"].keys()
    )
    assert (
        configured_tf["resource"]["terraform_data"]
        == legacy_tf["resource"]["terraform_data"]
    )

    for namespace, replicas in (("preview", 1), ("review", 2)):
        services = json.loads(
            run_task("k8s.list-services", f"--environment={namespace}")
        )
        assert services == [
            service
            for service in inventory["services"]
            if service["environment"] == namespace
        ]
        assert [(service["name"], service["construct"]) for service in services] == [
            ("web", "WebService")
        ]

        run_task(
            "k8s.arranger-app.generate",
            f"--environment={namespace}",
            f"--output={output}",
        )
        configured_yaml = output / "kubernetes" / f"{namespace}.yaml"
        legacy_project = Project(
            tenants=(Tenant("example"),),
            environments=(Environment(namespace, "example", namespace),),
            services=(
                Service(
                    "web",
                    namespace,
                    WebService,
                    {"image": IMAGE, "port": 80, "replicas": 1},
                ),
            ),
        )
        legacy_yaml = generate(legacy_project, namespace, (), tmp_path / "legacy")
        configured = {
            obj["kind"]: obj for obj in yaml.safe_load_all(configured_yaml.read_text())
        }
        legacy = {
            obj["kind"]: obj for obj in yaml.safe_load_all(legacy_yaml.read_text())
        }
        assert configured.keys() == legacy.keys() == {"Deployment", "Service"}
        for kind in configured:
            assert {
                key: configured[kind]["metadata"][key] for key in ("name", "namespace")
            } == {key: legacy[kind]["metadata"][key] for key in ("name", "namespace")}
            assert (
                configured[kind]["spec"]["selector"] == legacy[kind]["spec"]["selector"]
            )
        assert configured["Deployment"]["spec"]["replicas"] == replicas
        assert (
            configured["Deployment"]["metadata"]["labels"]["app.kubernetes.io/part-of"]
            == "context-example"
        )
        assert (
            configured["Deployment"]["spec"]["template"]["spec"]["containers"][0][
                "image"
            ]
            == IMAGE
        )


@pytest.fixture
def declared():
    return ProjectConfig(
        tenants=(
            TenantConfig(
                "example",
                cluster="shared",
                stacks=("state-record",),
                stack_settings={
                    "state-record": StackConfig(parameters={"records": RECORDS})
                },
            ),
        ),
        clusters=(
            ClusterConfig(
                "shared",
                service_defaults={
                    "web": {
                        "image": IMAGE,
                        "replicas": 3,
                        "settings": {"shared": True, "labels": ["old"], "number": 1},
                    }
                },
            ),
        ),
        environments=(
            EnvironmentConfig(
                "review",
                "example",
                "review",
                services=("web",),
                service_overrides={
                    "web": ServiceConfig(
                        parameters={
                            "replicas": 2,
                            "settings": {"labels": ["new"], "number": 5},
                        }
                    )
                },
            ),
        ),
    )


def test_resolvers_merge_parameters_without_mutating_cluster_defaults(declared):
    web = ByEnvironment(declared, "review").service("web")
    assert web.construct is WebService
    assert web.parameters == {
        "image": IMAGE,
        "port": 80,
        "replicas": 2,
        "settings": {"shared": True, "labels": ["new"], "number": 5},
    }
    assert declared.clusters[0].service_defaults["web"]["settings"]["labels"] == ["old"]
    stack = ByTenant(declared, "example").stack("state-record")
    assert stack.construct is DataStack
    assert stack.parameters["records"] == RECORDS


def test_uses_scoped_implementations_from_framework_registries(declared):
    class ExampleStack(DataStack):
        pass

    class ReviewService(WebService):
        pass

    project = replace(
        declared,
        tenants=(*declared.tenants, replace(declared.tenants[0], name="other")),
        environments=(
            *declared.environments,
            EnvironmentConfig("preview", "other", "preview", services=("web",)),
        ),
    )
    resolved = project.resolve(
        registries=Registries(
            stacks={
                "state-record": ConstructDefinition(
                    DataStack, implementations={"example": ExampleStack}
                )
            },
            services={
                "web": ConstructDefinition(
                    WebService, implementations={"review": ReviewService}
                )
            },
        )
    )
    assert resolved.stack("example", "state-record").construct is ExampleStack
    assert resolved.stack("other", "state-record").construct is DataStack
    assert resolved.services_for("review")[0].construct is ReviewService
    assert resolved.services_for("preview")[0].construct is WebService


@pytest.mark.parametrize(
    ("field", "updates", "bad_name"),
    [
        ("tenants", {"cluster": "missing-cluster"}, "missing-cluster"),
        (
            "tenants",
            {"stacks": ("missing-stack",), "stack_settings": {}},
            "missing-stack",
        ),
        (
            "environments",
            {"services": ("missing-service",), "service_overrides": {}},
            "missing-service",
        ),
        (
            "environments",
            {"service_overrides": {"worker": ServiceConfig()}},
            "worker",
        ),
    ],
)
def test_rejects_bad_registry_references_and_disabled_overrides(
    declared, field, updates, bad_name
):
    with pytest.raises(ValueError, match=bad_name):
        record = replace(getattr(declared, field)[0], **updates)
        replace(declared, **{field: (record,)}).resolve()
