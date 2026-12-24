"""Tenant classes inherit the stack catalog and shared infrastructure settings."""

from arranger_cdktn.registry import VALID_STACKS


class BasicTfConf:
    """Subclass inside TfConf. Set ALL_STACKS on each concrete tenant."""

    VALID_STACKS = VALID_STACKS
    TENANT: str
    ALL_STACKS = None
    DESCRIPTION = ""
    CLUSTER = None
    BACKEND = {}
    STACK_DEPENDENCIES = {}
    STACK_INPUTS = {}
    STACK_ENVIRONMENTS = {}
    K8S_OPERATOR_STACK_CONFIG = {}
    PREVENT_DESTROY = False
    WORKLOADS = ()

    def __init_subclass__(cls, **kwargs):
        super().__init_subclass__(**kwargs)
        if "TENANT" not in vars(cls):
            cls.TENANT = cls.__name__.lower()
