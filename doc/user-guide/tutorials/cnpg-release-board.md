# Release Board on CloudNativePG

Release Board is a small web application that stores release records in
PostgreSQL. The demo has four layers.

| Layer | Owner | What it creates |
| --- | --- | --- |
| Kubernetes | Arranger Terraform stack | A local kind cluster |
| Database operator | CloudNativePG 1.31.0 | A reconciler and the PostgreSQL CRDs |
| Database | Arranger CDK8s `postgres` chart | A PostgreSQL cluster, persistent volume and app credentials in each namespace |
| Web application | Arranger CDK8s `release-board` chart | A Release Board deployment and ClusterIP service in each namespace |

[`TfConf.Demo.ALL_STACKS`](../../../examples/cnpg_project.py) selects the
cluster stack. Both environments enable `postgres` and `release-board`.
Review sets the web deployment to two replicas. Each environment has its own
database and PVC. Both databases use a single PostgreSQL instance.

## Run locally

Use Python 3.12 or later, Node.js 24, Terraform, kubectl and Docker. Allow the
kind node to pull images and the app container to install its pinned Python
database driver. Reserve at least 4 GiB for Docker. Run the following from the repository root.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
pip install -e .
bash scripts/cnpg-demo.sh
```

The script uses the kubeconfig under `out/cnpg`, installs the pinned operator,
waits for the CRD and operator, then applies the database and application charts
in that order. The first run downloads images and initializes two databases.
Only the local kind cluster is supported by this script.
For nested Docker environments where kind's kubelet cannot open
`/dev/kmsg`, set `ARRANGER_CNPG_USERNS=1` before the first run. Keep that
setting for subsequent runs of the same Terraform stack.

```sh
export KUBECONFIG="$PWD/out/cnpg/terraform/demo/kind-cluster/kubeconfig"
kubectl -n preview get cluster,pvc,deploy
kubectl -n preview port-forward svc/release-board 8080:8080
```

Open [the board](http://127.0.0.1:8080) and add a release. To see the clean
review board, run `kubectl -n review port-forward svc/release-board 8081:8080`
in another terminal and open [review](http://127.0.0.1:8081).

The CNPG operator creates the `postgres-app` Secret and `postgres-rw` Service.
The deployment references both by name. PostgreSQL credentials are generated
in Kubernetes and are not written into the generated manifests. The web
application is a local playground without accounts or an Ingress.

## Verify persistence and isolation

```sh
python examples/cnpg/smoke.py
```

The check writes a uniquely named release in preview, verifies that review
does not contain it, rolls out a new preview pod and reads the same record.
Application changes can also be generated and applied on their own.

```sh
arranger k8s.arranger-app.generate --config examples/cnpg_project.py \
  --environment preview --services release-board --output out/cnpg
kubectl -n preview apply --server-side \
  -f out/cnpg/kubernetes/preview/release-board.k8s.yaml
```

Source changes update the pod template and trigger a rollout. The SQL in
`postInitApplicationSQL` initializes new databases. It is not a migration
mechanism for an existing database.

## Remove the demo

Destroying the cluster deletes the demo databases and their contents.

```sh
arranger tf.destroy --config examples/cnpg_project.py \
  --tenant demo --stack kind-cluster --output out/cnpg --approve
unset KUBECONFIG
```
