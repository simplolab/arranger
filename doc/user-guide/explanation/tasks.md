# Task execution and rendering

The public task subset uses the Invoke registration and rendering flow from
the deployment implementation that Arranger grew out of. Project
configuration selects tenants, stacks, environments and services.

## Tasks

- `tf.synth`, `tf.diff`, `tf.deploy` and `tf.destroy` use the same
  isolated stack directory. Apply reports Terraform JSON UI change counts
  to View, including the distinction between no change and an unknown count.
- `tf.scan-drift` scans configured tenant/stack pairs with existing state,
  comparing refreshed and unrefreshed plans. It supports concurrent workers,
  tenant and stack filters, and tenant sharding. Each stack publishes a
  separate event in a shared run, including skipped and failed stacks.
  It does not update Terraform state; plans run with `-lock=false` and may
  observe a concurrent deployment.
- `k8s.arranger-app.generate` and `k8s.arranger-app.do --action generate`
  share the same CDK8s renderer. The latter also supports `diff`, `apply`
  and `delete`.
- `k8s.arranger-app.checksum` renders selected services in an isolated
  directory and reports canonical checksums and resource identities without
  applying them. Ephemeral Arranger labels are excluded, matching the original
  state checksum contract.
- `k8s.rollout-manifest` restarts Deployments and StatefulSets listed in a
  manifest and waits for them, with an explicit context, namespace and
  `--approve`.
- `add_audited_task` wraps an Invoke task at registration. Operations
  produced inside a task share the invocation ID. View lists completed tasks
  in Runs and infrastructure operations in Journal.

The CDK8s renderer synthesizes one chart per selected service in a temporary
workspace, reads the generated YAML and publishes per-service and combined
files. The imported label filter understands exact values, regular
expressions, lists and `and`, `or` and `not`. The imported patch helper
replaces a matching key and value recursively. Generate and deploy use the
same options.

```sh
arranger k8s.arranger-app.do --action generate --config examples/project.py \
  --environment sandbox --services web \
  --patches '[{"key":"replicas","value":2,"new_value":3}]' \
  --labels '{"app.kubernetes.io/name":"^web$"}'
```

For `diff`, `apply` and `delete`, use an explicit `--kubeconfig-file`
and `--context`. The namespace comes from the environment configuration.
Use `--approve` for `apply` and `delete`. A `kubectl diff` exit code of
1 reports differences and keeps the task successful.

## Deploy across Terraform and Kubernetes

Use `layers.order` to see which stacks and charts a service needs. It reads
the project configuration offline and prints the ordered steps, direct
dependencies and readiness checks. It does not run a Terraform plan.

```sh
arranger layers.order --config examples/cnpg_project.py \
  --environments preview,review --services release-board
arranger layers.deploy --config examples/cnpg_project.py \
  --environments preview,review --services release-board \
  --output out/cnpg --create-namespaces --approve
```

The same command works with `--environment preview` for one environment.
Choose one or more services, a service group or `--services all-services`.
The environments must have distinct namespaces and belong to one tenant.
Arranger rejects environments whose workloads Terraform already manages.

### Declare the edges

- Terraform stacks declare `depends_on` in the registry. A `StackOutput`
  input also adds an edge to its source stack in the same tenant.
- A chart's `DEPENDS_ON` names other services in the same environment.
  Arranger merges these names with registry and service configuration
  dependencies. A prerequisite must be in the environment's allowlist.
- A chart's `dependency_checks` names required infrastructure. Each name
  must identify exactly one stack in the environment's tenant, either by
  stack ID or by a key returned from `provided_infra(tf_conf)` on its
  construct. A tenant can enable a different set of operators. Set
  `DEPENDENCY_CHECKS` on the environment's service configuration to
  replace the chart defaults. Use an empty tuple for an externally
  provisioned operator, or `None` to inherit the defaults.

For example, the operator stack advertises `cnpg` only when enabled in
`K8S_OPERATOR_STACK_CONFIG`. Its checks wait for the CRD and the controller
deployment. The database and application declare their own checks.

```python
from arranger_core.context import Readiness

class CloudNativePostgres(BasicService):
    dependency_checks = ("cnpg",)
    readiness = (Readiness("clusters.postgresql.cnpg.io", "Ready", timeout=420),)
    # Chart implementation omitted.

class ReleaseBoard(BasicService):
    DEPENDS_ON = ("postgres",)
    readiness = (Readiness("deployment", "rollout"),)
    # Chart implementation omitted.
```

A stack returns a mapping from a capability name to a tuple of
`Readiness` checks. Specify the resource name and, for namespaced
resources, the namespace. Service checks always run in the environment
namespace and default to the service name. The condition `rollout` uses
`kubectl rollout status`. Other conditions use `kubectl wait`. The default
timeout is 240 seconds per check.

### Apply and inspect

`layers.deploy` stages the selected manifests in a temporary directory
before applying any stack. It deploys each prerequisite stack once, then
applies charts in dependency order. Each step waits for its declared checks.
A failure stops the entire run. Already applied resources remain in place.
Fix the failure and rerun with the same Terraform output directory.
Use the separate generate task to retain YAML files.

The kind stack supplies a kubeconfig and context. Arranger verifies the
loopback endpoint before continuing. If no stack supplies a target, pass
both `--kubeconfig-file` and `--context`. Namespace creation requires
`--create-namespaces`. A deployment always requires `--approve`.
Use the regular Terraform and Kubernetes tasks to operate on just one layer.

Run `arranger catalog.sync` with the same configuration to publish the
edges to View. In a service's **Dependencies** section, follow the database
link in that environment, then the operator stack in its tenant. With a
metadata writer configured, generation, Terraform applies, namespace
creation, manifest applies and readiness checks share one task invocation.

## Install a project plugin

A project can own its configuration, task collections and dependencies in a
Python package. [Board Ops](../../../examples/project_plugin) is a standalone
example. It uses the same service settings for a jq policy and manifest
generation. Try it from the repository root with Python 3.12+, Node.js and jq
in a fresh virtual environment.

```sh
python -m pip install . ./examples/project_plugin
arranger quality.check-replicas --environment review --service web --minimum 2
arranger k8s.arranger-app.generate --environment review --services web
arranger tf.synth --tenant demo --stack state-record
```

The check passes in review and fails in preview, which inherits the default
of one replica. The commands work from any directory. The generated output
is relative to the working directory. Keep a consistent output path for
Terraform state.

### Bind the project in Python

The package exports an application object. Import collections from your own
package or from other installed packages. Keep project-specific imports in
your own namespace. Avoid shipping files in the core's Python packages.

```python
from arranger_core.configuration import ProjectConfig
from arranger_tasks import ProjectPlugin

from .config import K8sConf, TfConf
from .policies import quality

app = ProjectPlugin(
    project=ProjectConfig.from_conf(TfConf, K8sConf),
    tasks=(quality,),
)
```

The plugin accepts a `ProjectConfig` or a resolved `Project`. For custom stack
or service registries, pass the result of `config.resolve(registries)`.
One resolved project is bound for the duration of a CLI run, including
nested tasks. The previous context is restored on exit, even on failure.

Register the object in the project package's `pyproject.toml`.

```toml
[project.entry-points."arranger.projects"]
board = "board_ops:app"

[project.scripts]
board-ops = "board_ops:app.run"
```

The first entry enables discovery by `arranger`. The second creates a
dedicated command that always uses this project. For a shared environment,
you can omit discovery and use only the dedicated command.

Install only trusted plugins. Discovery imports Python code from the
installed entry point. With several registered projects, `arranger` stops
before importing any of them. Use a project command or an isolated virtual
environment. The legacy `ARRANGER_CONFIG` and `ARRANGER_TASKS` variables
bypass discovery, as do collections passed to `main(...)`. A bound project
rejects a conflicting `--config`.

### Receive a resolved target

Declare a required keyword-only `target: TaskTarget`. The decorator exposes
the appropriate selectors to Invoke and passes the resolved objects into
the Python function. Existing functions with explicit selector parameters
continue to work.

```python
from arranger_tasks import TaskCollection, TaskTarget

quality = TaskCollection("quality")

@quality.task(tool="policy", action="inspect", target="service", read_only=True)
def inspect_service(ctx, *, target: TaskTarget):
    print(target.tenant.name, target.environment.namespace)
    print(target.service.parameters["replicas"])
```

A service target receives `--environment` and `--service`. An environment
target receives only `--environment`. A stack target receives `--tenant`
and `--stack`. A target has a project and tenant, plus the applicable
environment, service or stack. The wrapper sends target identifiers to
the journal and keeps the full configuration in the process. The task
author still controls output and any custom metadata. The same audit,
error handling and delivery rules apply to plugin and legacy tool tasks.

To reproduce the installed-package smoke test, run
`bash scripts/check-project-plugin.sh` after installing the example.
It runs outside the checkout with configuration variables unset.

## Add a tool

Use `TaskCollection` from the public `arranger_tasks` package. A collection
is an Invoke namespace. Its decorator registers a task, links it to the
outer invocation and emits `tool.started` and `tool.finished` in the Journal.
Ordinary Invoke options such as `name`, `aliases`, `help` and `positional`
still apply.

Save this as `project_tools.py` in your project.

```python
import subprocess
from arranger_tasks import TaskCollection

tools = TaskCollection("quality")


@tools.task(tool="jq", action="validate", read_only=True)
def validate_json(ctx, filename):
    """Check that the file contains valid JSON."""
    with open(filename, "rb") as source:
        subprocess.run(["jq", "empty"], stdin=source, check=True)
```

Install jq and Arranger. From the directory containing the module, run

```sh
export PYTHONPATH="$PWD${PYTHONPATH:+:$PYTHONPATH}"
export ARRANGER_TASKS=project_tools:tools
arranger --list
printf '%s\n' '{"services":[]}' > inventory.json
arranger quality.validate-json inventory.json
```

The installed CLI imports the named collection alongside its built-ins.
Only load trusted Python modules. Use `main(tools, other_collection)` in
a project entry point to register several namespaces explicitly. Each
namespace must be unique. With no target, tasks work without project
configuration, a cluster, cloud credentials or a metadata database.

### Attach a project target

The [Git and jq example](../../../examples/task_extension.py) uses a
service target. The following task options select which parameters Arranger
validates before running the body.

| Decorator option | Required task parameters | Metadata derived from the project |
| --- | --- | --- |
| Omit `target` | None beyond Invoke's context | No infrastructure target |
| `target="environment"` | `environment` | Tenant, environment and namespace |
| `target="service"` | `environment`, `service` | Environment fields and one registered service |
| `target="stack"` | `tenant`, `stack` | Tenant and its registered Terraform stack |

Use `ARRANGER_CONFIG` or declare a `config=None` task parameter. The original
parameters reach the task unchanged. A failed target check prevents the tool
from running. A nested call creates its own operation under the same audit row.

### Inspect a run

Set `ARRANGER_METADATA_WRITER_URL` and run `arranger catalog.sync` to install
the event schema, including migration 0025 on existing databases. Start the
matching View API and frontend. **Journal → Tools** shows operations and
**Audit log** links the CLI invocation to its operations. Set `read_only`
explicitly for the journal filters. This flag describes the operation and
does not restrict what the tool can do.

The wrapper records the tool, action, actor, timing, outcome, validated target
and available Git commit and branch of the working directory. Arguments, file
contents, subprocess output, remote URLs and exception messages are omitted.
Keep task names, tool IDs and branch names suitable for the journal audience.
Use `subprocess.run(..., check=True)`, Invoke's default error handling or
raise `invoke.exceptions.Exit` with a nonzero code. A normal return counts
as success. A CLI failure records its exception type and available exit code.

After the [View setup](../../../README.md#run-arranger-view-and-api), run
`bash scripts/view.sh --tools` with jq installed. Open the printed URL.
One deliberately empty inventory fails and a real inventory passes for
`preview/web`. The demo also records `git --version`. The database is
disposable. Use `bash scripts/view.sh --check` for automated verification.

An inherited `ARRANGER_TRACE` is accepted only from a trusted runner, as in
the original implementation. Events and task invocations retain the inherited
trace ID and parent; untrusted local environment values do not set origin.

## Optional Kubernetes manifest state

Install the `s3` extra and pass `--state-bucket BUCKET` to
`k8s.arranger-app.do --action apply` or `--action delete` to compare
manifests against the last recorded state and save the result. The SDK uses
the standard AWS credential and region configuration. No bucket is selected
by default. The state manager keeps a per-service record and a conditional,
merged environment index so concurrent writers do not silently overwrite
one another. The task records the change summary in its operation metadata.

The per-service record contains the rendered manifest, including any Secret
values in it. Configure access and encryption on the bucket accordingly.
Set `ARRANGER_GIT_REF` and `ARRANGER_GIT_BRANCH` when build metadata should
include the source revision.

## Fleet drift scan

```sh
arranger tf.scan-drift --config examples/fleet_drift_project.py --output out
arranger tf.scan-drift --config examples/fleet_drift_project.py --output out \
  --tenants alpha,beta --stacks network-plan --workers 2
```

With no filters, a scan is a fleet run. Filtered runs are targeted and do not
replace the last fleet run in View. Each configured local or S3 backend is
checked for its state first; missing state is reported as skipped, and an
inaccessible or unsupported backend is reported as an error. S3 discovery
requires the `s3` extra and permission to check the configured object. This
scanner checks configured keys only: it does not enumerate unregistered
objects in a bucket. The AWS SDK uses the environment's standard credentials;
backend settings requiring a different role or unsupported discovery options
are rejected rather than silently scanned with a different identity.

Use `--shard-count` and `--shard-index` to partition tenants. Give every
shard in the same scan the same unique `ARRANGER_RUN_ID` so View combines
them; `JOB_COMPLETION_INDEX` and `ARRANGER_DRIFT_SHARD_COUNT` are also
recognized. The run can be incomplete while shards are still executing.
For parallel scans, unset `TF_DATA_DIR` so each stack keeps a separate
Terraform data directory. Both `TF_WORKSPACE` and the selected local
workspace are respected.

The JSON summary includes per-stack status, the number of undelivered
events and the findings snapshot status. Events that cannot be delivered are
spooled for replay; the findings snapshot is not published by that shard
when delivery fails. A discovery or synthesis error makes the command fail;
a plan failure is reported as an error for that stack.

With Terraform, Docker, the metadata dependencies and built View installed,
`bash scripts/check-fleet-drift.sh` exercises two local tenants, missing
state, an undeployed change, a targeted scan, sharding, the API and View.

## Kubernetes drift and selective deployment

Use the [Release Board demo](../tutorials/cnpg-release-board.md) to compare
two environments on the same cluster. The live scan works without S3.

```sh
export ARRANGER_CONFIG=examples/cnpg_project.py
kc="$PWD/out/cnpg/terraform/demo/kind-cluster/kubeconfig"
ctx="kind-${ARRANGER_CNPG_CLUSTER:-arranger-cnpg}"
arranger k8s.scan-drift --environments preview,review \
  --kubeconfig-file "$kc" --context "$ctx" --workers 4 --timeout 90
```

The scanner compares rendered resources with the cluster using server-side
`kubectl diff`. Each service reports `clean`, `drift` or `error`. A difference
can come from either a new configuration or a manual change. Resources absent
from the render are outside this scan. Only the read-only diff ignores field
ownership conflicts. Scan output omits raw diffs and stderr, which can contain
secrets. A failed comparison makes the command fail after the remaining checks.
The timeout is in seconds per service. The worker limit applies to concurrent
diffs within each environment.

To see what changed since the last recorded apply, install the `s3` extra
and set `STATE_BUCKET` to a dedicated private bucket for this project.
**State records include full manifests and may contain Secret values.**
Use a distinct bucket for each project because keys are scoped by environment.

```sh
arranger k8s.changes --environments preview,review --state-bucket "$STATE_BUCKET"
arranger k8s.auto-deploy --environment preview --state-bucket "$STATE_BUCKET"
```

Both commands above are previews. They render charts and read the index
without contacting the cluster. A missing index selects every eligible
service, including on an already running cluster. An unreadable index fails
the environment. Reasons are `new`, `changed` or `retry` after an unreliable
apply or delete. A full comparison reports services removed from configuration
separately. Auto-deploy never deletes them.

Apply a reviewed selection with an explicit target and approval.

```sh
arranger k8s.auto-deploy --environment preview --services release-board \
  --state-bucket "$STATE_BUCKET" --kubeconfig-file "$kc" --context "$ctx" --approve
```

An approved run recalculates the plan and applies the exact files it just
compared. Services run sequentially in dependency order. Prerequisites outside
the selection must already be ready. Failure stops that environment and other
environments continue. Check readiness separately. Repeat with the same
configuration to verify an empty selection. A manual cluster edit alone will
only appear in the live scan. Use an explicit `k8s.arranger-app.do` apply
after reviewing the difference and resolving any field ownership conflict.

In a project's environment class, set `AUTO_DEPLOY_EXCLUDED_SERVICES` to
a tuple of service IDs to omit from auto-deploy. For a trusted main-branch CI
job, `--from-main` selects environments declaring
`AUTO_DEPLOY_FROM_MAIN_BRANCH = True`. The caller controls the branch check
and schedule. Choose one selector per run. Use `--environment` for one,
`--environments` for a comma-separated list or `--from-main` for the opt-in
set on auto-deploy. Cluster operations across environments require one
physical cluster and distinct namespaces. Verify that the supplied context
points at that cluster.

With metadata enabled, View groups the comparisons and applies under their
task invocation. The Journal distinguishes live drift from pending deploys.
