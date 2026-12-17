"""The Arranger chart is assembled from services declared in the context."""

from pathlib import Path
from tempfile import TemporaryDirectory

from cdk8s import App, Chart
from constructs import Construct

from arranger_core.context import Project
from arranger_core.files import replace_file


def generate(
    project: Project, environment_name: str, selection: tuple[str, ...], output: Path
) -> Path:
    environment = project.environment(environment_name)
    services = project.services_for(environment_name, selection)
    with TemporaryDirectory(prefix="arranger-k8s-") as stage:
        app = App(outdir=stage)
        chart = Chart(
            app,
            environment.name,
            labels=environment.labels,
            namespace=environment.namespace,
        )
        for service in services:
            resource = service.construct(chart, service)
            if not isinstance(resource, Construct):
                raise ValueError(
                    f"{service.construct.__name__} must create a Kubernetes construct."
                )
        app.synth()
        manifests = sorted(Path(stage).glob("*.k8s.yaml"))
        if not manifests:
            raise ValueError("CDK8s did not generate any manifests.")
        contents = (
            b"\n---\n".join(path.read_bytes().strip() for path in manifests) + b"\n"
        )
        return replace_file(
            output.resolve() / "kubernetes" / (environment.name + ".yaml"), contents
        )
