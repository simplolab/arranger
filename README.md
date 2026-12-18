# Arranger

Arranger turns a versioned infrastructure configuration into Terraform stacks, Kubernetes manifests and a machine-readable inventory. The same configuration selects what the CLI can build and describes what depends on what.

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

## Contributing

Fork this repository and open a pull request from your fork. Run the core tests
and the local examples before opening changes.

    pip install -e '.[test]'
    inv spec.python
    bash scripts/check-examples.sh terraform

Run the examples with the argument `tofu` to use OpenTofu. See the
[configuration guide](doc/user-guide/explanation/configuration.md) for the
contract used by project repositories.
