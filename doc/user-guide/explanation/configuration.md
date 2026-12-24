# Configuration boundary

## Declare Terraform tenants

A Terraform-only project can export a single `TfConf` class. Save this as
`arranger_cdktf_conf.py` and run the commands below from the same directory.

```python
from arranger_conf import BasicTfConf


class TfConf:
    class LocalDefaults(BasicTfConf):
        BACKEND = {"local": {"path": "terraform.tfstate"}}

    class Example(LocalDefaults):
        ALL_STACKS = ["state-record"]
        STATE_RECORDS = [{"name": "inventory", "value": "initial"}]
```

```sh
export ARRANGER_CONFIG=arranger_cdktf_conf.py
arranger tf.list-stacks --tenant=example
arranger tf.synth --tenant=example --stack=state-record
```

`Example` supplies the tenant name `example`. A shared base such as
`LocalDefaults` leaves `ALL_STACKS` unset. An explicit empty list registers
a tenant with no stacks. Set `TENANT` explicitly for names such as
`west-coast`. Put shared values on a base class and override them in the
tenant that needs them.

The [standalone example](../../../examples/arranger_cdktf_conf.py) enables
three stacks. For a combined Terraform and Kubernetes project, use
[`ProjectConfig.from_tf_conf`](../../../examples/project.py) to attach
clusters and environments. A configuration can be loaded by file path or
as `module:attribute`. A file with both `PROJECT` and `TfConf` uses `PROJECT`.

## How a stack is selected

1. Arranger checks that the requested ID appears in the tenant's `ALL_STACKS`.
2. The inherited [`VALID_STACKS`](../../../src/arranger_cdktn/registry.py)
   entry supplies `class_name`, `description` and `depends_on`. The ID
   `state-record` maps to [`state_record_stack.py`](../../../src/arranger_cdktn/arranger_terraform_stacks/state_record_stack.py).
   An entry can specify a different Python module with `module`.
3. For `TfConf.Example`, Arranger looks for an `ExampleDataStack` subclass
   in that module and falls back to `DataStack`.
4. The runner calls the selected class with `scope`, `ns` and `config`.
   Here `ns` is `"state-record"` and the stack reads
   `self.config.STATE_RECORDS`. For stacks with output bindings or workloads,
   Arranger creates a run-specific subclass to keep the shared settings intact.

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
| Project settings | [Tenant stack settings](../../../examples/arranger_cdktf_conf.py) | [Environment service settings](../../../examples/kubernetes/) |

Give each implementation a stable ID. A service entry names a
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

## Tenant and environment registries

A project's `ArrangerConf.TENANTS` maps each tenant to its physical
`cluster_name` and `environments`. `TfConf` declares each tenant's
Terraform stacks and settings. `K8sConf` declares the enabled services
for each environment. Pass the configuration classes to `ProjectConfig.from_conf`.

A project can extend the built-in service and stack catalogs with a
`Registries` instance. Supply the same instance both to `from_conf(...,
registries=...)`, which reads the nested service settings, and to
`.resolve(registries)`, which resolves the actual constructs. The
[CNPG project](../../../examples/cnpg_project.py) uses this to keep its
Release Board implementation in the example rather than the core package.

A cluster base can contain nested classes derived from `BasicServiceConf`.
The nested class name matches the service implementation registered by
Arranger. Its uppercase attributes provide service settings. An environment
can override a setting by inheriting that service class. See the
[CNPG example](../../../examples/cnpg_project.py). Project data stays in
the project configuration.

## Resolve environments and services

Declare tenants in `TfConf` and environments in `K8sConf`. A tenant owns
its Terraform stacks and can reference a physical cluster. An environment
declares its owning tenant, namespace and `ALL_SERVICES`. It can inherit
defaults and override service parameters.

```python
from arranger_globals import ByEnvironment

preview = ByEnvironment(PROJECT, "preview")
web = preview.service("web")
tenant = preview.tenant.config.name
```

A Kubernetes task takes an environment and service selection. The resolver
finds the tenant from the environment, and View records that relationship.
Terraform tasks select a stack by tenant and stack ID. Stack dependencies
and state belong to that tenant.

Use Terraform stacks for shared resources such as clusters, platform
operators and their providers. Use generated Kubernetes manifests for the
services enabled in an environment. The [CNPG example](../tutorials/cnpg-release-board.md)
shows this split.

Provider-neutral context helpers live in `arranger_globals`. The project
supplies inventories, credentials and provider-specific configuration.
Existing `TenantConfig` and `EnvironmentConfig` declarations continue to
work with the same resolvers.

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
STACK_INPUTS = {
    "kubernetes-app": {
        "KUBERNETES_CONFIG_PATH": StackOutput("kind-cluster", "kubeconfig_path"),
        "KUBERNETES_CONFIG_CONTEXT": StackOutput("kind-cluster", "context_name"),
    },
}
STACK_ENVIRONMENTS = {"kubernetes-app": ["preview", "review"]}
```

Use `STACK_INPUTS` to bind a consumer attribute to a Terraform expression.
Use `STACK_DEPENDENCIES` for ordering alone. Each input must have a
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
`STACK_ENVIRONMENTS` to select the namespaces and registered services
managed by the Kubernetes application stack.

## Move a project configuration

1. Install a pinned Arranger revision in the project repository. Load the
   project's configuration explicitly.
2. Put tenants in `TfConf` and attach clusters and environments with
   `ProjectConfig.from_tf_conf`. Use
   registered names for stacks and services and keep their values in the project
   declarations. Add shared behavior to the framework when a registration needs
   it. Keep deployment credentials and existing Terraform state in their
   established stores.
3. Before changing the project entry point, compare synthesized Terraform
   resource addresses, providers, and backends with the existing stacks. Diff
   Kubernetes manifests against a recorded baseline. Test the switch in an
   isolated environment before enabling it in automation.
