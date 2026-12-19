"""The commit and release tag this process was built from — not the catalog's arranger sha."""

from __future__ import annotations

import subprocess
from pathlib import Path

UNKNOWN = "unknown"
REPO_ROOT = Path(__file__).resolve().parents[1]


def git_sha() -> str:
    return _stamp_or_git("git-sha", ["git", "rev-parse", "HEAD"])


def version() -> str:
    """`v0.23.1` on the tagged commit, `v0.23.1-3-g9bd4de7` past it; the `v` is dropped."""
    text = _stamp_or_git("version", ["git", "describe", "--tags", "--match", "v[0-9]*"])
    return text[1:] if text.startswith("v") else text


def _stamp_or_git(stamp_name: str, command: list[str]) -> str:
    stamp = REPO_ROOT / stamp_name
    if stamp.is_file():
        text = stamp.read_text().strip()
        if text:
            return text
    try:
        out = subprocess.check_output(
            command,
            cwd=REPO_ROOT,
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return UNKNOWN
    return out or UNKNOWN
