# Configuration boundary

A project owns its tenants, environments, stack declarations and service declarations. It imports reusable constructs from Arranger and exports a `PROJECT` object. Use `--config` on a task or set `ARRANGER_CONFIG` to a Python file or an importable `module:attribute`.

The context is the source for task discovery, generation and inventory. Each environment names its tenant and namespace. Each stack belongs to a tenant. Each service belongs to an environment. Dependencies name instances in the same scope. Arranger rejects duplicate names in a scope, unknown references and dependency cycles before generation. The inventory includes relationships and construct names and excludes construct parameters.

Reusable stack and service classes live in the framework. Stack-specific values, such as backend settings and module inputs, belong to the declarations. Kubernetes declarations choose a construct, image, ports, replicas and workload configuration. The included constructs cover ordinary Terraform resources and modules, Kubernetes workloads, services and ConfigMaps.

## Move a project configuration

1. Install a pinned Arranger revision in the project repository. Load the project's configuration explicitly.
2. Port tenant and environment declarations, and select reusable constructs for their stacks and services. Move shared missing behavior to framework modules. Keep deployment credentials and existing Terraform state in their established stores.
3. Before changing the project entry point, compare synthesized Terraform resource addresses, providers and backends with the existing stacks. Diff Kubernetes manifests against a recorded baseline. Test the switch in an isolated environment before enabling it in automation.

The framework uses a neutral context contract. Existing project classes and task integrations need a migration before switching an existing project to this contract.
