"""Public Invoke collection for project-owned tools."""

from dataclasses import dataclass
from functools import wraps
from inspect import Parameter, signature
import os
import re
import subprocess

from invoke import Collection, task as invoke_task
from invoke.exceptions import Exit, UnexpectedExit

from arranger_automation.sdlc.task_audit import (
    add_audited_task,
    contribute_execution_context,
)
from arranger_core.context import (
    Environment,
    Project,
    Service,
    Stack,
    Tenant,
    find,
    load_project,
)
from arranger_globals import to_kebab
from arranger_metadata.journal import operation


def _identifier(name):
    if not isinstance(name, str) or not re.fullmatch(
        r"[a-z0-9][a-z0-9_.+-]{0,62}", name
    ):
        raise ValueError(f"Invalid tool or action ID: {name!r}.")
    return name


def _revision():
    """Only publish the current checkout ID and branch, never origin URLs."""
    if not os.environ.get("ARRANGER_METADATA_WRITER_URL"):
        return {}
    try:
        git = subprocess.run(
            ["git", "rev-parse", "HEAD", "--abbrev-ref", "HEAD"],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
        )
    except (OSError, UnicodeError, subprocess.TimeoutExpired):
        return {}
    lines = git.stdout.splitlines()
    if (
        git.returncode
        or len(lines) != 2
        or not re.fullmatch(r"[a-f0-9]{40,64}", lines[0])
    ):
        return {}
    return {
        "git_commit": lines[0],
        **({"git_branch": lines[1]} if lines[1] != "HEAD" else {}),
    }


@dataclass(frozen=True)
class TaskTarget:
    """Resolved objects for task code. Only identifiers are published to the journal."""

    project: Project
    tenant: Tenant
    environment: Environment | None = None
    service: Service | None = None
    stack: Stack | None = None

    def metadata(self):
        fields = {"tenant": self.tenant.name}
        if self.environment:
            fields.update(
                environment=self.environment.name, namespace=self.environment.namespace
            )
        if self.service:
            fields["services"] = [self.service.name]
        if self.stack:
            fields["stack"] = self.stack.name
        return fields


def _resolve_target(target, arguments):
    if not target:
        return None
    project = load_project(arguments.get("config"))
    if target == "stack":
        stack = project.stack(arguments["tenant"], arguments["stack"])
        return TaskTarget(
            project, find(project.tenants, stack.tenant, "tenant"), stack=stack
        )
    env = project.environment(arguments["environment"])
    tenant = find(project.tenants, env.tenant, "tenant")
    service = None
    if target == "service":
        name = arguments["service"]
        if name == "all-services" or name in env.service_groups:
            raise ValueError("A service target requires a single service ID.")
        (service,) = project.services_for(env.name, (name,))
    return TaskTarget(project, tenant, env, service)


def _cli_signature(parameters, selectors, target):
    """Invoke sees selector flags in place of a keyword-only TaskTarget."""
    param = parameters.parameters.get("target")
    if not param or param.annotation not in (TaskTarget, "TaskTarget"):
        for field in selectors:
            if field not in parameters.parameters:
                raise ValueError(
                    f"Missing task parameter {field!r} for {target} target."
                )
        return parameters
    if (
        not selectors
        or param.kind != Parameter.KEYWORD_ONLY
        or param.default is not Parameter.empty
    ):
        raise ValueError(
            "Use a required keyword-only target: TaskTarget with a declared target."
        )
    if any(field in parameters.parameters for field in selectors):
        raise ValueError("TaskTarget already supplies the target selectors.")
    flags = [Parameter(name, Parameter.KEYWORD_ONLY) for name in selectors]
    exposed = list(parameters.parameters.values())
    index = exposed.index(param)
    exposed[index : index + 1] = flags
    return parameters.replace(parameters=exposed)


class TaskCollection(Collection):
    """Named Invoke collection with automatic audit and tool lifecycle events."""

    def task(self, *, tool, action, read_only, target=None, **options):
        """Register an Invoke task. Only declared target IDs are sent to View."""
        if not self.name:
            raise ValueError("Give the task collection a name.")
        if not isinstance(read_only, bool):
            raise ValueError("Declare read_only as a boolean.")
        targets = {
            None: (),
            "environment": ("environment",),
            "service": ("environment", "service"),
            "stack": ("tenant", "stack"),
        }
        if target not in targets:
            raise ValueError("Choose environment, service or stack as the target.")
        metadata = {
            "tool": _identifier(tool),
            "action": _identifier(action),
            "read_only": read_only,
        }

        def register(func):
            original = signature(func)
            parameters = _cli_signature(original, targets[target], target)
            name = to_kebab(options.get("name") or func.__name__)
            qualified = f"{self.name}.{name}"
            reserved = {name}
            for alias in options.get("aliases", ()):
                key = self.transform(alias)
                if key in reserved:
                    raise ValueError(f"Duplicate task alias {alias!r}.")
                reserved.add(key)
            for key in reserved:
                if key in self.tasks or key in self.collections:
                    raise ValueError(f"Duplicate task {self.name}.{key}.")

            @wraps(func)
            def run(*args, **kwargs):
                bound = parameters.bind(*args, **kwargs)
                bound.apply_defaults()
                details = {**metadata, **_revision()}
                with operation("tool", qualified, **details) as event:
                    try:
                        event["failure_stage"] = "validation"
                        resolved = _resolve_target(target, bound.arguments)
                        if resolved is not None:
                            details.update(resolved.metadata())
                        if parameters is not original:
                            for field in targets[target]:
                                kwargs.pop(field)
                            kwargs["target"] = resolved
                        event.update(details)
                        event.pop("failure_stage")
                        result = func(*args, **kwargs)
                        event["exit_code"] = 0
                        return result
                    except UnexpectedExit as exc:
                        event["exit_code"] = exc.result.exited
                        raise
                    except Exit as exc:
                        event["exit_code"] = exc.code
                        raise
                    finally:
                        contribute_execution_context(metadata)

            run.__signature__ = parameters
            task_options = dict(options)
            if parameters is not original:
                task_options.setdefault("positional", [])
            command = invoke_task(**task_options)(run)
            add_audited_task(self, command, name=name, namespace=self.name)
            return command

        return register
