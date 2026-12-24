"""Build one CDK8s chart per service, shared by the CLI and Terraform."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from cdk8s import App, Chart
from constructs import Construct
import yaml

from arranger_automation.arranger_k8s import K8sManifestLabelFilter
from arranger_automation.parse import PatchK8sManifest
from arranger_core.context import Environment, Project, Service
from arranger_core.files import replace_file


def _add_service(chart: Chart, environment: Environment, service: Service) -> None:
    if service.environment != environment.name:
        raise ValueError(f"{service.name} belongs to a different environment.")
    resource = service.construct(chart, service)
    if not isinstance(resource, Construct):
        raise ValueError(
            f"{service.construct.__name__} must create a Kubernetes construct."
        )


class ArrangerApp(Chart):
    """One service in one namespace, with the resolved environment labels."""

    def __init__(self, app: App, environment: Environment, service: Service):
        super().__init__(
            app,
            service.name,
            labels=environment.labels,
            namespace=environment.namespace,
        )
        _add_service(self, environment, service)


def service_charts(
    environment: Environment, services: tuple[Service, ...], *, app: App | None = None
) -> tuple[ArrangerApp, ...]:
    # Scope chart IDs to one environment so the same service can run in several.
    if app is None:
        app = App()
    charts = tuple(ArrangerApp(app, environment, service) for service in services)
    owners = {}
    for chart in charts:
        for obj in chart.to_json():
            metadata = obj["metadata"]
            group = (
                obj["apiVersion"].partition("/")[0] if "/" in obj["apiVersion"] else ""
            )
            key = (group, obj["kind"], metadata.get("namespace"), metadata["name"])
            if key in owners:
                raise ValueError(
                    f"Duplicate {obj['kind']} {metadata['name']!r} in charts "
                    f"{owners[key]!r} and {chart.node.id!r}."
                )
            owners[key] = chart.node.id
    return charts


def service_chart(
    app: App, environment: Environment, services: tuple[Service, ...]
) -> Chart:
    """Compatibility entry point for callers expecting an aggregate chart."""
    chart = Chart(
        app,
        environment.name,
        labels=environment.labels,
        namespace=environment.namespace,
    )
    for service in services:
        _add_service(chart, environment, service)
    return chart


def _synth_in_isolated_workspace(environment, services):
    """Synthesize the selected charts in their own workspace and read dist YAML."""
    with TemporaryDirectory(prefix=f"arranger-cdk8s-{environment.name}-") as workspace:
        dist = Path(workspace) / "dist"
        app = App(outdir=str(dist))
        service_charts(environment, services, app=app)
        app.synth()
        rendered_manifests = {}
        for generated_path in sorted(dist.rglob("*.yaml")):
            if generated_path.name in rendered_manifests:
                raise ValueError(
                    f"Duplicate manifest filename {generated_path.name!r}."
                )
            rendered_manifests[generated_path.name] = (
                generated_path.read_bytes().strip()
            )
        return rendered_manifests


def _patch_rules(patches):
    if not patches:
        return []
    rules = json.loads(patches)
    if not isinstance(rules, list) or not all(
        isinstance(rule, dict)
        and set(rule) == {"key", "value", "new_value"}
        and isinstance(rule["key"], str)
        and rule["key"]
        for rule in rules
    ):
        raise ValueError("Patches must be a JSON list of key/value/new_value rules.")
    return rules


def _prepare_manifest(content, rules, label_filter):
    manifests = []
    for manifest in yaml.safe_load_all(content):
        if manifest is None:
            continue
        if not isinstance(manifest, dict):
            raise ValueError("A rendered manifest must be a YAML object.")
        for rule in rules:
            manifest = PatchK8sManifest(struct=manifest, patch=rule).add()
        if label_filter.match(manifest):
            manifests.append(manifest)
    if not manifests:
        return b""
    return yaml.safe_dump_all(manifests, sort_keys=False).encode().strip()


def generate(
    project: Project,
    environment_name: str,
    selection: tuple[str, ...],
    output: Path,
    *,
    patches: str | None = None,
    labels: str | None = None,
    skip_labels: str | None = None,
) -> Path:
    environment = project.environment(environment_name)
    services = project.services_for(environment_name, selection)
    rules = _patch_rules(patches)
    label_filter = K8sManifestLabelFilter(labels=labels, skip_labels=skip_labels)
    rendered = _synth_in_isolated_workspace(environment, services)
    documents = {}
    for service in services:
        filename = f"{service.name}.k8s.yaml"
        if not (content := rendered.get(filename)):
            raise ValueError(
                f"CDK8s did not generate any manifests for {service.name}."
            )
        if rules or labels or skip_labels:
            content = _prepare_manifest(content, rules, label_filter)
        documents[filename] = content
    selected = [content for content in documents.values() if content]
    if not selected:
        raise ValueError("No Kubernetes resources match the manifest selection.")
    root = output.resolve() / "kubernetes"
    for filename, content in documents.items():
        path = root / environment.name / filename
        if content:
            replace_file(path, content + b"\n")
        else:
            path.unlink(missing_ok=True)
    return replace_file(
        root / (environment.name + ".yaml"), b"\n---\n".join(selected) + b"\n"
    )
