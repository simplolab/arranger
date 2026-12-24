"""One installed project owns its configuration and task collections."""

from dataclasses import dataclass
from importlib.metadata import entry_points

from invoke import Collection, Program

from arranger_core.configuration import ProjectConfig
from arranger_core.context import Project, project_scope


@dataclass(frozen=True)
class ProjectPlugin:
    project: Project | ProjectConfig
    tasks: tuple[Collection, ...] = ()

    def run(self):
        """Console script entry point, also usable when multiple projects are installed."""
        from . import _collection

        if not isinstance(self.project, (Project, ProjectConfig)):
            raise TypeError("A project plugin requires a Project or ProjectConfig.")
        if any(
            not isinstance(item, Collection) or not item.name for item in self.tasks
        ):
            raise ValueError("Project tasks must be named Invoke collections.")
        namespace = _collection(*self.tasks)
        project = (
            self.project.resolve()
            if isinstance(self.project, ProjectConfig)
            else self.project
        )
        with project_scope(project):
            Program(namespace=namespace, name="Arranger", binary="arranger").run()


def installed_project() -> ProjectPlugin | None:
    entries = tuple(entry_points(group="arranger.projects"))
    if not entries:
        return None
    if len(entries) != 1:
        names = ", ".join(sorted(item.name for item in entries))
        raise ValueError(
            f"Multiple Arranger projects installed ({names}). Use the project's console script or separate virtual environments."
        )
    plugin = entries[0].load()
    if not isinstance(plugin, ProjectPlugin):
        raise TypeError(f"Entry point {entries[0].name!r} must export a ProjectPlugin.")
    return plugin
