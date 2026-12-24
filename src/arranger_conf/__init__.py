"""Configuration bases for project-owned registries."""

from .basic_cdk8s_conf import BasicK8sConf, BasicServiceConf
from .basic_cdktf_conf import BasicTfConf

__all__ = ["BasicK8sConf", "BasicServiceConf", "BasicTfConf"]
