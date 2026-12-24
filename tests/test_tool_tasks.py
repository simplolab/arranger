"""Public task contract: lifecycle, attribution, filtering and safe failure metadata."""

from contextlib import contextmanager
import json
from pathlib import Path
import subprocess

from invoke import Context
from invoke.exceptions import UnexpectedExit
import pytest

from arranger_automation.sdlc import task_audit
from arranger_metadata import journal
from arranger_tasks import TaskCollection, _collection, main

CONFIG = str(Path(__file__).parents[1] / "examples/layered_project.py")


@pytest.fixture
def recorded(monkeypatch, tmp_path):
    entries = {"insert_event": [], "insert_task_invocation": []}

    class Connection:
        @contextmanager
        def cursor(self):
            yield self

        def execute(self, query, values):
            entries[query].append(values)

    @contextmanager
    def connect():
        yield Connection()

    monkeypatch.setenv("ARRANGER_METADATA_WRITER_URL", "postgresql://localhost/demo")
    monkeypatch.setenv("ARRANGER_METADATA_SPOOL_DIR", str(tmp_path))
    monkeypatch.delenv("ARRANGER_TASK_AUDIT", raising=False)
    for module in (journal, task_audit):
        monkeypatch.setattr(module, "connect", connect)
        monkeypatch.setattr(module, "query", lambda name: name)
    return entries["insert_event"], entries["insert_task_invocation"]


def test_nested_calls_share_audit_and_preserve_arguments(recorded):
    events, runs = recorded
    tools = TaskCollection("quality")

    @tools.task(tool="jq", action="verify", read_only=True, target="service")
    def check(_ctx, environment, service, private, config=CONFIG):
        return private

    @tools.task(tool="pipeline", action="run", read_only=False, name="run_checks")
    def outer(ctx):
        return check(ctx, "preview", service="web", private="private-text")

    assert _collection(tools)["quality.run-checks"](Context()) == "private-text"
    assert [row[3] for row in events] == [
        "tool.started",
        "tool.started",
        "tool.finished",
        "tool.finished",
    ]
    assert len({row[1] for row in events}) == 2
    (run,) = runs
    assert {json.loads(row[7])["invocation_id"] for row in events} == {run[0]}
    assert run[1:3] == ("quality.run-checks", "succeeded")
    assert json.loads(run[-1])["tool"] == "pipeline"
    child = json.loads(events[2][-1])
    assert child["tenant"] == "example" and child["namespace"] == "preview"
    assert child["services"] == ["web"] and child["read_only"]
    assert child["exit_code"] == 0 and not json.loads(events[3][-1])["read_only"]
    assert "private-text" not in repr(recorded)
    assert task_audit.current_invocation_id() is None


def test_failure_does_not_record_command_or_output(recorded):
    events, runs = recorded
    tools = TaskCollection("quality")

    @tools.task(tool="other", action="check", read_only=False, target="stack")
    def broken(_ctx, tenant, stack, config=CONFIG):
        raise subprocess.CalledProcessError(
            13, ["hidden-command"], output="private-stdout", stderr="private-stderr"
        )

    with pytest.raises(subprocess.CalledProcessError) as error:
        broken(Context(), "example", "kind-cluster")
    assert error.value.returncode == 13
    assert runs[0][2] == "failed"
    payload = json.loads(events[-1][-1])
    assert payload["stack"] == "kind-cluster" and payload["tenant"] == "example"
    assert payload["exit_code"] == 13 and payload["error_type"] == "CalledProcessError"
    assert "private-" not in repr(recorded) and "hidden-command" not in repr(recorded)


def test_native_invoke_failure(recorded):
    tools = TaskCollection("quality")

    @tools.task(tool="sh", action="verify", read_only=True)
    def verify(ctx):
        ctx.run("exit 7", hide=True, in_stream=False)

    with pytest.raises(UnexpectedExit):
        verify(Context())
    assert json.loads(recorded[0][-1][-1])["exit_code"] == 7


def test_invalid_target_cannot_run_and_is_audited(recorded):
    tools = TaskCollection("quality")

    @tools.task(tool="example", action="check", read_only=True, target="service")
    def check(_ctx, environment, service, config=CONFIG):
        pytest.fail("unexpected tool execution")

    with pytest.raises(ValueError):
        check(Context(), "preview", "missing")
    assert json.loads(recorded[0][-1][-1])["failure_stage"] == "validation"
    assert recorded[1][0][2] == "failed"


def test_plain_tool_needs_no_config_database_or_git(monkeypatch):
    for name in ("ARRANGER_METADATA_WRITER_URL", "ARRANGER_CONFIG"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setattr(
        subprocess, "run", lambda *a, **kw: pytest.fail("unexpected subprocess")
    )
    tools = TaskCollection("quality")

    @tools.task(tool="sample", action="check", read_only=True)
    def check(_ctx, count=3):
        return count

    assert check(Context()) == 3
    with pytest.raises(ValueError, match="Duplicate task"):
        tools.task(tool="jq", action="run", read_only=True, name="check")(
            lambda ctx: None
        )


def test_reject_ambiguous_registration(monkeypatch):
    tools = TaskCollection("quality")
    with pytest.raises(ValueError, match="environment"):
        tools.task(tool="jq", action="check", read_only=True, target="service")(
            lambda ctx: None
        )
    with pytest.raises(ValueError, match="boolean"):
        tools.task(tool="jq", action="check", read_only="false")
    with pytest.raises(ValueError, match="Invalid"):
        tools.task(tool="jq --arg token", action="check", read_only=True)
    with pytest.raises(ValueError, match="Duplicate task collection"):
        _collection(TaskCollection("tf"))
    monkeypatch.setenv("ARRANGER_TASKS", "wrong")
    with pytest.raises(ValueError, match="module:collection"):
        main()


def test_task_does_not_depend_on_view_availability(monkeypatch, tmp_path):
    monkeypatch.setenv("ARRANGER_METADATA_WRITER_URL", "postgresql://localhost/demo")
    monkeypatch.setenv("ARRANGER_METADATA_SPOOL_DIR", str(tmp_path))
    monkeypatch.delenv("ARRANGER_TASK_AUDIT", raising=False)

    def unavailable():
        raise OSError("private connection information")

    for module in (journal, task_audit):
        monkeypatch.setattr(module, "connect", unavailable)
    tools = TaskCollection("quality")

    @tools.task(tool="jq", action="run", read_only=True)
    def inspect_data(_ctx):
        return 42

    with pytest.warns(UserWarning) as warnings:
        assert inspect_data(Context()) == 42
    assert len(list(tmp_path.rglob("*.json"))) == 2
    assert all("private connection" not in str(item.message) for item in warnings)
