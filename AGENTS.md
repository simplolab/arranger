# Arranger development

Keep the CLI in `arranger_tasks`, context and validation in `arranger_core`, and infrastructure constructs in their Terraform or Kubernetes packages. Keep example configuration declarative and document changes to the configuration contract.

Use `inv local.autocorrect-black` and `inv spec.python` from the checkout. Run `bash scripts/check-examples.sh terraform` or `bash scripts/check-examples.sh tofu` for the local examples. The examples create only local Terraform data records.

Ask for explicit confirmation before pushing. Use local examples for infrastructure changes during development.
