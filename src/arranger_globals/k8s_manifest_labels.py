"""
Shared Kubernetes label contracts.

These constants and helpers are used across:
- manifest generation (`arranger_cdk8s`)
- SDLC/state management (`arranger_automation`)
"""

from __future__ import annotations

K8S_EPHEMERAL_LABEL_KEYS: tuple[str, ...] = (
    "app.kubernetes.io/arranger_git_ref",
    "app.kubernetes.io/arranger_git_branch",
    "app.kubernetes.io/generated_at",
)


def k8s_ephemeral_labels(
    *,
    arranger_git_ref: str,
    arranger_git_branch: str,
    generated_at: str,
) -> dict[str, str]:
    return {
        "app.kubernetes.io/arranger_git_ref": arranger_git_ref,
        "app.kubernetes.io/arranger_git_branch": arranger_git_branch,
        "app.kubernetes.io/generated_at": generated_at,
    }
