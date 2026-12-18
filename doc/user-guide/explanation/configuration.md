# Configuration boundary

A project exports a `PROJECT` object that describes its tenants, physical
clusters, environments, and the stacks and services available in each scope.
Use `--config` on a task or set `ARRANGER_CONFIG` to a Python file or an
importable `module:attribute`. For a project repository, use `ProjectConfig`
and select stacks and services by their registered names.

Reusable constructs and their registrations live in the framework. The registry
selects a stack implementation for the tenant and a service implementation for
the environment. A registration can provide a scoped implementation or use its
default. The project configuration supplies settings such as backend options,
module inputs, image, ports, replicas, and workload configuration.

## Resolution

- A tenant names its allowed stacks and can reference a physical cluster.
- An environment names its tenant and namespace and lists the services it
  allows. Environments on the same cluster share its service defaults.
- Service parameters start with registry defaults. Cluster defaults override
  them, followed by environment overrides. Nested dictionaries merge by key
  and lists are replaced as a whole.
- A stack uses the tenant's backend settings unless its own configuration
  specifies a backend.

Arranger validates names and declared dependencies before generation. Dependency
names refer to entries in the same scope. The CLI uses the resolved context for
task discovery, generation, and inventory. The inventory includes relationships
and construct names and excludes construct parameters.

The [shared-cluster example](../../../examples/context_project.py) uses the same
registered web service in two namespaces, with a replica override in one
environment. The existing `Project` API also supports configurations that
provide resolved stack and service declarations.

## Link Terraform stacks

A stack can consume a root output of another stack in the same tenant.
For example, the following binding supplies a provider setting and adds an
edge to the deployment graph.

```python
inputs={"config_path": StackOutput("kind-cluster", "kubeconfig_path")}
```

Use `StackConfig.inputs` for top-level parameters that accept Terraform
expressions. Use `dependencies` for ordering alone. Each input must have a
single source. Terraform reads outputs through `terraform_remote_state` during
planning. The consumer needs access to the producer's state. Use distinct
state locations and keep credentials in the backend's normal credential store.
Relative local backend paths are resolved in each stack's working directory.

`tf.order` lists the target and its prerequisites in deployment order.
`tf.deploy --with-dependencies --approve` applies that order, visiting a shared
prerequisite once. A failed layer stops the run. Completed layers keep their
state and the same command can be retried. By default, deploy, diff and
destroy act on a single stack. Remove consumers before their prerequisites.

The [layered tutorial](../tutorials/layered-stacks.md) uses
`StackConfig.environments` to select the namespaces and registered services
managed by the Kubernetes application stack.

## Move a project configuration

1. Install a pinned Arranger revision in the project repository. Load the
   project's configuration explicitly.
2. Port tenant, cluster, and environment declarations to `ProjectConfig`. Use
   registered names for stacks and services and keep their values in the project
   declarations. Add shared behavior to the framework when a registration needs
   it. Keep deployment credentials and existing Terraform state in their
   established stores.
3. Before changing the project entry point, compare synthesized Terraform
   resource addresses, providers, and backends with the existing stacks. Diff
   Kubernetes manifests against a recorded baseline. Test the switch in an
   isolated environment before enabling it in automation.
