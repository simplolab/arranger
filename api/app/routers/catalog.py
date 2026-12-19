"""Catalog endpoints: tenants, environments, services, terraform stacks."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query

from ..config import Settings
from ..dependencies import (
    get_audit_days,
    get_k8s_state_store,
    get_repository,
    get_settings,
    get_timezone,
)
from ..k8s_state import (
    K8sStateError,
    attach_row_tags,
    index_contains_service,
    normalize_environment_name,
    read_all_indexes,
    shape_k8s_index,
)
from ..repository import MetadataRepository

router = APIRouter(prefix="/api/v1")

# The window of the operation counters on environments and stacks. The last
# operation is reported whatever its age.
DEFAULT_ACTIVITY_DAYS = 30


@router.get("/catalog/syncs/latest")
def latest_sync(repository: MetadataRepository = Depends(get_repository)) -> dict[str, Any]:
    sync = repository.latest_sync()
    if sync is None:
        raise HTTPException(status_code=404, detail="catalog has never been synced")
    return sync


@router.get("/tenants")
def tenants(repository: MetadataRepository = Depends(get_repository)) -> list[dict[str, Any]]:
    return repository.tenants()


@router.get("/tenants/{name}")
def tenant(name: str, repository: MetadataRepository = Depends(get_repository)) -> dict[str, Any]:
    row = repository.tenant(name)
    if row is None:
        raise HTTPException(status_code=404, detail=f"tenant '{name}' not found")
    return row


@router.get("/environments")
def environments(
    tenant: str | None = Query(default=None),
    days: int = Query(default=DEFAULT_ACTIVITY_DAYS, ge=1),
    settings: Settings = Depends(get_settings),
    repository: MetadataRepository = Depends(get_repository),
) -> list[dict[str, Any]]:
    return repository.environments(tenant=tenant, days=min(days, settings.max_stats_days))


@router.get("/environments/{name}")
def environment(
    name: str,
    days: int = Query(default=DEFAULT_ACTIVITY_DAYS, ge=1),
    settings: Settings = Depends(get_settings),
    repository: MetadataRepository = Depends(get_repository),
) -> dict[str, Any]:
    row = repository.environment(name, days=min(days, settings.max_stats_days))
    if row is None:
        raise HTTPException(status_code=404, detail=f"environment '{name}' not found")
    return row


@router.get("/environments/{name}/k8s-state")
def environment_k8s_state(
    name: str,
    store: Any = Depends(get_k8s_state_store),
) -> dict[str, Any]:
    if store is None:
        raise HTTPException(
            status_code=501,
            detail="k8s state is not configured: set K8S_STATES_BUCKET",
        )
    environment = normalize_environment_name(name)
    try:
        payload = store.get_index(environment)
    except K8sStateError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    if payload is None:
        raise HTTPException(
            status_code=404,
            detail=f"no k8s state index for environment '{environment}'",
        )
    return attach_row_tags(shape_k8s_index(payload))


@router.get("/k8s-states")
def k8s_states(store: Any = Depends(get_k8s_state_store)) -> dict[str, Any]:
    """Every stand's k8s snapshot in one request (the sidebar's service list).

    The reads run inside this request, a few at a time, instead of one request
    per stand that would each hold a worker thread of the API.
    """
    lister = getattr(store, "list_index_environments", None)
    if store is None or not callable(lister):
        return {"environments": {}, "errors": {}}
    try:
        names = lister()
    except K8sStateError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    environments, errors = read_all_indexes(store, names)
    return {"environments": environments, "errors": errors}


@router.get("/k8s-state")
def k8s_state_indexes(
    service: str | None = Query(default=None),
    store: Any = Depends(get_k8s_state_store),
) -> list[str]:
    lister = getattr(store, "list_index_environments", None)
    if not callable(lister):
        return []
    try:
        names = lister()
        if not service:
            return names
        getter = getattr(store, "get_index", None)
        if not callable(getter):
            return []
        return [name for name in names if index_contains_service(getter(name), service)]
    except K8sStateError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/services")
def services(
    environment: str | None = Query(default=None),
    tenant: str | None = Query(default=None),
    repository: MetadataRepository = Depends(get_repository),
) -> list[dict[str, Any]]:
    return repository.services(environment=environment, tenant=tenant)


@router.get("/services/{name}")
def service(name: str, repository: MetadataRepository = Depends(get_repository)) -> dict[str, Any]:
    row = repository.service(name)
    if row is None:
        raise HTTPException(status_code=404, detail=f"service '{name}' not found")
    return row


@router.get("/services/{name}/repos")
def service_repos(
    name: str, repository: MetadataRepository = Depends(get_repository)
) -> list[dict[str, Any]]:
    return repository.service_repos(name)


@router.get("/dependencies")
def dependencies(
    service: str | None = Query(default=None),
    repository: MetadataRepository = Depends(get_repository),
) -> list[dict[str, Any]]:
    """Every active dependency edge; `service` narrows it to one endpoint."""
    return repository.dependencies(service=service)


@router.get("/findings/red-tests")
def red_test_pairs(
    repository: MetadataRepository = Depends(get_repository),
) -> dict[str, Any]:
    """Tests whose last run of that selector in an environment failed.

    A later success of the same selector drops them. Names come from the run's
    CTRF report; a run that died before the report still names its selector.
    """
    items = repository.red_test_pairs()
    return {"items": items, "total": len(items)}


@router.get("/findings/red-services")
def red_service_pairs(
    repository: MetadataRepository = Depends(get_repository),
) -> dict[str, Any]:
    """Services whose last mutating operation in an environment failed.

    A later success for that same pair drops it. Diffs and generate do not count.
    """
    items = repository.red_service_pairs()
    return {"items": items, "total": len(items)}


@router.get("/terraform/stacks")
def terraform_stacks(
    tenant: str | None = Query(default=None),
    days: int = Query(default=DEFAULT_ACTIVITY_DAYS, ge=1),
    settings: Settings = Depends(get_settings),
    repository: MetadataRepository = Depends(get_repository),
) -> list[dict[str, Any]]:
    return repository.terraform_stacks(tenant=tenant, days=min(days, settings.max_stats_days))


@router.get("/terraform/drift-runs/latest")
def latest_drift_run(
    repository: MetadataRepository = Depends(get_repository),
) -> dict[str, Any]:
    """The last nightly drift scan. `run_id` is `null` when none has ever run."""
    return repository.latest_drift_run()


@router.get("/terraform/drift-runs/latest/stacks")
def latest_drift_run_stacks(
    tenant: str | None = Query(default=None),
    repository: MetadataRepository = Depends(get_repository),
) -> dict[str, Any]:
    """Per-stack rows of that same run, by tenant then stack."""
    return repository.latest_drift_run_stacks(tenant=tenant)


@router.get("/terraform/stack-dependencies")
def terraform_stack_dependencies(
    repository: MetadataRepository = Depends(get_repository),
) -> list[dict[str, Any]]:
    """The stack DAG as a flat edge list; consumers walk it themselves."""
    return repository.terraform_stack_dependencies()


@router.get("/terraform/tiers")
def terraform_tiers(
    repository: MetadataRepository = Depends(get_repository),
) -> list[dict[str, Any]]:
    return repository.terraform_tiers()


@router.get("/ansible/inventories")
def ansible_inventories(
    days: int = Query(default=DEFAULT_ACTIVITY_DAYS, ge=1),
    settings: Settings = Depends(get_settings),
    repository: MetadataRepository = Depends(get_repository),
) -> list[dict[str, Any]]:
    """Hosts carry name, address and port only. Inventory variables are never exported."""
    return repository.ansible_inventories(days=min(days, settings.max_stats_days))


@router.get("/ceph-clusters")
def ceph_clusters(
    repository: MetadataRepository = Depends(get_repository),
) -> list[dict[str, Any]]:
    return repository.ceph_clusters()


@router.get("/users")
def users(
    days: int | None = Depends(get_audit_days),
    tz: str = Depends(get_timezone),
    repository: MetadataRepository = Depends(get_repository),
) -> dict[str, Any]:
    """Everyone who ran something. Omitted or `all` days is all time."""
    return repository.users(days=days, tz=tz)


@router.get("/secret-keys")
def secret_keys(
    tenant: str | None = Query(default=None),
    repository: MetadataRepository = Depends(get_repository),
) -> list[dict[str, Any]]:
    """Secret names and key names only. Values are never in the catalog."""
    return repository.secret_keys(tenant=tenant)
