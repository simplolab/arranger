"""Interpret Terraform plan JSON for drift and pending changes."""

import os

from typing import Any, FrozenSet, List, Mapping, Sequence, Tuple

VOLATILE_ATTRIBUTES: Mapping[str, FrozenSet[Tuple[str, ...]]] = {
    "aws_db_instance": frozenset({("latest_restorable_time",)}),
    "aws_iam_policy": frozenset({("attachment_count",)}),
    "aws_s3_bucket": frozenset({("cors_rule",), ("replication_configuration",)}),
    "restapi_object": frozenset({("api_data",), ("api_response",)}),
    "cloudflare_record": frozenset({("tags",)}),
    "opennebula_cluster": frozenset(
        {("datastores",), ("hosts",), ("virtual_networks",)}
    ),
    "opennebula_virtual_machine": frozenset({("nic", "security_groups")}),
    "opennebula_virtual_network_address_range": frozenset(
        {("custom",), ("hold_ips",), ("held_ips",)}
    ),
}

KUBERNETES_RESOURCE_PREFIX = "kubernetes_"

KUBERNETES_VOLATILE_PATHS: FrozenSet[Tuple[str, ...]] = frozenset(
    {("metadata", "resource_version")}
)

KUBERNETES_MANIFEST_TYPE = "kubernetes_manifest"

KUBERNETES_MANIFEST_SERVER_METADATA = (
    "creationTimestamp",
    "finalizers",
    "generation",
    "managedFields",
    "resourceVersion",
    "selfLink",
    "uid",
)

KUBERNETES_MANIFEST_VOLATILE_PATHS: FrozenSet[Tuple[str, ...]] = frozenset(
    {("object", "status")}
    | {("object", "metadata", name) for name in KUBERNETES_MANIFEST_SERVER_METADATA}
)


def drifted_resources(plan_json: Mapping[str, Any]) -> Tuple[str, ...]:
    """Which resources the cloud changed, as ``<action> <address> (<attributes>)``.

    A count alone cannot be triaged: the same address drifting across a dozen
    tenants is one bug in the code, while a lone address is somebody's manual
    edit, and only the address tells the two apart. The attributes then say
    whether an operator resized an instance or a clock moved.

    Volatile values are taken out of both sides first, so a resource left with
    nothing to disagree on is dropped: it carries no answer about the
    infrastructure, and it would drift in every scan.
    """
    return tuple(
        _resource_label(entry, attributes=attributes)
        for entry, _, attributes in _drift_entries(plan_json)
    )


def reverted_drift(plan_json: Mapping[str, Any]) -> Tuple[str, ...]:
    """The drift of a refreshed plan that the next apply would write back.

    A refresh also reports values that moved while the code still agrees with
    them: the echo of a block another resource manages, an attribute under
    ignore_changes, a state nobody refreshed after a neighbour changed. No
    apply touches them, so they say nothing about anybody editing the cloud.
    Only the attributes both drifted and reverted are named; a resource the
    plan cannot describe on either side stays whole. A value the plan only
    learns during apply is no revert: any other update on the resource leaves
    its computed echoes unknown.
    """
    if "resource_changes" not in plan_json:
        return ()

    planned = {
        change["address"]: change
        for change in plan_json["resource_changes"]
        if set(change["change"]["actions"]) != {"no-op"}
    }
    labels = []

    for entry, described, attributes in _drift_entries(plan_json):
        if entry["address"] not in planned:
            continue

        change = planned[entry["address"]]
        comparable, reverted = _changed_attributes(change)

        if described and comparable:
            attributes = attributes & (reverted - _unknown_attributes(change))

            if not attributes:
                continue

        labels.append(_resource_label(entry, attributes=attributes))

    return tuple(labels)


def _unknown_attributes(change: Mapping[str, Any]) -> FrozenSet[str]:
    unknown = change["change"]["after_unknown"]

    if not isinstance(unknown, Mapping):
        return frozenset()

    return frozenset(name for name, value in unknown.items() if _has_unknown(value))


def _has_unknown(value: Any) -> bool:
    if value is True:
        return True

    if isinstance(value, Mapping):
        return any(_has_unknown(nested) for nested in value.values())

    if isinstance(value, list):
        return any(_has_unknown(nested) for nested in value)

    return False


def _drift_entries(
    plan_json: Mapping[str, Any],
) -> List[Tuple[Mapping[str, Any], bool, FrozenSet[str]]]:
    if "resource_drift" not in plan_json:
        return []

    entries = []

    for entry in plan_json["resource_drift"]:
        described, attributes = _changed_attributes(entry)

        if described and not attributes:
            continue

        entries.append((entry, described, attributes))

    return entries


def _volatile_paths(resource_type: str) -> FrozenSet[Tuple[str, ...]]:
    if resource_type == KUBERNETES_MANIFEST_TYPE:
        return KUBERNETES_MANIFEST_VOLATILE_PATHS

    if resource_type.startswith(KUBERNETES_RESOURCE_PREFIX):
        return KUBERNETES_VOLATILE_PATHS

    if resource_type not in VOLATILE_ATTRIBUTES:
        return frozenset()

    return VOLATILE_ATTRIBUTES[resource_type]


def _changed_attributes(
    entry: Mapping[str, Any],
) -> Tuple[bool, FrozenSet[str]]:
    """Whether the two sides could be compared, and the names they differ on.

    A plan carrying no pair of objects describes nothing, and such a drift
    stays in the report: the scan cannot prove it is noise.
    """
    before = entry["change"]["before"]
    after = entry["change"]["after"]

    if not isinstance(before, Mapping) or not isinstance(after, Mapping):
        return False, frozenset()

    volatile = _volatile_paths(entry["type"])
    before = _without_volatile(before, paths=volatile)
    after = _without_volatile(after, paths=volatile)
    shared = set(before) & set(after)

    return True, frozenset(
        (set(before) ^ set(after))
        | {name for name in shared if before[name] != after[name]}
    )


def _without_volatile(value: Any, *, paths: FrozenSet[Tuple[str, ...]]) -> Any:
    """The value with every volatile path pruned out of it.

    Terraform writes a block as a list of objects, so a path walks through both
    mappings and lists to reach the leaf the provider keeps moving.
    """
    if not paths:
        return value

    if isinstance(value, Sequence) and not isinstance(value, str):
        return [_without_volatile(item, paths=paths) for item in value]

    if not isinstance(value, Mapping):
        return value

    pruned = {
        name: _without_volatile(
            nested,
            paths=frozenset(path[1:] for path in paths if path[0] == name),
        )
        for name, nested in value.items()
        if (name,) not in paths
    }

    return pruned


def changed_resources(plan_json: Mapping[str, Any]) -> Tuple[str, ...]:
    if "resource_changes" not in plan_json:
        return ()

    return tuple(
        _resource_label(change)
        for change in plan_json["resource_changes"]
        if set(change["change"]["actions"]) != {"no-op"}
    )


def _resource_label(
    change: Mapping[str, Any], *, attributes: FrozenSet[str] = frozenset()
) -> str:
    label = f"{'/'.join(change['change']['actions'])} {change['address']}"

    if not attributes:
        return label

    return f"{label} ({', '.join(sorted(attributes))})"


def resolve_drift_shard(
    *,
    shard_index: int | str | None,
    shard_count: int | str | None,
    env: Mapping[str, str] | None = None,
) -> Tuple[int, int]:
    source = os.environ if env is None else env
    raw_count = (
        shard_count
        if shard_count is not None
        else (
            source["ARRANGER_DRIFT_SHARD_COUNT"]
            if "ARRANGER_DRIFT_SHARD_COUNT" in source
            else "1"
        )
    )
    raw_index = (
        shard_index
        if shard_index is not None
        else (
            source["JOB_COMPLETION_INDEX"] if "JOB_COMPLETION_INDEX" in source else "0"
        )
    )
    try:
        resolved_count = int(raw_count)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f">> shard_count should be a positive integer. Got: {raw_count!r}."
        ) from exc
    try:
        resolved_index = int(raw_index)
    except (TypeError, ValueError) as exc:
        raise ValueError(
            f">> shard_index should be a non-negative integer. Got: {raw_index!r}."
        ) from exc
    if resolved_count < 1:
        raise ValueError(f">> shard_count should be >= 1. Got: {resolved_count}.")
    if resolved_index < 0 or resolved_index >= resolved_count:
        raise ValueError(
            f">> shard_index should satisfy 0 <= shard_index < {resolved_count}. "
            f"Got: {resolved_index}."
        )
    return resolved_index, resolved_count


def shard_tenants(
    tenants: Sequence[str],
    *,
    shard_index: int,
    shard_count: int,
    stack_counts: Mapping[str, int] | None = None,
) -> List[str]:
    resolve_drift_shard(shard_index=shard_index, shard_count=shard_count)
    if shard_count == 1:
        return list(tenants)

    if stack_counts is None:
        raise ValueError("stack_counts is required for sharding.")
    weights = {tenant: stack_counts.get(tenant, 0) for tenant in tenants}

    ordered = sorted(tenants, key=lambda tenant: (-weights[tenant], tenant))
    buckets: List[List[str]] = [[] for _ in range(shard_count)]
    loads = [0] * shard_count
    for tenant in ordered:
        target = min(
            range(shard_count),
            key=lambda idx: (loads[idx], len(buckets[idx]), idx),
        )
        buckets[target].append(tenant)
        loads[target] += max(1, weights[tenant])

    return sorted(buckets[shard_index])


GIT_METADATA_RESOURCE = ("null_resource", "git_metadata")


def deployed_git_ref(plan_json: Mapping[str, Any]) -> str | None:
    """The git ref this stack was last deployed from, as recorded in its state.

    None when the state holds no marker. A stack whose pending plan found
    nothing at all is never asked: having nothing to restamp is itself the
    answer that it sits on the ref the scan ran from.
    """
    for resource in _prior_root_resources(plan_json):
        if (resource["type"], resource["name"]) != GIT_METADATA_RESOURCE:
            continue

        triggers = resource["values"]["triggers"]

        if triggers and "git_ref" in triggers:
            return triggers["git_ref"]

    return None


def _prior_root_resources(plan_json: Mapping[str, Any]) -> Sequence[Mapping[str, Any]]:
    node: Any = plan_json

    for key in ("prior_state", "values", "root_module", "resources"):
        if not isinstance(node, Mapping) or key not in node:
            return []
        node = node[key]

    return node
