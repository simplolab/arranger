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

## Where to add a stack or service

| Concern | Terraform | Kubernetes |
| --- | --- | --- |
| Common behavior | [BasicStack](../../../src/arranger_cdktn/arranger_terraform_stacks/basic_stack.py) owns backend, naming and lifecycle policy | [BasicService](../../../src/arranger_cdk8s/arranger_services/_basic_service.py) builds containers, pods and resources |
| Implementation | One module per stack, such as [kind-cluster](../../../src/arranger_cdktn/arranger_terraform_stacks/kind_cluster_stack.py) | One module per service, such as [web](../../../src/arranger_cdk8s/arranger_services/web.py) |
| Registration | [VALID_STACKS](../../../src/arranger_cdktn/registry.py) | [valid_services()](../../../src/arranger_cdk8s/registry.py) |
| Project settings | [Tenant stack settings](../../../examples/terraform/) | [Environment service settings](../../../examples/kubernetes/) |

Give the implementation a stable ID in its registry. An entry names a
`module:Class` and can supply defaults and `depends_on`. Arranger imports
only selected modules. For a registered `WebService` in the `review`
environment, it looks for a `ReviewWebService` subclass in that module,
then falls back to `WebService`. Stacks use the tenant name in the same way.
An explicit `implementations` mapping takes precedence. Direct class
registrations continue to work.

Select the ID in the [project configuration](../../../examples/project.py).
Dependencies from the registry and project are combined and must be enabled
in the same scope. Use a stack output reference when a prerequisite also
supplies a value. Keep project names, image tags, backend settings and
environment overrides in configuration.

## Generate one service or a group

The CLI and the Terraform application stack use the same
[chart factory](../../../src/arranger_cdk8s/manifests.py). Each service gets
its own chart in the environment namespace. Two charts claiming the same
Kubernetes object fail generation before files are published.

```sh
export ARRANGER_CONFIG=examples/project.py
arranger k8s.arranger-app.generate --environment=sandbox --services=all-services
arranger k8s.arranger-app.generate --environment=sandbox --services=web,worker
arranger k8s.arranger-app.generate --environment=sandbox --services=all-ui
```

Omit `--services` to select all services. The sandbox defines `all-ui` as
`web` and `all-core` as `worker` and `scheduled` in
`EnvironmentConfig.service_groups`. A group must be used on its own.

Each run replaces `out/kubernetes/sandbox.yaml` with the current selection
in order. It also updates one file per selected service, such as
`out/kubernetes/sandbox/web.k8s.yaml`. Files for unselected services can
remain from previous runs. Use the combined file for exactly the requested
set.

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
