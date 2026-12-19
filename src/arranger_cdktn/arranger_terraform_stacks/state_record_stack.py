from cdktn import TerraformResource
from constructs import Construct

from arranger_conf import BasicTfConf
from arranger_core.context import check_name

from .basic_stack import BasicStack


class DataStack(BasicStack):
    """Record named values and dependencies using Terraform's built-in resource."""

    def __init__(self, scope: Construct, ns: str, config: type[BasicTfConf]):
        super().__init__(scope, ns, config)
        records = self.config.STATE_RECORDS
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
