from cdktn import (
    TerraformOutput,
    TerraformResource,
    TerraformResourceLifecycle,
    TerraformStack,
)
from constructs import Construct

from arranger_conf import BasicTfConf
from arranger_core.context import check_name


class BasicStack(TerraformStack):
    """The provider-independent part of Arranger's stack contract."""

    def __init__(self, scope: Construct, ns: str, config: type[BasicTfConf]):
        super().__init__(scope, ns)
        self.ns = ns
        self.config = config
        if config.BACKEND:
            self.add_override("terraform.backend", config.BACKEND)

    def _name(self, object_type: str) -> str:
        return f"{self.ns}-{object_type}-{self.config.TENANT}"

    def resource_name(self, object_type: str) -> str:
        return self._name(object_type)

    def lifecycle_policy(
        self,
        *,
        ignore_changes: list[str] | None = None,
        create_before_destroy: bool | None = None,
    ) -> TerraformResourceLifecycle:
        return TerraformResourceLifecycle(
            ignore_changes=ignore_changes,
            create_before_destroy=create_before_destroy,
            prevent_destroy=self.config.PREVENT_DESTROY,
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
