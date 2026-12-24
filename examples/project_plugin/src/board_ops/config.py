from arranger_conf import BasicK8sConf, BasicServiceConf, BasicTfConf


class TfConf:
    class Demo(BasicTfConf):
        CLUSTER = "shared"
        ALL_STACKS = ["state-record"]
        BACKEND = {"local": {"path": "terraform.tfstate"}}
        STATE_RECORDS = [{"name": "inventory", "value": "initial"}]


class SharedDefaults(BasicK8sConf):
    TENANT = "demo"
    ALL_SERVICES = ["web"]

    class WebService(BasicServiceConf):
        IMAGE = "nginx:1.28-alpine"
        REPLICAS = 1


class K8sConf:
    class Preview(SharedDefaults):
        pass

    class Review(SharedDefaults):
        class WebService(SharedDefaults.WebService):
            REPLICAS = 2
