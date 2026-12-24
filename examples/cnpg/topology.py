"""Read the locally deployed CNPG demo and publish only its topology and readiness."""

import argparse
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import subprocess
import time
from urllib.parse import urlsplit


def kubectl(kubeconfig, *args):
    return subprocess.check_output(
        [
            "kubectl",
            "--kubeconfig",
            str(kubeconfig),
            "--context",
            f"kind-{os.environ.get('ARRANGER_CNPG_CLUSTER', 'arranger-cnpg')}",
            "--request-timeout=3s",
            *args,
        ],
        text=True,
        stderr=subprocess.DEVNULL,
        timeout=5,
    )


def resource(kubeconfig, namespace, name):
    args = ("-n", namespace) if namespace else ()
    result = kubectl(kubeconfig, *args, "get", name, "--ignore-not-found", "-o", "json")
    return json.loads(result) if result.strip() else {}


def ready(obj):
    return any(
        condition["type"] == "Ready" and condition["status"] == "True"
        for condition in obj.get("status", {}).get("conditions", [])
    )


def deployment_status(obj):
    desired = obj.get("spec", {}).get("replicas", 0)
    status = obj.get("status", {})
    available = status.get("availableReplicas", 0)
    current = status.get("observedGeneration") == obj.get("metadata", {}).get(
        "generation"
    )
    updated = status.get("updatedReplicas", 0)
    return {
        "ready": bool(
            obj and desired and current and available == desired and updated == desired
        ),
        "available": available,
        "desired": desired,
        "present": bool(obj),
    }


def snapshot(kubeconfig):
    nodes = json.loads(kubectl(kubeconfig, "get", "nodes", "-o", "json"))["items"]
    operator = resource(
        kubeconfig, "cnpg-system", "deployment/cnpg-helm-cloudnative-pg"
    ) or resource(kubeconfig, "cnpg-system", "deployment/cnpg-controller-manager")
    containers = (
        operator.get("spec", {})
        .get("template", {})
        .get("spec", {})
        .get("containers", [])
    )
    operator_image = next(
        (
            container.get("image", "")
            for container in containers
            if container["name"] == "manager"
        ),
        "",
    )
    crd = resource(kubeconfig, "", "crd/clusters.postgresql.cnpg.io")
    established = any(
        condition["type"] == "Established" and condition["status"] == "True"
        for condition in crd.get("status", {}).get("conditions", [])
    )
    environments = []
    for env in ("preview", "review"):
        db = resource(kubeconfig, env, "clusters.postgresql.cnpg.io/postgres")
        volumes = json.loads(
            kubectl(
                kubeconfig,
                "-n",
                env,
                "get",
                "pvc",
                "-l",
                "cnpg.io/cluster=postgres",
                "-o",
                "json",
            )
        )["items"]
        bound = sum(
            claim.get("status", {}).get("phase") == "Bound" for claim in volumes
        )
        database = {
            "ready": ready(db) and bound > 0,
            "present": bool(db),
            "primary": db.get("status", {}).get("currentPrimary"),
            "boundVolumes": bound,
            "storage": db.get("spec", {}).get("storage", {}).get("size"),
        }
        app = deployment_status(resource(kubeconfig, env, "deployment/release-board"))
        environments.append({"name": env, "database": database, "application": app})

    version = next(
        (node["status"]["nodeInfo"]["kubeletVersion"] for node in nodes), None
    )
    ready_nodes = sum(ready(node) for node in nodes)
    operator_status = deployment_status(operator)
    return {
        "cluster": {
            "ready": bool(nodes) and ready_nodes == len(nodes),
            "present": bool(nodes),
            "version": version,
            "readyNodes": ready_nodes,
            "nodes": len(nodes),
        },
        "operator": {
            **operator_status,
            "ready": established and operator_status["ready"],
            "version": operator_image.rsplit(":", 1)[-1] if operator_image else None,
            "crdEstablished": established,
        },
        "environments": environments,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("kubeconfig", type=Path)
    parser.add_argument("snapshot", type=Path)
    parser.add_argument("--watch", action="store_true")
    args = parser.parse_args()
    endpoint = urlsplit(
        kubectl(
            args.kubeconfig,
            "config",
            "view",
            "--minify",
            "-o",
            "jsonpath={.clusters[0].cluster.server}",
        )
    )
    if endpoint.scheme != "https" or endpoint.hostname != "127.0.0.1":
        parser.error("Expected the loopback kind cluster created by the CNPG demo.")

    while True:
        try:
            current = snapshot(args.kubeconfig)
        except (subprocess.SubprocessError, ValueError, KeyError):
            if not args.watch:
                raise
            current = {"error": "Could not read the local demo cluster."}
        current["checkedAt"] = datetime.now(timezone.utc).isoformat()
        pending = args.snapshot.with_suffix(".tmp")
        pending.write_text(json.dumps(current) + "\n")
        pending.replace(args.snapshot)
        if not args.watch:
            break
        time.sleep(10)


if __name__ == "__main__":
    main()
