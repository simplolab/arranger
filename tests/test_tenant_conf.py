from pathlib import Path
import json

import pytest

from arranger_conf import BasicTfConf
from arranger_core.configuration import ByTenant, ProjectConfig, StackOutput
from arranger_core.context import load_project
from arranger_cdktn.arranger_terraform_stacks.basic_stack import BasicStack
from arranger_cdktn.lifecycle import synthesize
from arranger_metadata.catalog import catalog_rows

EXAMPLES = Path(__file__).parents[1] / "examples"


class RecordStack(BasicStack):
    def __init__(self, scope, ns, config):
        super().__init__(scope, ns, config)
        self.data_record(ns, self.config.VALUE)


class BlueRecordStack(RecordStack):
    pass


class TfConf:
    class Defaults(BasicTfConf):
        BACKEND = {"local": {"path": "terraform.tfstate"}}
        VALID_STACKS = {
            **BasicTfConf.VALID_STACKS,
            "custom-stack": {
                "module": __name__,
                "class_name": "RecordStack",
                "description": "A test stack",
                "depends_on": ["state-record"],
            },
        }
        STATE_RECORDS = [{"name": "inventory", "value": "initial"}]

    class Blue(Defaults):
        ALL_STACKS = ["custom-stack", "state-record"]
        VALUE = "blue-only"

    class Green(Defaults):
        ALL_STACKS = ["state-record", "custom-stack"]
        VALUE = "green-only"


def test_nested_tenant_settings_drive_the_actual_stack(tmp_path):
    project = ProjectConfig.from_tf_conf(TfConf).resolve()
    assert [tenant.name for tenant in project.tenants] == ["blue", "green"]
    for tenant, implementation in [
        (TfConf.Blue, BlueRecordStack),
        (TfConf.Green, RecordStack),
    ]:
        base, selected = project.stack_order(tenant.TENANT, "custom-stack")
        assert base.name == "state-record"
        assert selected.construct is implementation
        assert selected.tf_conf is tenant
        doc = json.loads(synthesize(selected, tmp_path).read_text())
        assert doc["terraform"]["backend"] == tenant.BACKEND
        assert (
            doc["resource"]["terraform_data"]["custom-stack"]["input"]["value"]
            == tenant.VALUE
        )
    assert "blue-only" not in json.dumps(project.inventory())
    rows = catalog_rows(project)["terraform_stack"]
    assert next(row for row in rows if row[0] == "custom-stack")[3] == "A test stack"


def test_standalone_tf_conf_matches_combined_project():
    standalone = load_project(str(EXAMPLES / "arranger_cdktf_conf.py"))
    combined = load_project(str(EXAMPLES / "project.py"))
    assert standalone.inventory()["stacks"] == combined.inventory()["stacks"]
    assert not standalone.services
    assert [s.name for s in standalone.stacks] == [
        "state-record",
        "network-plan",
        "local-module",
    ]
    assert standalone.stacks[0].tf_conf.TENANT == "example"


def test_allowlist_is_checked_before_implementation_lookup():
    class Local:
        class One(BasicTfConf):
            ALL_STACKS = ["state-record"]

    tenant = ByTenant(ProjectConfig.from_tf_conf(Local), "one")
    with pytest.raises(ValueError, match="outside the allowlist"):
        tenant.stack("local-module")
    Local.One.ALL_STACKS = ["unknown"]
    with pytest.raises(ValueError, match="missing from VALID_STACKS"):
        ProjectConfig.from_tf_conf(Local).resolve()
    Local.One.ALL_STACKS = ["state-record", "state-record"]
    with pytest.raises(ValueError, match="Duplicate stack"):
        ProjectConfig.from_tf_conf(Local).resolve()


def test_outputs_are_bound_only_for_the_consumer(tmp_path):
    project = load_project(str(EXAMPLES / "layered_project.py"))
    cluster, app = project.stack_order("example", "kubernetes-app")
    assert app.tf_conf is cluster.tf_conf
    synthesize(app, tmp_path)
    assert app.tf_conf.WORKLOADS == ()
    assert not hasattr(cluster.tf_conf, "KUBERNETES_CONFIG_PATH")

    class Invalid:
        class One(BasicTfConf):
            ALL_STACKS = ["kind-cluster", "kubernetes-app"]
            STACK_INPUTS = {
                "kubernetes-app": {
                    "BACKEND": StackOutput("kind-cluster", "context_name")
                }
            }

    with pytest.raises(ValueError, match="conflicting input"):
        ProjectConfig.from_tf_conf(Invalid)


def test_class_only_tenant_inherits_defaults_and_supports_explicit_names():
    class Local:
        class Defaults(BasicTfConf):
            CLUSTER = "shared"

        class West(Defaults):
            TENANT = "west-coast"
            ALL_STACKS = []

        class East(Defaults):
            ALL_STACKS = ["state-record"]

    project = ProjectConfig.from_tf_conf(Local).resolve()
    assert [tenant.name for tenant in project.tenants] == ["west-coast", "east"]
    assert [cluster.name for cluster in project.clusters] == ["shared"]
    assert [stack.tenant for stack in project.stacks] == ["east"]
