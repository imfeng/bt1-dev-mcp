"""Expose the local development tools via MCP stdio."""
import os
from pathlib import Path

from mcp.server.fastmcp import FastMCP
from mcp.types import ToolAnnotations

from .catalog import lookup_migration_rule, lookup_v11_api
from .localnet import Localnet
from .scanner import scan_legacy_bt as scan
from .scaffold import generate_v11_scaffold as generate

mcp = FastMCP("bt11-dev-mcp", log_level="WARNING")
READ_ONLY = ToolAnnotations(readOnlyHint=True, openWorldHint=False)
LOCAL_WRITE = ToolAnnotations(readOnlyHint=False, destructiveHint=False, openWorldHint=False)

mcp.tool(annotations=READ_ONLY)(lookup_migration_rule)
mcp.tool(annotations=READ_ONLY)(lookup_v11_api)


def _workspace() -> Path:
    configured = os.environ.get("BT11_WORKSPACE")
    if not configured:
        raise ValueError("Set BT11_WORKSPACE to the local workspace for writes and Docker tools.")
    root = Path(configured).expanduser().resolve(strict=True)
    if not root.is_dir():
        raise ValueError("BT11_WORKSPACE must be a directory.")
    return root


def _within_workspace(path: str | Path) -> Path:
    root = _workspace()
    target = (root / path).resolve()
    if not target.is_relative_to(root) or target == root:
        raise ValueError("Use a path under BT11_WORKSPACE.")
    return target


@mcp.tool(annotations=READ_ONLY)
def scan_legacy_bt(path: str, max_files: int = 5000, max_findings: int = 2000) -> dict:
    """Scan source, dependency files, Dockerfiles and READMEs for legacy Bittensor usage."""
    target = Path(path).expanduser()
    if not target.is_absolute() and os.environ.get("BT11_WORKSPACE"):
        target = _workspace() / target
    return scan(str(target), max_files=max_files, max_findings=max_findings)


@mcp.tool(annotations=LOCAL_WRITE)
def generate_v11_scaffold(directory: str) -> dict:
    """Create a sample miner, validator, weights preview and tests under BT11_WORKSPACE."""
    return generate(str(_within_workspace(directory)))


def _localnet(mutate=False):
    if mutate and os.environ.get("BT11_MCP_LOCALNET_WRITE") != "1":
        raise ValueError("Set BT11_MCP_LOCALNET_WRITE=1 to enable managed Docker mutations.")
    return Localnet(_within_workspace(".runtime"), int(os.environ.get("BT11_PORT", "19944")))


@mcp.tool(annotations=LOCAL_WRITE)
async def localnet_up(real_blocks: bool = False) -> dict:
    """Start the workspace's disposable subtensor container and wait for RPC."""
    return await _localnet(mutate=True).up(real_blocks)


@mcp.tool(annotations=LOCAL_WRITE)
async def localnet_seed_subnet(confirm: bool = False, timeout: int | None = None) -> dict:
    """Fund and register local roles and stake the disposable validator after explicit confirmation."""
    if confirm is not True:
        raise ValueError("Confirm seeding the disposable local chain.")
    return await _localnet(mutate=True).seed(timeout)


@mcp.tool(annotations=READ_ONLY)
async def localnet_inspect_metagraph(netuid: int) -> dict:
    """Inspect registered neurons on the managed localnet."""
    return await _localnet().metagraph(netuid)


@mcp.tool(annotations=ToolAnnotations(readOnlyHint=False, destructiveHint=True, openWorldHint=False))
def localnet_reset(confirm: bool = False) -> dict:
    """Discard this workspace's Docker chain only after explicit confirmation."""
    return _localnet(mutate=True).reset(confirm)


def main():
    mcp.run(transport="stdio")


if __name__ == "__main__":
    main()
