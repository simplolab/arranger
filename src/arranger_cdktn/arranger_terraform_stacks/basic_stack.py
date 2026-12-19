from cdktn import (
    TerraformOutput,
    TerraformResource,
    TerraformResourceLifecycle,
    TerraformStack,
)
from constructs import Construct

from arranger_core.context import Stack, check_name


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
