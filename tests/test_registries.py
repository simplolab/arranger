"""Registry, allowlist and per-service chart contracts."""

from dataclasses import replace
from pathlib import Path
import subprocess
import sys

import pytest
import yaml

from arranger_cdk8s.manifests import generate, service_charts
from arranger_core.configuration import ProjectConfig, StackConfig, TenantConfig
from arranger_core.context import load_project
from arranger_core.registry import ConstructDefinition, Registries
from arranger_metadata.catalog import catalog_rows

ROOT = Path(__file__).parents[1]
CONFIG = str(ROOT / "examples/project.py")


def test_catalog_loads_only_selected_implementations():
    subprocess.run(
        [
            sys.executable,
            "-c",
            """
import sys
from arranger_core.registry import builtin_registries
catalog = builtin_registries()
assert "cdk8s" not in sys.modules and "cdktn" not in sys.modules
web = catalog.services["web"].implementation("preview")
assert web.__module__ == "arranger_cdk8s.arranger_services.web"
assert "arranger_cdk8s.arranger_services.worker" not in sys.modules
assert "cdktn" not in sys.modules
""",
        ],
        check=True,
    )


class ExampleStack:
    pass


class WestCoastExampleStack(ExampleStack):
    pass


def test_scope_lookup_and_explicit_override():
    entry = ConstructDefinition(f"{__name__}:ExampleStack")
    assert entry.implementation("west-coast") is WestCoastExampleStack
    assert entry.implementation("other") is ExampleStack
    override = replace(entry, implementations={"west-coast": ExampleStack})
    assert override.implementation("west-coast") is ExampleStack
    with pytest.raises(ValueError, match="Missing construct class"):
        ConstructDefinition(f"{__name__}:Missing").implementation("example")


def test_registered_and_configured_dependencies_share_the_tenant_graph():
    base = ConstructDefinition(ExampleStack)
    app = replace(base, depends_on=("network",))
    catalog = Registries({"network": base, "database": base, "app": app}, {})
    tenant = TenantConfig(
        "example",
        stacks=("app", "database", "network"),
        stack_settings={"app": StackConfig(dependencies=("database", "network"))},
    )
    project = ProjectConfig(tenants=(tenant,)).resolve(catalog)
    assert project.stack("example", "app").dependencies == ("network", "database")
    assert [s.name for s in project.stack_order("example", "app")] == [
        "network",
        "database",
        "app",
    ]
    with pytest.raises(ValueError, match="Unknown stack dependency"):
        ProjectConfig(tenants=(replace(tenant, stacks=("app", "database")),)).resolve(
            catalog
        )
    cycle = replace(
        catalog,
        stacks={**catalog.stacks, "network": replace(base, depends_on=("app",))},
    )
    with pytest.raises(ValueError, match="dependency cycle"):
        ProjectConfig(tenants=(tenant,)).resolve(cycle)


def test_one_chart_and_file_per_service_and_selection_only_bundle(tmp_path):
    project = load_project(CONFIG)
    env = project.environment("sandbox")
    charts = service_charts(env, project.services_for(env.name))
    assert [chart.node.id for chart in charts] == ["web", "worker", "scheduled"]
    combined = generate(project, env.name, ("all-services",), tmp_path)
    directory = combined.parent / env.name
    assert {p.name for p in directory.iterdir()} == {
        f"{c.node.id}.k8s.yaml" for c in charts
    }
    expected = []
    for chart in charts:
        part = directory / f"{chart.node.id}.k8s.yaml"
        docs = list(yaml.safe_load_all(part.read_text()))
        assert docs == chart.to_json()
        expected.extend(docs)
    assert list(yaml.safe_load_all(combined.read_text())) == expected
    generate(project, env.name, ("all-ui",), tmp_path)
    assert list(yaml.safe_load_all(combined.read_text())) == charts[0].to_json()
    assert [s.name for s in project.services_for(env.name, ("all-core",))] == [
        "worker",
        "scheduled",
    ]
    assert [
        s.name for s in project.services_for(env.name, ("scheduled", "web", "web"))
    ] == ["scheduled", "web"]
    with pytest.raises(ValueError, match="on its own"):
        project.services_for(env.name, ("all-core", "web"))
    with pytest.raises(ValueError, match="Invalid members"):
        replace(
            project,
            environments=(replace(env, service_groups={"all-core": ("unknown",)}),),
        )
    with pytest.raises(ValueError, match="ambiguous"):
        replace(
            project,
            environments=(replace(env, service_groups={"web": ("scheduled",)}),),
        )
    with pytest.raises(ValueError, match="different environment"):
        service_charts(replace(env, name="other"), project.services)


def test_view_sources_link_to_each_implementation():
    project = load_project(CONFIG)
    rows = catalog_rows(project)
    sources = [row[9] for row in rows["service"]] + [
        row[8] for row in rows["terraform_stack"]
    ]
    assert len(set(sources)) == 6
    assert all((ROOT / path).is_file() for path in sources)
    custom = replace(project.services[0], construct=ExampleStack)
    modified = replace(project, services=(custom, *project.services[1:]))
    assert catalog_rows(modified)["service"][0][9] is None


def test_services_cannot_claim_the_same_object(tmp_path):
    from arranger_cdk8s.arranger_services._basic_service import BasicService

    class SharedSettings(BasicService):
        def __init__(self, scope, config):
            super().__init__(scope, config)
            self.object("shared", "v1", "ConfigMap", {"data": {}})

    project = load_project(CONFIG)
    services = tuple(replace(s, construct=SharedSettings) for s in project.services)
    with pytest.raises(ValueError, match="Duplicate ConfigMap 'shared'"):
        generate(replace(project, services=services), "sandbox", (), tmp_path)
    assert not list(tmp_path.iterdir())
