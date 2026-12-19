# Build the examples

Follow the installation steps in the repository README and set
`ARRANGER_CONFIG=examples/context_project.py`.

## Resolve a shared cluster

The example enables `state-record` in `TfConf.Example.ALL_STACKS`. The tenant
class supplies the values through `STATE_RECORDS`.
Two Kubernetes environments, `preview` and `review`, share the physical
cluster `shared`. Both select the registered `web` service. They inherit the
image and port from the cluster and each renders into its own namespace.
`preview` uses one replica and `review` overrides the replica count to two.

```sh
arranger tf.list-stacks --tenant=example
arranger k8s.list-services --environment=review
arranger ontology.export
arranger k8s.arranger-app.generate --environment=preview --services=web
arranger k8s.arranger-app.generate --environment=review --services=web
```

Look at `out/kubernetes/preview.yaml` and `out/kubernetes/review.yaml` to see the
namespace and replica count on each Deployment. Synthesis requires no cluster
connection.

## Run the Terraform stack

`state-record` stores a value with Terraform's built-in resource. Its
configuration uses a local backend.

```sh
arranger tf.synth --tenant=example --stack=state-record
arranger tf.diff --tenant=example --stack=state-record
arranger tf.deploy --tenant=example --stack=state-record --approve
arranger tf.destroy --tenant=example --stack=state-record --approve
```

Add `--engine=tofu` to use OpenTofu. Each stack uses its own directory below
`out/terraform/`. Synthesis updates the generated JSON in that directory and
retains the engine's lockfile and state. Deployment and destruction require
`--approve`.

## Explore the other examples

Set `ARRANGER_CONFIG=examples/project.py` for more stack and service constructs.
The `network-plan` stack validates two subnets and connects their records to the
parent network using a Terraform reference. The `local-module` stack calls a
module from the example repository. The `sandbox` environment renders a web
Deployment and Service, a worker with a ConfigMap, and a scheduled Job.

```sh
arranger k8s.arranger-app.generate --environment=sandbox
arranger k8s.arranger-app.generate --environment=sandbox --services=web
```

Supply your own configuration file to use the same commands from a separate
project repository.
