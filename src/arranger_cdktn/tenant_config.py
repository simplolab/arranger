"""Bind per-run outputs without modifying the tenant's shared settings."""

from arranger_conf import BasicTfConf
from arranger_core.context import Stack

# Translate parameter names only for projects using the earlier Stack API.
_LEGACY_FIELDS = {
    "records": "STATE_RECORDS",
    "node_image": "KIND_NODE_IMAGE",
    "cidr": "NETWORK_CIDR",
    "subnets": "NETWORK_SUBNETS",
    "source": "MODULE_SOURCE",
    "variables": "MODULE_VARIABLES",
    "config_path": "KUBERNETES_CONFIG_PATH",
    "config_context": "KUBERNETES_CONFIG_CONTEXT",
}


def stack_config(stack: Stack) -> type[BasicTfConf]:
    if stack.tf_conf is None:
        fields = {
            _LEGACY_FIELDS.get(key, key): value
            for key, value in stack.parameters.items()
        }
        fields.update(
            TENANT=stack.tenant,
            CLUSTER=stack.cluster,
            BACKEND=stack.backend,
            PREVENT_DESTROY=stack.prevent_destroy,
            ALL_STACKS=[stack.name],
            WORKLOADS=stack.workloads,
        )
        return type("LegacyTenant", (BasicTfConf,), fields)
    if not stack.parameters and not stack.workloads:
        return stack.tf_conf
    # Bind outputs and resolved services to this run without modifying shared tenant classes.
    return type(
        stack.tf_conf.__name__,
        (stack.tf_conf,),
        {
            **stack.parameters,
            "TENANT": stack.tenant,
            "WORKLOADS": stack.workloads,
        },
    )
