# Arranger

Arranger turns a versioned infrastructure configuration into Terraform stacks, Kubernetes manifests and a machine-readable inventory. The same configuration selects what the CLI can build and describes what depends on what.

[Explore the catalog and journal in Arranger View](#run-arranger-view-and-api)
or start with the CLI below.

Install Python 3.12 or later and Node.js 24. Install Terraform or OpenTofu to run stack lifecycle commands.

```sh
python3 -m venv .venv
. .venv/bin/activate
pip install -e '.[test]'
export ARRANGER_CONFIG=examples/context_project.py
arranger ontology.export
arranger tf.list-stacks
arranger tf.synth --tenant=example --stack=state-record
arranger k8s.arranger-app.generate --environment=preview
```

## Deploy a stack on another stack

The [layered example](examples/layered_project.py) creates a local Kubernetes
cluster and installs the same web service into two namespaces. The application
reads the cluster's Terraform outputs and can be updated independently.

```sh
export ARRANGER_CONFIG=examples/layered_project.py
arranger tf.order --tenant=example --stack=kubernetes-app
# ["kind-cluster", "kubernetes-app"]
```

[Run the example with Docker and Terraform](doc/user-guide/tutorials/layered-stacks.md)
· [User guide](doc/user-guide/README.md)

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

Open [the journal](http://127.0.0.1:5173/operations) or the
[API reference](http://127.0.0.1:8000/api/docs). The script creates a temporary
PostgreSQL database, syncs the layered project, synthesizes both Terraform
stacks and generates manifests for `web` in `preview` and `review`.
It makes no infrastructure changes. Open **Catalog → Stacks**, select
`kubernetes-app` and follow **Depends on** to `kind-cluster`. Select **All**
to see synthesis runs. The catalog describes configured resources. Live
deployment status requires a separate snapshot source.

Press Ctrl+C to stop the demo and discard its database. Use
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
