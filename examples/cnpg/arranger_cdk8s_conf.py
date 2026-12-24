"""Kubernetes environment registry."""

from .arranger_cdk8s_conf_lib import DemoCluster


class K8sConf:
    class Preview(DemoCluster):
        ALL_SERVICES = ["postgres", "release-board"]

    class Review(Preview):
        class ReleaseBoard(DemoCluster.ReleaseBoard):
            REPLICAS = 2
