from typing import Any


def extract_workload_images(*, doc: dict[str, Any]) -> list[str]:
    """
    Extract image references from a workload pod template.

    Supports `Deployment` and `StatefulSet` documents and returns images from both
    `initContainers` and `containers`.
    """
    if "kind" not in doc:
        return []
    kind = str(doc["kind"])
    if kind not in {"Deployment", "StatefulSet"}:
        return []

    if "spec" not in doc or not isinstance(doc["spec"], dict):
        return []
    spec = doc["spec"]

    if "template" not in spec or not isinstance(spec["template"], dict):
        return []
    template = spec["template"]

    if "spec" not in template or not isinstance(template["spec"], dict):
        return []
    pod_spec = template["spec"]

    images: list[str] = []
    # Prefer main containers over initContainers so downstream logic that selects a
    # "representative" image (e.g. ECR tag resolution) uses the app image by default.
    for key in ("containers", "initContainers"):
        if key not in pod_spec:
            continue
        items = pod_spec[key]
        if not isinstance(items, list):
            continue
        for c in items:
            if not isinstance(c, dict):
                continue
            if "image" not in c or not c["image"]:
                continue
            images.append(str(c["image"]))

    return images
