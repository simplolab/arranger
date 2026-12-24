from contextlib import contextmanager
import json
from importlib import import_module
from pathlib import Path
import subprocess
from types import SimpleNamespace

from invoke import Collection, task
import pytest
import yaml

from arranger_automation.sdlc import task_audit
from arranger_cdk8s.manifests import generate
from arranger_core.context import load_project
from arranger_metadata import journal
from arranger_tasks import k8s

ROOT = Path(__file__).parents[1]


def test_renderer_applies_recursive_patches_and_label_logic(tmp_path):
    project = load_project(str(ROOT / "examples/project.py"))
    path = generate(
        project,
        "sandbox",
        (),
        tmp_path,
        patches='[{"key":"replicas","value":2,"new_value":3}]',
        labels='{"app.kubernetes.io/name":"^web$"}',
        skip_labels='{"not":{"app.kubernetes.io/name":"web"}}',
    )
    docs = {doc["kind"]: doc for doc in yaml.safe_load_all(path.read_text())}
    assert set(docs) == {"Deployment", "Service"}
    assert docs["Deployment"]["spec"]["replicas"] == 3
    assert {doc["metadata"]["namespace"] for doc in docs.values()} == {"sandbox"}


def test_do_diff_shares_the_renderer_and_handles_differences(monkeypatch, tmp_path):
    kubeconfig = tmp_path / "demo"
    kubeconfig.touch()
    calls = []

    def kubectl(args):
        calls.append(args)
        docs = list(yaml.safe_load_all(Path(args[-1]).read_text()))
        assert {obj["metadata"]["namespace"] for obj in docs} == {"preview"}
        return subprocess.CompletedProcess(args, 1)

    monkeypatch.delenv("ARRANGER_METADATA_WRITER_URL", raising=False)
    monkeypatch.setattr(
        import_module("arranger_tasks.k8s.generate"),
        "subprocess",
        SimpleNamespace(run=kubectl),
    )
    params = {
        "environment": "preview",
        "services": "web",
        "context": "example",
        "kubeconfig_file": str(kubeconfig),
        "config": str(ROOT / "examples/context_project.py"),
    }
    with pytest.raises(ValueError, match="requires --approve"):
        k8s.do.body(None, "delete", **params)
    assert not calls
    k8s.do.body(None, "diff", **params)
    assert calls[0][:-1] == [
        "kubectl",
        "--kubeconfig",
        str(kubeconfig),
        "--context",
        "example",
        "--namespace",
        "preview",
        "diff",
        "--server-side",
        "-f",
    ]


def test_registration_audit_correlates_nested_operations(monkeypatch):
    entries = []

    class Cursor:
        def execute(self, query, values):
            entries.append((query, values))

    class Connection:
        @contextmanager
        def cursor(self):
            yield Cursor()

    @contextmanager
    def connect():
        yield Connection()

    monkeypatch.setenv("ARRANGER_METADATA_WRITER_URL", "test")
    for module in (journal, task_audit):
        monkeypatch.setattr(module, "connect", connect)
        monkeypatch.setattr(module, "query", lambda name: name)

    @task
    def step(_ctx):
        with journal.operation("terraform", "tf.deploy", stack="first"):
            pass
        with journal.operation("terraform", "tf.deploy", stack="next"):
            raise ValueError("unpublished exception content")

    @task
    def deploy(ctx):
        task_audit.contribute_execution_context({"tool": "terraform"})
        step.body(ctx)

    tf = Collection("tf")
    task_audit.add_audited_task(tf, step, namespace="tf")
    task_audit.add_audited_task(tf, deploy, namespace="tf")
    with pytest.raises(ValueError):
        tf.tasks["deploy"].body(None)

    (audit,) = [v for k, v in entries if k == "insert_task_invocation"]
    events = [v for k, v in entries if k == "insert_event"]
    assert audit[1:3] == ("tf.deploy", "failed")
    assert json.loads(audit[-1])["tool"] == "terraform"
    assert [v[4] for v in events] == ["running", "succeeded", "running", "failed"]
    assert {json.loads(v[7])["invocation_id"] for v in events} == {audit[0]}
    assert "unpublished exception content" not in repr(entries)


def test_journal_replays_spooled_event(tmp_path):
    from arranger_automation.sdlc.operation_event_journal import OperationEventJournal

    class Store:
        available = False
        events = []

        def insert_event(self, event):
            if not self.available:
                raise OSError("database unavailable")
            self.events.append(event)

    store = Store()
    journal = OperationEventJournal(event_store=store, spool_dir=tmp_path)
    result = journal.emit(
        event_type="terraform.started",
        operation_id="example",
        status="running",
        execution={"invocation_id": "run"},
        payload={"stack": "network"},
    )
    assert not result.delivered and Path(result.spool_path).is_file()
    store.available = True
    replay = journal.replay_spool()
    assert replay.delivered == 1 and replay.failed == 0
    assert [event["operation_id"] for event in store.events] == ["example"]
    assert not list(tmp_path.iterdir())


def test_trusted_runner_propagates_trace(monkeypatch):
    from arranger_automation.sdlc.invocation import execution_context
    from arranger_automation.sdlc.origin import child_environment, make_origin

    trace = {"trace_id": "original-trace", "origin": make_origin("local", name="alice")}
    monkeypatch.setenv("CODEBUILD_BUILD_ID", "test-runner")
    for key, value in child_environment(trace=trace, invocation_id="parent").items():
        monkeypatch.setenv(key, value)
    execution = execution_context("tf.synth", "child")
    assert execution["trace_id"] == "original-trace"
    assert execution["parent"] == {"kind": "invocation", "id": "parent"}
    assert execution["origin"]["name"] == "alice"
    monkeypatch.delenv("CODEBUILD_BUILD_ID")
    assert execution_context("tf.synth", "child")["trace_id"] == "child"


def test_rollout_targets_only_the_selected_environment(monkeypatch, tmp_path):
    from arranger_tasks.k8s.rollout import rollout_manifest

    kubeconfig = tmp_path / "kubeconfig"
    kubeconfig.touch()
    manifest = tmp_path / "objects.yaml"
    manifest.write_text("""apiVersion: apps/v1
kind: Deployment
metadata:
  name: web
  namespace: preview
---
apiVersion: v1
kind: Service
metadata:
  name: web
  namespace: preview
""")
    calls = []
    monkeypatch.setattr(
        "arranger_tasks.k8s.rollout.subprocess.run",
        lambda args, **kwargs: calls.append(args),
    )
    params = dict(
        manifests_file=str(manifest),
        environment="preview",
        kubeconfig_file=str(kubeconfig),
        context="local",
        config=str(ROOT / "examples/context_project.py"),
    )
    with pytest.raises(ValueError, match="requires --approve"):
        rollout_manifest.body(None, **params)
    assert not calls
    rollout_manifest.body(None, **params, approve=True)
    assert [args[-2:] for args in calls] == [
        ["restart", "deployment/web"],
        ["deployment/web", "--timeout=600s"],
    ]
    manifest.write_text(
        manifest.read_text().replace("namespace: preview", "namespace: review")
    )
    with pytest.raises(ValueError, match="different namespace"):
        rollout_manifest.body(None, **params, approve=True)
    assert len(calls) == 2
