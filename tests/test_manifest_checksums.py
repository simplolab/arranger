import copy
import json

import yaml

from arranger_automation.sdlc.manifest_checksums import ManifestChecksums
from arranger_core.context import load_project
from arranger_core.registry import builtin_registries
from arranger_tasks.k8s.generate import checksum


def test_checksum_matches_canonical_contract():
    documents = [
        {
            "apiVersion": "v1",
            "kind": "ConfigMap",
            "metadata": {
                "name": "example",
                "labels": {"app.kubernetes.io/generated_at": "one"},
            },
            "data": {"a": "x"},
        },
        {"apiVersion": "v1", "kind": "Service", "metadata": {"name": "web"}},
    ]
    first = yaml.safe_dump_all(documents)
    second_docs = list(reversed(copy.deepcopy(documents)))
    second_docs[1]["metadata"]["labels"]["app.kubernetes.io/generated_at"] = "two"
    checksums = ManifestChecksums()
    assert checksums.compute_manifest_checksum(
        manifest_yaml=first
    ) == checksums.compute_manifest_checksum(
        manifest_yaml=yaml.safe_dump_all(second_docs)
    )
    second_docs[1]["data"]["a"] = "changed"
    assert checksums.compute_manifest_checksum(
        manifest_yaml=first
    ) != checksums.compute_manifest_checksum(
        manifest_yaml=yaml.safe_dump_all(second_docs)
    )


def test_checksum_task_and_demo_registry(capsys):
    assert "release-board" not in builtin_registries().services
    project = load_project("examples/cnpg_project.py")
    assert (
        project.services_for("review", ("release-board",))[0].parameters["replicas"]
        == 2
    )
    checksum.body(
        None, "review", services="release-board", config="examples/cnpg_project.py"
    )
    rows = json.loads(capsys.readouterr().out)
    assert rows[0]["service"] == "release-board"
    assert rows[0]["resources_total"] == len(rows[0]["resource_checksums"]) == 3
