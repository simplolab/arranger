"""Build one CDK8s chart per service, shared by the CLI and Terraform."""

from pathlib import Path
from tempfile import TemporaryDirectory

from cdk8s import App, Chart
from constructs import Construct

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


def generate(
    project: Project, environment_name: str, selection: tuple[str, ...], output: Path
) -> Path:
    environment = project.environment(environment_name)
    services = project.services_for(environment_name, selection)
    with TemporaryDirectory(prefix="arranger-k8s-") as stage:
        app = App(outdir=stage)
        service_charts(environment, services, app=app)
        app.synth()
        documents = {}
        for service in services:
            path = Path(stage) / f"{service.name}.k8s.yaml"
            if not path.is_file() or not (content := path.read_bytes().strip()):
                raise ValueError(
                    f"CDK8s did not generate any manifests for {service.name}."
                )
            documents[path.name] = content
    root = output.resolve() / "kubernetes"
    for filename, content in documents.items():
        replace_file(root / environment.name / filename, content + b"\n")
    combined = b"\n---\n".join(documents.values()) + b"\n"
    return replace_file(root / (environment.name + ".yaml"), combined)
