"""Verify the board is writable, durable across rollout and isolated by namespace."""

from contextlib import contextmanager
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import time
from urllib.request import build_opener, ProxyHandler, Request
from uuid import uuid4


@contextmanager
def board(kube, namespace):
    with tempfile.TemporaryFile(mode="w+t") as log:
        proc = subprocess.Popen(
            [
                *kube,
                "-n",
                namespace,
                "port-forward",
                "--address",
                "127.0.0.1",
                "service/release-board",
                ":8080",
            ],
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            for _ in range(120):
                log.seek(0)
                output = log.read()
                match = re.search(r"Forwarding from 127\.0\.0\.1:(\d+)", output)
                if match:
                    yield "http://127.0.0.1:" + match[1]
                    return
                if proc.poll() is not None:
                    break
                time.sleep(0.25)
            raise RuntimeError(output)
        finally:
            proc.terminate()
            proc.wait(timeout=10)


def run(kube):
    opener = build_opener(ProxyHandler({}))

    def releases(origin, name=None):
        data = json.dumps({"name": name}).encode() if name else None
        request = Request(
            origin + "/api/releases",
            data=data,
            headers={"Content-Type": "application/json"},
        )
        with opener.open(request, timeout=10) as response:
            assert response.status == (201 if name else 200)
            return json.load(response)

    name = "demo-" + uuid4().hex[:8]
    with board(kube, "preview") as preview, board(kube, "review") as review:
        with opener.open(preview, timeout=10) as page:
            assert b"Release Board" in page.read()
        row = releases(preview, name)
        assert row in releases(preview)["releases"]
        assert all(record["name"] != name for record in releases(review)["releases"])
    subprocess.run(
        [*kube, "-n", "preview", "rollout", "restart", "deployment/release-board"],
        check=True,
    )
    subprocess.run(
        [
            *kube,
            "-n",
            "preview",
            "rollout",
            "status",
            "deployment/release-board",
            "--timeout=240s",
        ],
        check=True,
    )
    with board(kube, "preview") as preview:
        assert row in releases(preview)["releases"]
    print("Release survived the application rollout and stayed in preview.")


if __name__ == "__main__":
    output = Path(sys.argv[1] if len(sys.argv) > 1 else "out/cnpg").resolve()
    kubeconfig = output / "terraform/demo/kind-cluster/kubeconfig"
    run(
        [
            "kubectl",
            "--kubeconfig",
            str(kubeconfig),
            "--context",
            "kind-" + os.getenv("ARRANGER_CNPG_CLUSTER", "arranger-cnpg"),
        ]
    )
