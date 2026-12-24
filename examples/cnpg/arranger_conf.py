"""Tenant registry and environment ownership."""

from .arranger_cdktf_conf import TfConf


class ArrangerConf:
    TENANTS = {
        "demo": {
            "cluster_name": TfConf.Demo.CLUSTER,
            "description": "Local CNPG demonstration",
            "environments": ["preview", "review"],
        }
    }
