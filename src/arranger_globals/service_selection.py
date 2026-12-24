"""Expand a selection in one environment's service allowlist."""

from collections.abc import Mapping


def resolve_environment_services(
    all_services: tuple[str, ...],
    groups: Mapping[str, tuple[str, ...]],
    selection: tuple[str, ...] = (),
) -> tuple[str, ...]:
    """Expand all-services, a group such as all-ui or a list of service IDs."""
    if not selection:
        return all_services

    aliases = {*groups, "all-services"}
    alias_hits = [name for name in selection if name in aliases]
    if alias_hits:
        if len(selection) != 1:
            raise ValueError("Select a service group on its own.")
        group = alias_hits[0]
        return all_services if group == "all-services" else groups[group]
    return tuple(dict.fromkeys(selection))
