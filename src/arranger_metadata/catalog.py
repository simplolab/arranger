"""Project the resolved context into the catalog consumed by Arranger View."""

from collections import defaultdict
from datetime import datetime, timezone
from importlib.metadata import version
import json
import platform

from arranger_core.context import Project

from .store import connect, migrate, query


def _group(items):
    groups = defaultdict(list)
    for item in items:
        groups[item.name].append(item)
    return groups


def _common(items, attribute):
    values = {getattr(item.construct, attribute) for item in items}
    return values.pop() if len(values) == 1 else None


def _source_file(items):
    module = _common(items, "__module__")
    if module and module.startswith(
        (
            "arranger_cdktn.arranger_terraform_stacks.",
            "arranger_cdk8s.arranger_services.",
        )
    ):
        return "src/" + module.replace(".", "/") + ".py"
    return None


def catalog_rows(project: Project):
    tenants = {tenant.name: tenant for tenant in project.tenants}
    environments = {env.name: env for env in project.environments}
    stacks = _group(project.stacks)
    services = _group(project.services)
    rows = defaultdict(list)
    for tenant in project.tenants:
        names = [stack.name for stack in project.stacks if stack.tenant == tenant.name]
        cluster_type = "kubernetes" if tenant.cluster else None
        rows["tenant"].append(
            (
                tenant.name,
                None,
                None,
                tenant.cluster,
                cluster_type,
                tenant.description,
                "[]",
                None,
                None,
                json.dumps(names),
                "[]",
                "{}",
                None,
            )
        )
    for env in project.environments:
        rows["environment"].append(
            (env.name, env.tenant, tenants[env.tenant].cluster, False, None)
        )
    for name, instances in services.items():
        tenant_names = sorted(
            {environments[item.environment].tenant for item in instances}
        )
        rows["service"].append(
            (
                name,
                _common(instances, "__name__"),
                _common(instances, "__module__"),
                "Kubernetes",
                "cdk8s",
                _common(instances, "__doc__"),
                "[]",
                json.dumps(tenant_names),
                json.dumps(
                    sorted(
                        {
                            check
                            for item in instances
                            for check in item.dependency_checks
                        }
                    )
                ),
                _source_file(instances),
            )
        )
        for item in instances:
            env = environments[item.environment]
            rows["service_environment"].append(
                (name, env.name, env.tenant, item.parameters.get("image"), None)
            )
            for check, provider in project.service_infra(item).items():
                rows["dependency"].append(
                    (
                        name,
                        check,
                        "requires_infra",
                        "arranger_dependency_checks",
                        tenants[env.tenant].cluster or "",
                        env.name,
                        provider,
                        "",
                    )
                )
            for dependency in dict.fromkeys(item.dependencies):
                rows["dependency"].append(
                    (
                        name,
                        dependency,
                        "depends_on",
                        "config",
                        tenants[env.tenant].cluster or "",
                        env.name,
                        "",
                        "",
                    )
                )
    for name, instances in stacks.items():
        dependencies = sorted({dep for item in instances for dep in item.dependencies})
        descriptions = {
            item.description or item.construct.__doc__ for item in instances
        }
        rows["terraform_stack"].append(
            (
                name,
                _common(instances, "__name__"),
                _common(instances, "__module__"),
                descriptions.pop() if len(descriptions) == 1 else None,
                "terraform",
                None,
                json.dumps(dependencies),
                json.dumps([item.tenant for item in instances]),
                _source_file(instances),
                "{}",
            )
        )
        for dependency in dependencies:
            rows["terraform_stack_dependency"].append(
                (name, dependency, "depends_on", "config")
            )
    return rows


TABLES = {
    "tenant": "tenants",
    "environment": "environments",
    "service": "services",
    "service_environment": "service_environment_map",
    "dependency": "dependencies",
    "terraform_stack": "terraform_stacks",
    "terraform_stack_dependency": "terraform_stack_dependencies",
}


def sync_catalog(project: Project):
    rows = catalog_rows(project)
    counts = {key: len(rows[key]) for key in TABLES}
    tools = [{"name": "python", "version": platform.python_version()}]
    tools.extend(
        {"name": name, "version": version(name)}
        for name in ("cdktn", "cdk8s", "invoke")
    )
    clusters = {t.cluster for t in project.tenants if t.cluster}
    with connect() as connection, connection.cursor() as cursor:
        migrate(cursor)
        for key, table in TABLES.items():
            if rows[key]:
                cursor.executemany(query("catalog_upsert_" + key), rows[key])
            # All upserts use the transaction timestamp. Keep historical links intact.
            cursor.execute(
                f"UPDATE arranger_metadata.{table} SET is_active = FALSE, deleted_at = now() WHERE is_active AND last_synced_at < now()"
            )
        cursor.execute(
            query("catalog_insert_sync"),
            (
                None,
                None,
                datetime.now(timezone.utc),
                "arranger",
                counts["tenant"],
                counts["environment"],
                counts["service"],
                counts["service_environment"],
                0,
                counts["dependency"],
                0,
                counts["terraform_stack"],
                counts["terraform_stack_dependency"],
                0,
                0,
                0,
                len(clusters),
                None,
                "[]",
                json.dumps({"tools": tools, "terraform_providers": []}),
            ),
        )
        return {"sync_id": cursor.fetchone()[0], "counts": counts}
