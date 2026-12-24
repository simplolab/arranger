"""Resolve a service selection into tenant infrastructure and environment charts."""

from dataclasses import asdict, dataclass
from graphlib import TopologicalSorter

from .context import Project, Service, Stack


@dataclass(frozen=True)
class LayerPlan:
    tenant: str
    stacks: tuple[Stack, ...]
    services: tuple[Service, ...]

    def steps(self, project: Project):
        for stack in self.stacks:
            yield {
                "kind": "terraform",
                "tenant": self.tenant,
                "stack": stack.name,
                "depends_on": list(stack.dependencies),
                "wait": [
                    asdict(check)
                    for checks in stack.provides.values()
                    for check in checks
                ],
            }
        for item in self.services:
            namespace = project.environment(item.environment).namespace
            yield {
                "kind": "kubernetes",
                "tenant": self.tenant,
                "namespace": namespace,
                "environment": item.environment,
                "service": item.name,
                "depends_on": list(item.dependencies),
                "requires_infra": project.service_infra(item),
                "wait": [
                    asdict(check)
                    | {"name": check.name or item.name, "namespace": namespace}
                    for check in item.readiness
                ],
            }


def layer_plan(
    project: Project, environments: tuple[str, ...], selection: tuple[str, ...]
) -> LayerPlan:
    envs = [project.environment(name) for name in dict.fromkeys(environments)]
    if not envs or len({e.tenant for e in envs}) != 1:
        raise ValueError("Select environments belonging to one tenant.")
    if len({e.namespace for e in envs}) != len(envs):
        raise ValueError("Each selected environment needs a distinct namespace.")
    tenant = envs[0].tenant
    managed = {w.environment.name for stack in project.stacks for w in stack.workloads}
    graph = TopologicalSorter()
    services = {}
    for env in envs:
        if env.name in managed:
            raise ValueError(f"{env.name} workloads are already managed by Terraform.")
        available = {s.name: s for s in project.services_for(env.name)}
        pending = list(reversed(project.services_for(env.name, selection)))
        while pending:
            item = pending.pop()
            key = (env.name, item.name)
            if key in services:
                continue
            services[key] = item
            graph.add(key, *((env.name, dep) for dep in item.dependencies))
            pending.extend(available[name] for name in reversed(item.dependencies))
    ordered = tuple(services[key] for key in graph.static_order())
    stacks = {}
    for service in ordered:
        for provider in project.service_infra(service).values():
            if provider in stacks:
                continue
            for stack in project.stack_order(tenant, provider):
                stacks[stack.name] = stack
    return LayerPlan(tenant, tuple(stacks.values()), ordered)
