"""Synthesize a stack and operate on it in its own Terraform working directory."""

from contextlib import contextmanager
from dataclasses import replace
import fcntl
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from cdktn import App, TerraformStack

from arranger_core.context import Stack
from arranger_core.files import replace_file

from .arranger_terraform_stacks.basic_stack import BasicStack
from .tenant_config import stack_config

ENGINES = ("terraform", "tofu")
ACTIONS = {
    "init": "init",
    "validate": "validate",
    "diff": "plan",
    "deploy": "apply",
    "destroy": "destroy",
}


def stack_directory(stack: Stack, output: Path) -> Path:
    return output.resolve() / "terraform" / stack.tenant / stack.name


@contextmanager
def stack_lock(directory: Path):
    directory.mkdir(parents=True, exist_ok=True)
    with (directory / ".arranger.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        yield


def _state_config(backend: dict, directory: Path) -> dict:
    # CDKTN places its implicit local state relative to the synthesis process.
    if not backend:
        backend = {
            "local": {"path": str(Path.cwd() / f"terraform.{directory.name}.tfstate")}
        }
    if len(backend) != 1:
        raise ValueError(f"Expected a single backend for {directory.name!r}.")
    kind, options = next(iter(backend.items()))
    options = dict(options)
    if kind == "local":
        path = directory / options.get("path", "terraform.tfstate")
        options["path"] = str(path.resolve())
    return {"backend": kind, "config": options}


def check_distinct_states(stacks: tuple[Stack, ...], output: Path) -> None:
    """Check all targets before applying any prerequisite."""
    states = {}
    for stack in stacks:
        state = _state_config(stack.backend, stack_directory(stack, output))
        for name, previous in states.items():
            if state == previous:
                raise ValueError(
                    f"Stacks {name!r} and {stack.name!r} share a Terraform state."
                )
        states[stack.name] = state


def _remote_states(stack: Stack, directory: Path) -> dict:
    states = {}
    current = _state_config(stack.backend, directory)
    for name, source in stack.sources.items():
        state = _state_config(source.backend, directory.parent / name)
        if state == current:
            raise ValueError(
                f"Stacks {name!r} and {stack.name!r} share a Terraform state."
            )
        states[name] = state
    return states


def _synthesize(stack: Stack, directory: Path) -> Path:
    with TemporaryDirectory(prefix="arranger-tf-") as stage:
        app = App(outdir=stage)
        if stack.sources:
            bindings = {
                param: f"${{data.terraform_remote_state.{name}.outputs.{output}}}"
                for name, source in stack.sources.items()
                for param, output in source.outputs.items()
            }
            stack = replace(stack, parameters=stack.parameters | bindings)
        if stack.tf_conf is not None or (
            isinstance(stack.construct, type)
            and issubclass(stack.construct, BasicStack)
        ):
            construct = stack.construct(
                scope=app, ns=stack.name, config=stack_config(stack)
            )
        else:
            construct = stack.construct(app, stack)
        if not isinstance(construct, TerraformStack):
            raise ValueError(
                f"{stack.construct.__name__} must create a TerraformStack."
            )
        if stack.sources:
            construct.add_override(
                "data.terraform_remote_state", _remote_states(stack, directory)
            )
        app.synth()
        source = Path(stage) / "stacks" / stack.name
        config = source / "cdk.tf.json"
        if not config.is_file():
            raise ValueError(f"Stack construct must synthesize as {stack.name!r}.")
        assets = source / "assets"
        if assets.is_dir():
            shutil.copytree(assets, directory / "assets", dirs_exist_ok=True)
        return replace_file(directory / config.name, config.read_bytes())


def synthesize(stack: Stack, output: Path) -> Path:
    directory = stack_directory(stack, output)
    with stack_lock(directory):
        return _synthesize(stack, directory)


def execute(
    stack: Stack, action: str, engine: str, output: Path, *, approve: bool = False
) -> None:
    if action not in ACTIONS:
        raise ValueError(f"Unknown Terraform action {action!r}.")
    if engine not in ENGINES:
        raise ValueError("Choose terraform or tofu as the Terraform engine.")
    if action in ("deploy", "destroy") and not approve:
        raise ValueError(f"tf.{action} requires --approve.")
    if shutil.which(engine) is None:
        raise ValueError(f"{engine} is not on PATH.")
    directory = stack_directory(stack, output)
    with stack_lock(directory):
        _synthesize(stack, directory)
        subprocess.run([engine, "init", "-input=false"], cwd=directory, check=True)
        if action == "init":
            return
        flags = ["-input=false"] if action in ("diff", "deploy", "destroy") else []
        if action in ("deploy", "destroy"):
            flags.append("-auto-approve")
        subprocess.run([engine, ACTIONS[action], *flags], cwd=directory, check=True)
