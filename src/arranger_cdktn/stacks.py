"""Reusable Terraform stack classes for built-in resources and modules."""

from cdktn import (
    TerraformHclModule,
    TerraformOutput,
    TerraformResource,
    TerraformResourceLifecycle,
    TerraformStack,
)
from constructs import Construct

from arranger_core.context import Stack, check_name
from arranger_core.network import Network, VNetRegistry


class BasicStack(TerraformStack):
    """The provider-independent part of Arranger's stack contract."""

    def __init__(self, scope: Construct, config: Stack):
        super().__init__(scope, config.name)
        self.config = config
        if config.backend:
            self.add_override("terraform.backend", config.backend)

    def resource_name(self, object_type: str) -> str:
        return f"{self.config.name}-{object_type}-{self.config.tenant}"

    def lifecycle_policy(
        self,
        *,
        ignore_changes: list[str] | None = None,
        create_before_destroy: bool | None = None,
    ) -> TerraformResourceLifecycle:
        return TerraformResourceLifecycle(
            ignore_changes=ignore_changes,
            create_before_destroy=create_before_destroy,
            prevent_destroy=self.config.prevent_destroy,
        )

    def data_record(
        self, name: str, value, source: TerraformResource | None = None
    ) -> TerraformResource:
        check_name(name)
        inputs = {"value": value}
        if source is not None:
            inputs["source_id"] = source.get_string_attribute("id")
        resource = TerraformResource(
            self,
            name,
            terraform_resource_type="terraform_data",
            lifecycle=self.lifecycle_policy(),
        )
        resource.add_override("input", inputs)
        TerraformOutput(self, name + "-id", value=resource.get_string_attribute("id"))
        return resource


class DataStack(BasicStack):
    """Record named values and dependencies using Terraform's built-in resource."""

    def __init__(self, scope: Construct, config: Stack):
        super().__init__(scope, config)
        records = config.parameters["records"]
        resources: dict[str, TerraformResource] = {}
        for record in records:
            name = record["name"]
            check_name(name)
            if name in resources:
                raise ValueError(f"Duplicate Terraform data record {name!r}.")
            source = record["source"] if "source" in record else None
            if source is not None and source not in resources:
                raise ValueError(
                    f"Data record {name!r} must follow its source {source!r}."
                )
            resources[name] = self.data_record(
                name,
                record["value"],
                resources[source] if source is not None else None,
            )


class NetworkPlanStack(BasicStack):
    """Describe validated networks using the built-in Terraform data resource."""

    def __init__(self, scope: Construct, config: Stack):
        super().__init__(scope, config)
        network = Network(config.name, config.parameters["cidr"])
        registry = VNetRegistry(network)
        parent = self.data_record("network", network.cidr)
        for row in config.parameters["subnets"]:
            subnet = Network(row["name"], row["cidr"])
            registry.register(subnet)
            self.data_record(subnet.name, subnet.cidr, parent)


class ModuleStack(BasicStack):
    """Select an ordinary Terraform module and its variables from configuration."""

    def __init__(self, scope: Construct, config: Stack):
        super().__init__(scope, config)
        TerraformHclModule(
            self,
            "module",
            source=config.parameters["source"],
            variables=config.parameters["variables"],
        )
