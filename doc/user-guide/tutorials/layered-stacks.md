# Run an application on a local Kubernetes cluster

The [project configuration](../../../examples/layered_project.py) selects two
registered stacks. Each has its own Terraform state and can be updated separately.

```text
kind-cluster
  └── kubeconfig_path, context_name
       └── kubernetes-app
            ├── preview / web  (1 replica)
            └── review  / web  (2 replicas)
```

Install Arranger as described in [Getting started](getting-started.md). Start
Docker and have Terraform and kubectl on PATH. Use a free cluster name and a
fresh output directory. The default name is `arranger-local`. Terraform downloads
the kind and Kubernetes providers for this example. The local cluster state
contains credentials. Keep the output directory private and use it throughout
the exercise.

## Create both layers

From the repository root, inspect the order and apply the application with
its prerequisites.

```sh
export ARRANGER_CONFIG=examples/layered_project.py
arranger tf.order --tenant=example --stack=kubernetes-app
arranger tf.deploy --tenant=example --stack=kubernetes-app --with-dependencies --approve
```

The first stack creates the cluster and writes its kubeconfig under
`out/terraform/example/kind-cluster/`. The second reads two root outputs from
the first state, configures the Kubernetes provider and creates the namespaces.
It manages the Deployment and Service in each namespace using the same CDK8s
chart as `arranger k8s.arranger-app.generate`.

```sh
config=out/terraform/example/kind-cluster/kubeconfig
for ns in preview review; do
  kubectl --kubeconfig "$config" -n "$ns" rollout status deployment/web
  kubectl --kubeconfig "$config" get --raw "/api/v1/namespaces/$ns/services/web/proxy/"
done
```

## Change only the application

Change the review replica count from 2 to 3 in the configuration. The plan
should show one update to `kubernetes_manifest.review-deployment-web`.
Apply that stack and verify the rollout.

```sh
arranger tf.diff --tenant=example --stack=kubernetes-app
arranger tf.deploy --tenant=example --stack=kubernetes-app --approve
kubectl --kubeconfig "$config" -n review rollout status deployment/web
arranger tf.diff --tenant=example --stack=kind-cluster
```

## Remove the layers

Destroy the application first. Its provider needs the cluster until removal
finishes. This stack owns both namespaces, including anything added to them.
Check that the cluster is still available before removing it separately.

```sh
arranger tf.destroy --tenant=example --stack=kubernetes-app --approve
kubectl --kubeconfig "$config" get --raw=/readyz
arranger tf.destroy --tenant=example --stack=kind-cluster --approve
```
