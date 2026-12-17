"""Synthesize a stack and operate on it in its own Terraform working directory."""

from contextlib import contextmanager
import fcntl
from pathlib import Path
import shutil
import subprocess
from tempfile import TemporaryDirectory

from cdktn import App, TerraformStack

from arranger_core.context import Stack
from arranger_core.files import replace_file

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


def _synthesize(stack: Stack, directory: Path) -> Path:
    with TemporaryDirectory(prefix="arranger-tf-") as stage:
        app = App(outdir=stage)
        construct = stack.construct(app, stack)
        if not isinstance(construct, TerraformStack):
            raise ValueError(
                f"{stack.construct.__name__} must create a TerraformStack."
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
