# Arranger

Run Terraform and Kubernetes tasks through Arranger. The same Invoke task
registration is available to other tools. View reads their invocation audit
and infrastructure operations. [Read about task execution and rendering](doc/user-guide/explanation/tasks.md).

[Run the demo](#run-arranger-view-and-api) · [Try the CLI](#try-the-cli) · [Layered stacks](#deploy-a-stack-on-another-stack) · [User guide](doc/user-guide/README.md)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="doc/screenshots/stack-dark.jpg">
  <img src="doc/screenshots/stack-light.jpg" alt="Arranger View shows kubernetes-app depending on kind-cluster, with the web service under both preview and review." width="1280">
</picture>

In the [layered example](examples/layered_project.py), `kind-cluster` owns the
cluster. The `kubernetes-app` stack reads its outputs and deploys `web` into
two namespaces. You can update the application independently of the cluster.

Each [Terraform stack](src/arranger_cdktn/arranger_terraform_stacks/) and
[Kubernetes service](src/arranger_cdk8s/arranger_services/) has its own module.
A [tenant configuration](examples/arranger_cdktf_conf.py) selects stacks by
ID and supplies their settings.

```python
from arranger_conf import BasicTfConf


class TfConf:
    class Example(BasicTfConf):
        ALL_STACKS = ["state-record"]
        STATE_RECORDS = [{"name": "inventory", "value": "initial"}]
```

[Follow the stack lookup](doc/user-guide/explanation/configuration.md#how-a-stack-is-selected) · [Add a stack or service](doc/user-guide/explanation/configuration.md#where-to-add-a-stack-or-service)

## Try the CLI

Install Python 3.12 or later and Node.js 24. Install Terraform or OpenTofu to run stack lifecycle commands.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[test]'
arranger ontology.export --config examples/context_project.py
arranger tf.list-stacks --config examples/context_project.py
arranger tf.synth --config examples/context_project.py --tenant=example --stack=state-record
arranger k8s.arranger-app.generate --config examples/context_project.py --environment=preview
```

The last command writes the service chart to
`out/kubernetes/preview/web.k8s.yaml` and the selected manifests to
`out/kubernetes/preview.yaml`.

## Package your own project

Install the [example project](examples/project_plugin) in a fresh virtual
environment with jq available. Keep it separate from the file-based examples.
Its Python package registers both the project
configuration and the task collection. The CLI resolves the tenant from the
environment and passes the selected service to the task.

```sh
python -m pip install . ./examples/project_plugin
arranger quality.check-replicas --environment review --service web --minimum 2
```

[Register a project plugin and receive a resolved target](doc/user-guide/explanation/tasks.md#install-a-project-plugin)

## Wrap a CLI tool

Register a project-owned Invoke task with automatic audit and Journal events.

```python
from arranger_tasks import TaskCollection

tools = TaskCollection("tools")


@tools.task(tool="git", action="version", read_only=True)
def version(ctx):
    ctx.run("git --version")
```

[Load your own collection](doc/user-guide/explanation/tasks.md#add-a-tool)
or try the [jq inventory check](examples/task_extension.py). After building
View, install jq and run `bash scripts/view.sh --tools` to compare a successful
check with a deliberately failed one under **Journal → Tools**.

## Deploy a stack on another stack

Ask Arranger which stacks must run first. It follows the output references
in the project configuration and returns the deployment order.

```sh
arranger tf.order --config examples/layered_project.py --tenant=example --stack=kubernetes-app
# ["kind-cluster", "kubernetes-app"]
```

[Run the example with Docker and Terraform](doc/user-guide/tutorials/layered-stacks.md)

## Run Release Board on CloudNativePG

Deploy a local cluster, a PostgreSQL database per environment and a small web
app that records releases. Add a release in preview and roll out the web
deployment to see the record persist. [Follow the CNPG tutorial](doc/user-guide/tutorials/cnpg-release-board.md).

Select the application to see its complete [deployment order](doc/user-guide/explanation/tasks.md#deploy-across-terraform-and-kubernetes).
Both environments share the cluster and operator. Each waits for its own database.

```sh
arranger layers.order --config examples/cnpg_project.py \
  --environments preview,review --services release-board
```

Use [Kubernetes drift and selective deployment](doc/user-guide/explanation/tasks.md#kubernetes-drift-and-selective-deployment)
to check both namespaces, preview pending services and apply only the changed charts.

## Run Arranger View and API

Use Docker, Python 3.12 and Node.js 24. From a fresh checkout run

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -e '.[metadata]' -r api/requirements.txt
npm --prefix view ci
npm --prefix view run build
bash scripts/view.sh
```

Open [the journal](http://127.0.0.1:5173/operations) to see two Terraform
syntheses, Kubernetes manifests generated for `web` in `preview` and `review`,
and a Git version check. The demo uses a temporary
PostgreSQL database and makes no infrastructure changes.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="doc/screenshots/journal-dark.jpg">
    <img src="doc/screenshots/journal-light.jpg" alt="Four successful journal entries, with two Kubernetes manifest generations and two Terraform synthesis runs." width="646">
  </picture>
</p>

<details>
<summary>Inspect a run from the CLI command to the final event</summary>

Expand the `k8s generate` row for `review`. The command, service, environment
and both events share one operation ID. Follow **audit** to see the CLI invocation.

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="doc/screenshots/operation-dark.jpg">
    <img src="doc/screenshots/operation-light.jpg" alt="The generate command for web in review succeeded. Its event chain shows deployment.started and deployment.finished." width="646">
  </picture>
</p>

</details>

To explore the stack pictured above, open [kubernetes-app](http://127.0.0.1:5173/tenant/example/stacks/kubernetes-app?scope=all)
and follow **Depends on** to `kind-cluster`. Select **All** to include synthesis
runs. The catalog describes configured resources. Live deployment status
requires a separate snapshot source. The [API reference](http://127.0.0.1:8000/api/docs)
lets you query the same data.

Press Ctrl+C to stop the demo and discard its database. With jq installed, run
`bash scripts/view.sh --check` for the automated end-to-end check.
Override the local ports with `ARRANGER_API_PORT` and `ARRANGER_VIEW_PORT`.

### Connect your own project

Install the metadata extra as above. Set `ARRANGER_CONFIG` to your project file
and supply `ARRANGER_METADATA_WRITER_URL` to the CLI through your environment.
Run `arranger catalog.sync` to initialize the schema and refresh the catalog.
Use a dedicated database per project. Each sync deactivates entries missing
from the current configuration. Terraform operations and Kubernetes generation
record their results while the writer URL is set. The CLI works without a
database when the variable is unset.

Give the [API](api/README.md) a separate reader URL in
`ARRANGER_METADATA_DATABASE_URL` with schema usage and table SELECT privileges.
See [View](view/README.md) for dashboard setup. Keep both services local or
behind an authenticated proxy. Anyone with API access can read the catalog
and operation history.

## Contributing

Fork this repository and open a pull request from your fork. Run the core tests
and the local examples before opening changes.

    pip install -e '.[test]'
    inv spec.python
    bash scripts/check-examples.sh terraform

Run the examples with the argument `tofu` to use OpenTofu. See the
[configuration guide](doc/user-guide/explanation/configuration.md) for the
contract used by project repositories.
