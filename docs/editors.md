# Connect an editor

For the local checkout, use the absolute path from `command -v bt11-dev-mcp`
as the server executable after the [quickstart](../README.md#quickstart).
Remove the uvx arguments in this mode. The Git-based examples below run the
published branch, which can differ from local commits. The current
[stdio test](../tests/test_product.py) exercises discovery, lookup, scanning
and the workspace write boundary. [Earlier editor checks](../evidence/verification-2026-12-16.json)
apply to the revisions named in that file.

Open the repository you want to scan. If the editor cannot find `uvx`,
replace the command with the absolute path printed by `command -v uvx`.

## Claude Code

Run from the workspace root. Confirm the connection with `claude mcp get bt11`.
[Claude Code MCP guide](https://code.claude.com/docs/en/mcp)

```sh
claude mcp add --scope local --transport stdio bt11 --env "BT11_WORKSPACE=$PWD" -- \
  uvx --python 3.12 --from git+https://github.com/imfeng/bt1-dev-mcp.git bt11-dev-mcp
```

## Cursor

Save this in `.cursor/mcp.json` at the workspace root, then enable **bt11** under
**Tools & MCP** in settings. [Cursor MCP configuration](https://cursor.com/docs/mcp)

```json
{
  "mcpServers": {
    "bt11": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--python", "3.12", "--from", "git+https://github.com/imfeng/bt1-dev-mcp.git", "bt11-dev-mcp"],
      "env": {"BT11_WORKSPACE": "${workspaceFolder}"}
    }
  }
}
```

## VS Code

For the editor-managed MCP connection, save this in `.vscode/mcp.json` at the
workspace root. Select the **Local** harness in Chat, then choose **Start**
above the server entry. VS Code may prompt you to trust the workspace. For
the native Copilot harness, use its portable `.mcp.json` format.
[VS Code MCP configuration](https://code.visualstudio.com/docs/agents/reference/mcp-configuration)

```json
{
  "servers": {
    "bt11": {
      "type": "stdio",
      "command": "uvx",
      "args": ["--python", "3.12", "--from", "git+https://github.com/imfeng/bt1-dev-mcp.git", "bt11-dev-mcp"],
      "env": {"BT11_WORKSPACE": "${workspaceFolder}"}
    }
  }
}
```

## Codex

```sh
codex mcp add bt11 --env "BT11_WORKSPACE=$PWD" -- \
  uvx --python 3.12 --from git+https://github.com/imfeng/bt1-dev-mcp.git bt11-dev-mcp
```

Try this prompt with an agent in the checkout.

> Use scan_legacy_bt on examples/legacy_subnet.py. Look up write:set_weights and
> the SetWeights API. Show the repaired chain calls and explain the metagraph
> result shape using the pinned SDK. Leave the legacy fixture available for comparison.

The server exposes `scan_legacy_bt`, `lookup_migration_rule`, `lookup_v11_api`,
`generate_v11_scaffold`, `localnet_up`, `localnet_seed_subnet`,
`localnet_inspect_metagraph`, and `localnet_reset`. Relative scan paths use `BT11_WORKSPACE` when configured. Workspace writes
require that variable. Docker mutations over MCP additionally require
`BT11_MCP_LOCALNET_WRITE=1`. Seed and reset also take `confirm: true`. Use the
CLI for long Docker operations if your MCP client has a shorter timeout.
`bt11 localnet weights --yes` is CLI-only. The MCP seed tool stakes
disposable dev funds and waits for a validator permit.
`BT11_WORKSPACE` scopes generated files and the Docker state directory.
Absolute scan paths are permitted, so only connect trusted local clients.
