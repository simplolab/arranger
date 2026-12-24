"""Bind operation events to the outer Invoke task."""

from contextvars import ContextVar, Token
from getpass import getuser
import os

from .origin import resolve_trace, root_origin

_CURRENT_INVOCATION_ID: ContextVar[str | None] = ContextVar(
    "arranger_current_invocation_id",
    default=None,
)


def current_invocation_id() -> str | None:
    return _CURRENT_INVOCATION_ID.get()


def bind_current_invocation_id(invocation_id: str) -> Token:
    return _CURRENT_INVOCATION_ID.set(invocation_id)


def reset_current_invocation_id(token: Token) -> None:
    _CURRENT_INVOCATION_ID.reset(token)


def execution_context(task: str, invocation_id: str) -> dict:
    actor = getuser()
    trace = resolve_trace(
        environ=os.environ,
        invocation_id=invocation_id,
        root=root_origin(environ=os.environ, initiator=actor),
    )
    return {
        "mode": "local",
        "initiator": actor,
        "invocation_id": invocation_id,
        "trace_id": trace["trace_id"],
        "parent": trace["parent"],
        "cli_command": "arranger " + task,
        "origin": trace["origin"],
    }
