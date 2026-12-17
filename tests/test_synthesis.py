import json
from pathlib import Path

import pytest
import yaml

from arranger_cdk8s.manifests import generate
from arranger_cdktn.lifecycle import execute, synthesize
from arranger_core.context import load_project

ROOT = Path(__file__).parents[1]


@pytest.fixture
def project():
    return load_project(str(ROOT / "examples/project.py"))


def test_three_terraform_examples_synthesize(project, tmp_path):
    results = {}
    for stack in project.stacks:
        path = synthesize(stack, tmp_path)
        results[stack.name] = json.loads(path.read_text())
    assert len(results) == 3
    assert "terraform_data" in results["state-record"]["resource"]
    assert len(results["network-plan"]["resource"]["terraform_data"]) == 3
    assert "module" in results["local-module"]
    path = synthesize(project.stack("example", "state-record"), tmp_path)
    state = path.with_name("terraform.tfstate")
    state.write_text("kept")
    synthesize(project.stack("example", "state-record"), tmp_path)
    assert state.read_text() == "kept"


def test_kubernetes_service_templates(project, tmp_path):
    path = generate(project, "sandbox", (), tmp_path)
    docs = list(yaml.safe_load_all(path.read_text()))
    assert {doc["kind"] for doc in docs} == {
        "Deployment",
        "Service",
        "CronJob",
        "ConfigMap",
    }
    assert all(doc["metadata"]["namespace"] == "sandbox" for doc in docs)
    web = [doc for doc in docs if doc["metadata"]["name"] == "web"]
    service = next(doc for doc in web if doc["kind"] == "Service")
    deploy = next(doc for doc in web if doc["kind"] == "Deployment")
    assert service["spec"]["selector"] == deploy["spec"]["selector"]["matchLabels"]
    selected = generate(project, "sandbox", ("scheduled",), tmp_path)
    assert [doc["kind"] for doc in yaml.safe_load_all(selected.read_text())] == [
        "CronJob"
    ]


def test_explicit_approval_precedes_terraform_execution(project, tmp_path):
    with pytest.raises(ValueError, match="--approve"):
        execute(
            project.stack("example", "state-record"), "destroy", "terraform", tmp_path
        )
    assert not list(tmp_path.iterdir())
