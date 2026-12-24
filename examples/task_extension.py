"""Example project tasks with no dependencies on Arranger internals."""

from pathlib import Path
import subprocess

from invoke.exceptions import Exit

from arranger_tasks import TaskCollection, main

tools = TaskCollection("tools")


@tools.task(tool="git", action="version", read_only=True)
def version(_ctx):
    """Report the installed Git version."""
    subprocess.run(["git", "--version"], check=True)


@tools.task(tool="jq", action="verify", read_only=True, target="service", positional=[])
def check_inventory(_ctx, environment, service, inventory, config=None):
    """Check that an exported inventory contains this service in the selected environment."""
    with Path(inventory).open("rb") as source:
        result = subprocess.run(
            [
                "jq",
                "-e",
                "--arg",
                "env",
                environment,
                "--arg",
                "svc",
                service,
                "any(.services[]; .environment == $env and .name == $svc)",
            ],
            stdin=source,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    if result.returncode:
        raise Exit("Inventory check failed.", code=result.returncode)
    print("Inventory check passed.")


if __name__ == "__main__":
    main(tools)
