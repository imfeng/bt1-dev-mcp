# bt11-dev-mcp

Built for **Bittensor Global Hackathon, Track 2**.

A local migration and testing toolkit for Bittensor subnet developers moving
from SDK v9/v10 to **11.3.12**. Find legacy calls, look up pinned replacements
inside an editor, and validate a working subnet fixture against an official
Docker node. The scanner and catalog work offline after installation.

```mermaid
flowchart LR
    Agent["IDE agent via MCP stdio"] --> Tools["Shared Python tools"]
    CLI["bt11 CLI"] --> Tools
    Tools --> Wheel["Pinned Bittensor SDK and migration rules"]
    Tools --> Docker["Official subtensor-localnet"]
    Tools --> Scaffold["Miner, validator, intent and tests"]
    Bench["Paired benchmark"] --> AgentTools["MCP lookup results"]
    AgentTools --> Model["OpenAI-compatible backend"]
```

## Public project regression results

We hand-labelled direct legacy Subtensor read and write calls in Python,
including example and mock clients. The scanner now finds the archived
template's inherited `serve_axon` and `set_weights` calls. Counts are
**TP / FP / FN**. Recall includes low-confidence review items.

| Project | Pinned commit | Before | Now | Recall before → now | Precision before → now |
| --- | --- | ---: | ---: | ---: | ---: |
| RaoFoundation/bittensor-subnet-template | `539b77c30d60dea236ab1c48a3bde7f495caf516` | 1 / 0 / 18 | 19 / 0 / 0 | 5.3% → 100% | 100% → 100% |
| macrocosm-os/data-universe | `45adf5a142a19194b30f438f26bb050812911a3e` | 9 / 0 / 14 | 23 / 0 / 0 | 39.1% → 100% | 100% → 100% |
| taoshidev/proprietary-trading-network | `95b0c0f22bf7e8e94d3e02c23e5cb2d577dd4aab` | 5 / 0 / 3 | 8 / 0 / 0 | 62.5% → 100% | 100% → 100% |
| opentensor/subnet-template | `65002ae62164b3577ff81da4c23dede3358d5965` | 3 / 0 / 3 | 6 / 0 / 0 | 50.0% → 100% | 100% → 100% |
| omegalabsinc/omegalabs-bittensor-subnet | `b944654004fecf8a281ffef44027175d29d12847` | 5 / 0 / 18 | 23 / 0 / 0 | 21.7% → 100% | 100% → 100% |
| Total | — | 23 / 0 / 56 | 79 / 0 / 0 | 29.1% → 100% | 100% → 100% |

[Run and missed sites](evidence/phase-a-corpus.json) · [Labels](tests/corpus.json) ·
[Reproduction](tests/test_corpus.py). The same labels were used for both
revisions. Of 79 matches, 12 depend on name inference. High confidence alone
covers 67/79. This is a development regression set with shared template code,
not an independent estimate of accuracy. It excludes non-method rules,
substrate calls and wrapper APIs. No third-party code is bundled.

## Quickstart

With [uv](https://docs.astral.sh/uv/getting-started/installation/) and Git available,
run this in any checkout to install and run the scanner in one command.
Docker and credentials are optional for the quickstart.

```sh
uvx --python 3.12 --from git+https://github.com/imfeng/bt1-dev-mcp.git bt11 scan .
```

To try a known migration, clone the example and compare the two files.

```sh
git clone https://github.com/imfeng/bt1-dev-mcp.git
cd bt1-dev-mcp
uvx --python 3.12 --from git+https://github.com/imfeng/bt1-dev-mcp.git bt11 scan examples/legacy_subnet.py
uvx --python 3.12 --from git+https://github.com/imfeng/bt1-dev-mcp.git bt11 scan examples/migrated_subnet.py
uvx --python 3.12 --from git+https://github.com/imfeng/bt1-dev-mcp.git bt11 rule write:set_weights
```

The legacy example should report a `write:set_weights` finding, the migrated
one should report zero findings, and the rule should show the pinned replacement.
The run took 20.53 seconds on macOS with uv and Python already available, an
empty uv cache, and the local Git revision used before publication.
[Quickstart evidence](evidence/verification-2026-12-16.json)

For development or the Docker walkthrough, install into a virtual environment
from the project root. The commands below use Python 3.12.
[macOS and Linux verification](evidence/verification-2026-12-16.json)

```sh
uv venv --python 3.12
source .venv/bin/activate
uv pip install -e '.[test]'
python -m pytest -q
```

With standard Python tooling, use `python3 -m venv .venv`, activate it,
then run `python -m pip install -e '.[test]'`.

`bt11 scan PATH --check` exits 1 for migration findings and 2 for incomplete
scans. The report includes file, line, UTF-8 byte column, rule, and replacement.
The rules cover aliased imports, known SDK instances and common `self` fields,
legacy constructor and Shield keywords, and literal CLI flags in simple shell
and Python subprocess calls. Dynamic imports, cross-file dataflow, complex
shell expressions and runtime behavior require review. The scanner never
imports the target project. Its catalog loads operation schemas and intent
signatures from the installed wheel. For example, the pinned Python executor
uses `shielded=`, and `SetWeights` accepts parallel UID and weight lists or a
UID-to-weight mapping.

For code scanning, run from the repository root:

```sh
bt11 scan . --format sarif > bt11.sarif
```

SARIF includes repository-relative paths, line locations and migration guidance.
Add `--check` when findings or incomplete coverage should fail the check.
[GitHub SARIF reference](https://docs.github.com/en/code-security/reference/code-scanning/sarif-files/sarif-support) ·
[Exit-code tests](tests/test_sarif.py)

## Connect an editor

Open the repository you want to scan. If the editor cannot find `uvx`,
replace the command with the absolute path printed by `command -v uvx`.

### Claude Code

Run from the workspace root. Confirm the connection with `claude mcp get bt11`.
[Claude Code MCP guide](https://code.claude.com/docs/en/mcp)

```sh
claude mcp add --scope local --transport stdio bt11 --env "BT11_WORKSPACE=$PWD" -- \
  uvx --python 3.12 --from git+https://github.com/imfeng/bt1-dev-mcp.git bt11-dev-mcp
```

### Cursor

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

### VS Code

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

### Codex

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

## Demo on a disposable localnet

Watch the [original demo](https://github.com/imfeng/bt1-dev-mcp/releases/download/v0.1.0/bt1-demo.mp4) ([repository copy](demo/bt1-demo.mp4)), or reproduce the migration fixture,
worker scoring and transaction preview in one run after installation.

```sh
python demo/walkthrough.py verify
```

The walkthrough creates and cleans up its own disposable chain. It scans
the paired [v10 example](examples/legacy_subnet.py) and
[v11 example](examples/migrated_subnet.py), then calls the migrated
validator against the localnet. These commands show the individual steps.

```sh
bt11 localnet up
bt11 localnet seed
bt11 scaffold .runtime/demo
```

The seed output supplies **NETUID**, **MINER_HOTKEY**, **MINER_UID**, and
**WALLET_PATH**. Substitute these values in the rest of the demo. Leave the
miner running in one terminal and run the other commands in a second terminal.

```sh
bt11 localnet inspect NETUID
cd .runtime/demo
python -m pytest -q
python miner.py --netuid NETUID --hotkey MINER_HOTKEY
```

```sh
cd .runtime/demo
python validator.py --netuid NETUID --miner-hotkey MINER_HOTKEY
python intent.py --netuid NETUID --uid MINER_UID --wallet-path WALLET_PATH
```

The validator locates the miner in the metagraph and scores its localhost HTTP
answer. The weights example previews a typed intent without signing. This is a
fixture for exercising chain integration and app scoring. It uses localhost HTTP transport. Validator permits, emissions and production
networking are separate runtime concerns.

The node is the official `ghcr.io/raofoundation/subtensor-localnet:devnet` image.
Each workspace uses a separate Docker bridge to isolate peer discovery. For a
custom loopback port, pass `--port` immediately after `localnet` and use the
reported endpoint in the scaffold. Use `bt11 localnet reset --yes` to discard
the managed chain, then `bt11 localnet up --real-blocks` to start one with the
official block interval. Pass `--timeout` to override the seed timeout.
On a fresh setup, `bt11 localnet up` pulls the image if it is missing.
With an older cached image, run
`docker pull ghcr.io/raofoundation/subtensor-localnet:devnet` to refresh the tag.
The [verification artifact](evidence/verification-2026-12-16.json) records
the digest used for this prototype.
[Official localnet guide](https://www.bittensor.com/docs/guides/local-development)

Seeding uses dev Alice to fund disposable owner, validator and miner wallets.
It activates the subnet after the runtime's delay and verifies each UID in the
metagraph. On the managed fixture with a zero collateral lock share, it signs
the capped `register_limit` call for the disposable wallet. This lets the
fixture seed when its Shield carrier fails to deliver the inner call in time.
With a nonzero lock share the tool uses the SDK `BurnedRegister` intent and
its required Shield routing. The seed tool targets
only the workspace-owned Docker node. If seeding stops, inspect `steps.jsonl`
under the local state directory. A completed seed returns the existing receipt.
An incomplete seed is fenced from replay until the fixture is reset. Wallets
remain in the ignored local state directory after reset, for inspection.
[BurnedRegister](https://www.bittensor.com/docs/tx/burned-register) · [Collateral policy](https://www.bittensor.com/docs/query/collateral-policy)

### Develop against Docker or simnet

Run the full local suite with Docker and the optional simnet dependency installed.

```sh
BT11_RUN_LOCALNET=1 python -m pytest -q
```

The in-process simnet test covers the generated miner's SDK registration lookup.
The Docker integration covers a real node, seeding, metagraph, generated miner
and validator, weights preview, and real-block startup. The
[development guide](docs/development.md) shows when to use each backend and how
to add a scanner rule.

## Benchmark

With the disposable fixture already seeded, set `OPENAI_BASE_URL` to an
OpenAI-compatible API base ending in `/v1`. Supply a key through
`BT11_API_KEY` or `OPENAI_API_KEY` if the backend requires one.

```sh
bt11 benchmark --model MODEL_ID --localnet --concurrency 2 --max-tokens 512 \
  --output .runtime/benchmark.json
```

The same 28 prompts run at temperature 0 on a single backend in paired,
alternating order. One arm receives the task alone and the other receives
migration and catalog responses fetched from the actual MCP server over stdio.
The harness selects the tool queries in advance. It scores expression syntax
and compares parsed ASTs to a fixed set of accepted forms. For nine read
cases, it also verifies the matching reference operation against the Docker
fixture. The harness uses parsed syntax and trusted read operations only.
This measures catalog grounding on this corpus and model.

| 2026-12-16 Mac Studio oMLX, `deepseek-v41-abliterated` | Task only | With MCP lookups |
| --- | ---: | ---: |
| Compiles as a Python expression | 23/28 | 28/28 |
| Meets the pinned API contract | 1/28 | 27/28 |
| Meets a contract backed by a live localnet read | 0/9 | 9/9 |
| Request errors | 0 | 0 |

The transcript carries the corpus hash, rubric version, parameters, answers
and scores. Rubric v2 accepts both implicit and explicit references to the
wallet’s default root-registration hotkey. AST equivalence remains limited
to vetted forms. [SDK 11.3.12 run](evidence/omlx-2026-12-16-sdk-11.3.12.json) ·
[Prior SDK 11.3.7 run](evidence/omlx-rubric-v2.json)

## Sources and disclosure

The legacy test snippets were authored for this entry using the SDK 10.3.1
wheel's `bittensor/core/subtensor.py` signatures. The v11 wheel's runtime catalog, namespace stubs and executor were
checked against the official migration docs. SDK 11.3.12 updates the pinned
executor signature and requires capped, Shield-routed paid registration via
the intent. The scanner now describes both `SetWeights` argument shapes and
flags legacy subnet identity calls. The wheel is authoritative when its
callable surface differs from the live docs.
[Verification](evidence/verification-2026-12-16.json) · [SDK 10.3.1](https://pypi.org/project/bittensor/10.3.1/) ·
[SDK 11.3.12](https://pypi.org/project/bittensor/11.3.12/) ·
[Migration guide](https://www.bittensor.com/docs/migration) ·
[SDK guide](https://www.bittensor.com/docs/sdk) ·
[Claude Code MCP guide](https://code.claude.com/docs/en/mcp)

This entry started as a new repository on 2026-12-01 during the event.
It builds on Bittensor SDK, the official localnet image and the Python MCP SDK.
The benchmark uses an existing local inference service. Optional simnet
compatibility is tested against third-party code. The work described above uses those existing dependencies. [HackQuest event](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon)

## License

[MIT License](LICENSE) © 2026 Abner Huang.
