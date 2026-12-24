from dataclasses import replace
from importlib import import_module
import json
from pathlib import Path
import subprocess

from invoke.exceptions import Exit
import pytest

from arranger_automation.sdlc.k8s_manifest_state_manager import K8sManifestStateManager
from arranger_automation.sdlc.manifest_checksums import ManifestChecksums
from arranger_core.context import load_project
from arranger_tasks import k8s

selective = import_module("arranger_tasks.k8s.auto_deploy")
runner = import_module("arranger_tasks.k8s.generate")
CONFIG = str(Path(__file__).parents[1] / "examples/cnpg_project.py")


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.delenv("ARRANGER_METADATA_WRITER_URL", raising=False)
    monkeypatch.setattr(
        K8sManifestStateManager,
        "_s3_client",
        lambda self: pytest.fail("unexpected S3 access"),
    )


def test_selective_index(monkeypatch, tmp_path):
    project = load_project(CONFIG)
    env = replace(
        project.environment("preview"), auto_deploy_excluded_services=("postgres",)
    )
    path = tmp_path / "manifest"
    path.write_text("kind: ConfigMap\nmetadata: {name: demo}")
    checksum = ManifestChecksums().compute_manifest_checksum(
        manifest_yaml=path.read_text()
    )

    def row(service, **values):
        return dict(
            service=service, key=service, documents=1, checksum=checksum, **values
        )

    index = {
        "services": [
            row("postgres", action_successful=False),
            row("release-board"),
            row("gone"),
        ]
    }
    monkeypatch.setattr(K8sManifestStateManager, "get_index_state", lambda self: index)

    def compare(full=True):
        return selective.environment_manifest_state(
            env, {"postgres": path, "release-board": path}, "test", full=full
        )

    assert compare()["selected_services"] == []
    assert compare()["removed_services"] == ["gone"]
    assert compare(False)["removed_services"] == []
    index["services"][1]["action"] = "delete"
    assert compare()["selected_services"] == ["release-board"]
    assert compare()["reasons"] == {"postgres": "retry", "release-board": "retry"}
    index = None
    assert compare()["selected_services"] == ["release-board"]
    assert not compare()["index_present"]


def test_preview_only_and_approved_apply(tmp_path, monkeypatch, capsys):
    calls = []

    def index(self):
        return None

    monkeypatch.setattr(K8sManifestStateManager, "get_index_state", index)

    def apply(env, names, path, action, target, context, event, **kwargs):
        assert (
            action == "apply"
            and context == "test"
            and kwargs["state_bucket"] == "example"
        )
        assert path.name == names[0] + ".k8s.yaml" and path.is_file()
        calls.append((env.name, names[0], path.read_text()))

    monkeypatch.setattr(selective, "execute_manifest", apply)
    options = dict(
        config=CONFIG,
        environment="preview",
        services="release-board",
        state_bucket="example",
    )
    k8s.auto_deploy.body(None, **options)
    assert not calls
    assert json.loads(capsys.readouterr().out)[0]["selected_services"] == [
        "release-board"
    ]
    with pytest.raises(ValueError, match="kubeconfig"):
        k8s.auto_deploy.body(None, **options, approve=True)
    file = tmp_path / "config"
    file.touch()
    k8s.auto_deploy.body(
        None, **options, approve=True, context="test", kubeconfig_file=file
    )
    assert len(calls) == 1 and calls[0][:2] == ("preview", "release-board")
    assert "kind: Deployment" in calls[0][2] and "kind: Cluster" not in calls[0][2]


def test_selection_and_opt_in():
    project = load_project(CONFIG)
    preview, review = project.environments
    with pytest.raises(ValueError, match="EXCLUDED"):
        replace(
            project,
            environments=(
                replace(preview, auto_deploy_excluded_services=("missing",)),
                review,
            ),
        )
    with pytest.raises(ValueError, match="opted"):
        selective._targets(project, None, None, None, from_main=True)
    selected = replace(preview, auto_deploy_from_main_branch=True)
    project = replace(project, environments=(selected, review))
    assert [
        env.name
        for env, _ in selective._targets(project, None, None, None, from_main=True)
    ] == ["preview"]
    with pytest.raises(ValueError, match="Empty"):
        selective._targets(project, None, "preview,", None)
    with pytest.raises(ValueError, match="Empty"):
        selective._targets(project, "preview", None, "")
    with pytest.raises(ValueError, match="exactly one"):
        selective._targets(project, "review", None, None, from_main=True)
    project = replace(
        project, environments=(selected, replace(review, namespace=selected.namespace))
    )
    with pytest.raises(ValueError, match="namespace"):
        selective._targets(project, None, "preview,review", None, live=True)


def test_scan_continues_after_error_and_hides_output(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("KUBECTL_EXTERNAL_DIFF", "custom")

    def kubectl(args, **kwargs):
        assert kwargs["stdout"] == kwargs["stderr"] == subprocess.DEVNULL
        assert "KUBECTL_EXTERNAL_DIFF" not in kwargs["env"]
        assert args[7:10] == ["diff", "--server-side", "--force-conflicts"]
        name = Path(args[-1]).name
        code = 0 if args[6] == "review" else (2 if name.startswith("postgres.") else 1)
        return subprocess.CompletedProcess(args, code, stderr="private detail")

    monkeypatch.setattr(runner.subprocess, "run", kubectl)
    file = tmp_path / "config"
    file.touch()
    with pytest.raises(Exit):
        k8s.scan_drift.body(
            None, file, "test", config=CONFIG, environments="preview,review", workers=2
        )
    result = capsys.readouterr()
    assert "private detail" not in result.out + result.err
    assert [r["status"] for r in json.loads(result.out)] == [
        "error",
        "drift",
        "clean",
        "clean",
    ]


def test_storage_error_never_becomes_initial_deploy(monkeypatch, tmp_path, capsys):
    def forbidden(self):
        raise PermissionError("hidden backend detail")

    monkeypatch.setattr(K8sManifestStateManager, "get_index_state", forbidden)
    monkeypatch.setattr(
        selective, "execute_manifest", lambda *a, **kw: pytest.fail("unexpected apply")
    )
    file = tmp_path / "config"
    file.touch()
    with pytest.raises(Exit):
        k8s.auto_deploy.body(
            None,
            "example",
            environment="preview",
            config=CONFIG,
            approve=True,
            kubeconfig_file=file,
            context="test",
        )
    out = capsys.readouterr().out
    assert "hidden backend" not in out
    assert json.loads(out)[0]["failure_stage"] == "manifest-state-read"


def test_failed_apply_does_not_force_ownership_or_deploy_dependents(
    monkeypatch, tmp_path, capsys
):
    monkeypatch.setattr(K8sManifestStateManager, "get_index_state", lambda self: None)
    saved = []

    def record(self, **kw):
        saved.append((kw["services"], kw["action_successful"]))
        return []

    monkeypatch.setattr(K8sManifestStateManager, "upload_apply_state", record)

    def kubectl(args, **options):
        assert "apply" in args and "--force-conflicts" not in args
        return subprocess.CompletedProcess(args, 1)

    monkeypatch.setattr(runner.subprocess, "run", kubectl)
    file = tmp_path / "config"
    file.touch()
    with pytest.raises(Exit):
        k8s.auto_deploy.body(
            None,
            "example",
            environment="preview",
            config=CONFIG,
            approve=True,
            kubeconfig_file=file,
            context="test",
        )
    row = json.loads(capsys.readouterr().out)[0]
    assert saved == [("postgres", False)]
    assert row["failed_service"] == "postgres" and row["failure_stage"] == "kubectl"
    assert row["applied_services"] == []
