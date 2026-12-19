"""Which catalog repository builds an image.

The image name is often the service name. `arranger-operator` is the image
built by the `arranger-operator` repository of `arranger-operator-api`.
"""

from __future__ import annotations

from typing import Any


def image_repo_owners(rows: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    """Map an image repository to the one catalog repo that builds it.

    A service whose name is the image name wins. Otherwise the only service
    that records that image wins. That service must have exactly one repo with
    the image. Several services and no name match, or several repos on the
    winner, stay unresolved so the page does not pick a repo.
    """

    by_image: dict[str, dict[str, list[dict[str, Any]]]] = {}
    for row in rows:
        image = row.get("image_name")
        service = row.get("service_name")
        if not image or not service or not row.get("repo_name"):
            continue
        by_image.setdefault(image, {}).setdefault(service, []).append(row)

    owners: dict[str, dict[str, Any]] = {}
    for image, by_service in by_image.items():
        if image in by_service:
            chosen = by_service[image]
        elif len(by_service) == 1:
            chosen = next(iter(by_service.values()))
        else:
            continue
        if len(chosen) != 1:
            continue
        repo = chosen[0]
        owners[image] = {
            "service_name": repo["service_name"],
            "repo_name": repo["repo_name"],
            "gitlab_project": repo.get("gitlab_project"),
            "gitlab_url": repo.get("gitlab_url"),
            "image_name": image,
        }
    return owners
