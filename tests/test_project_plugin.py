from __future__ import annotations

from importlib.metadata import EntryPoint
from pathlib import Path
from unittest.mock import Mock
import sys

from invoke import Context
import pytest

from arranger_core.context import load_project, project_scope
from arranger_tasks import ProjectPlugin, TaskCollection, TaskTarget, main, plugins

EXAMPLES = Path(__file__).parents[1] / "examples"


@pytest.fixture
def project(monkeypatch):
    for name in ("ARRANGER_CONFIG", "ARRANGER_TASKS", "ARRANGER_METADATA_WRITER_URL"):
        monkeypatch.delenv(name, raising=False)
    return load_project(str(EXAMPLES / "context_project.py"))


def test_installed_project_shares_config_with_builtins_and_releases_scope(
    project, monkeypatch, capsys
):
    monkeypatch.syspath_prepend(str(EXAMPLES / "project_plugin/src"))
    entry = EntryPoint(name="board", group="arranger.projects", value="board_ops:app")
    monkeypatch.setattr(
        plugins,
        "entry_points",
        lambda *, group: [entry] if group == entry.group else [],
    )
    monkeypatch.setattr(sys, "argv", ["arranger", "tf.list-tenants"])
    main()
    assert '"demo"' in capsys.readouterr().out
    with pytest.raises(ValueError, match="ARRANGER_CONFIG"):
        load_project()


def test_no_guessing_or_importing_conflicting_projects(monkeypatch):
    entries = [Mock(), Mock()]
    entries[0].name, entries[1].name = "one", "two"
    monkeypatch.setattr(plugins, "entry_points", lambda **kw: entries)
    with pytest.raises(ValueError, match="Multiple Arranger projects"):
        plugins.installed_project()
    for item in entries:
        item.load.assert_not_called()
    entries.pop()
    with pytest.raises(TypeError, match="ProjectPlugin"):
        plugins.installed_project()


def test_explicit_config_keeps_legacy_cli(project, monkeypatch, capsys):
    monkeypatch.setenv("ARRANGER_CONFIG", str(EXAMPLES / "context_project.py"))
    monkeypatch.setattr(
        plugins, "entry_points", lambda **kw: pytest.fail("unexpected plugin import")
    )
    monkeypatch.setattr(sys, "argv", ["arranger", "tf.list-tenants"])
    main()
    assert '"example"' in capsys.readouterr().out


def test_scopes_restore_even_on_error(project):
    second = load_project(str(EXAMPLES / "layered_project.py"))
    with project_scope(project):
        with pytest.raises(ValueError, match="override"):
            with project_scope(second):
                assert load_project() is second
                load_project("another.py")
        assert load_project() is project
    with pytest.raises(ValueError, match="ARRANGER_CONFIG"):
        load_project()


def test_typed_target_nested_tasks_and_metadata(project):
    tools = TaskCollection("quality")

    @tools.task(tool="check", action="env", target="environment", read_only=True)
    def inspect_env(ctx, *, target: TaskTarget):
        return target

    @tools.task(tool="check", action="service", target="service", read_only=True)
    def inspect_service(ctx, minimum=1, *, target: TaskTarget):
        env = inspect_env(ctx, environment=target.environment.name)
        assert env.project is target.project is project
        assert env.tenant is target.tenant and env.environment is target.environment
        assert target.service.parameters["replicas"] >= minimum
        return target

    @tools.task(tool="check", action="stack", target="stack", read_only=True)
    def inspect_stack(ctx, *, target: TaskTarget):
        return target

    with project_scope(project):
        result = inspect_service(
            Context(), environment="review", service="web", minimum=2
        )
        assert result.tenant.cluster == "shared"
        assert result.metadata() == {
            "tenant": "example",
            "environment": "review",
            "namespace": "review",
            "services": ["web"],
        }
        assert (
            inspect_stack(Context(), tenant="example", stack="state-record").stack.name
            == "state-record"
        )
        with pytest.raises(ValueError, match="single service"):
            inspect_service(Context(), environment="preview", service="all-services")
        with pytest.raises(ValueError, match="Unknown service"):
            inspect_service(Context(), environment="preview", service="missing")


def test_invalid_plugin_and_selector_collisions(project):
    tools = TaskCollection("quality")
    with pytest.raises(ValueError, match="already supplies"):

        @tools.task(tool="check", action="check", target="service", read_only=True)
        def invalid(ctx, service, *, target: TaskTarget):
            pass

    with pytest.raises(ValueError, match="Duplicate task collection"):
        ProjectPlugin(project, (tools, tools)).run()
    with pytest.raises(ValueError, match="named Invoke"):
        ProjectPlugin(project, (TaskCollection(),)).run()
