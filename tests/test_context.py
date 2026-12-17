from dataclasses import replace
import json
from pathlib import Path

import pytest

from arranger_core.context import Project, Tenant, load_project
from arranger_core.network import Network, VNetRegistry

ROOT = Path(__file__).parents[1]


def test_examples_have_complete_context():
    project = load_project(str(ROOT / "examples/project.py"))
    inventory = project.inventory()
    assert [tenant["name"] for tenant in inventory["tenants"]] == ["example"]
    assert len(inventory["stacks"]) == 3
    assert len(inventory["services"]) == 3
    assert "parameters" not in json.dumps(inventory)
    assert project.environment("sandbox").namespace == "sandbox"


def test_rejects_invalid_dependencies_and_duplicates():
    project = load_project(str(ROOT / "examples/project.py"))
    service = project.services[0]
    with pytest.raises(ValueError, match="Duplicate service"):
        replace(project, services=(*project.services, service))
    with pytest.raises(ValueError, match="Unknown service dependency"):
        replace(project, services=(replace(service, dependencies=("missing",)),))
    with pytest.raises(ValueError, match="dependency cycle"):
        replace(project, services=(replace(service, dependencies=(service.name,)),))


def test_loads_a_config_file_outside_the_repository(tmp_path):
    (tmp_path / "declared.py").write_text(
        "from arranger_core.context import Project, Tenant\n"
        "PROJECT = Project(tenants=(Tenant('separate'),))\n"
    )
    config = tmp_path / "settings.py"
    config.write_text("from declared import PROJECT\n")
    assert load_project(str(config)) == Project(tenants=(Tenant("separate"),))


def test_subnets_are_contained_and_distinct():
    registry = VNetRegistry(Network("example", "192.0.2.0/24"))
    registry.register(Network("first", "192.0.2.0/26"))
    with pytest.raises(ValueError, match="overlaps"):
        registry.register(Network("overlapping", "192.0.2.32/27"))
    with pytest.raises(ValueError, match="is not in"):
        registry.register(Network("other", "198.51.100.0/24"))
