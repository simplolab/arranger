"""One local cluster with separate database and application charts per stand."""

from arranger_core.configuration import ProjectConfig
from arranger_core.registry import ConstructDefinition, Registries, builtin_registries

builtins = builtin_registries()
REGISTRIES = Registries(
    stacks=builtins.stacks,
    services={
        **builtins.services,
        "release-board": ConstructDefinition(
            "cnpg.release_board:ReleaseBoard",
            {"replicas": 1},
        ),
    },
)
from cnpg.arranger_cdktf_conf import TfConf
from cnpg.arranger_conf import ArrangerConf
from cnpg.arranger_cdk8s_conf import K8sConf

PROJECT = ProjectConfig.from_conf(
    TfConf, K8sConf, arranger_conf=ArrangerConf, registries=REGISTRIES
).resolve(REGISTRIES)
