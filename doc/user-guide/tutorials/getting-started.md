# Build the examples

Follow the installation steps in the repository README and set `ARRANGER_CONFIG=examples/project.py`.

## Terraform

The example tenant declares three stacks. `state-record` stores a value with Terraform's built-in resource. `network-plan` validates two subnets and connects their records to the parent network using a Terraform reference. `local-module` calls a module from the example repository.

```sh
arranger tf.synth --tenant=example --stack=state-record
arranger tf.diff --tenant=example --stack=state-record
arranger tf.deploy --tenant=example --stack=state-record --approve
arranger tf.destroy --tenant=example --stack=state-record --approve
```

Add `--engine=tofu` to use OpenTofu. Each stack uses its own directory below `out/terraform/`. Synthesis updates the generated JSON in that directory and retains the engine's lockfile and state. Deployment and destruction require `--approve`.

## Kubernetes

The sandbox declares a web Deployment with a Service, a worker with a ConfigMap and a scheduled Job. Generate all of them or select one by name.

```sh
arranger k8s.arranger-app.generate --environment=sandbox
arranger k8s.arranger-app.generate --environment=sandbox --services=web
```

The generated manifest is written below `out/kubernetes/`. Synthesis requires no cluster connection.

## Context inventory

Run `arranger ontology.export` to see the tenants, environments, stacks and services, including their declared dependencies. Supply a separate configuration file to use the same commands in another repository.
