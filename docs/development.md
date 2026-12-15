# Development and verification

## Choose a chain fixture

| Use | Workflow | Evidence |
| --- | --- | --- |
| Catch legacy API calls before review | Run `bt11 scan . --check`. Add `--format sarif` to produce an editor or CI report. | File locations, rule IDs and replacements tied to the pinned SDK. |
| Test registration-dependent Python code in process | Inject `simnet.Chain()` as the SDK substrate and run the adapter test below. | The generated miner's SDK UID lookup before and after simulator registration. |
| Rehearse a migration against the official runtime | Run `python demo/walkthrough.py verify` with Docker running. | SDK calls against a Docker node, registered roles, a localhost scoring round and a weights preview. |

For the in-process test, install simnet and run the adapter test from the
development environment.

```sh
uv pip install 'bittensor-simnet @ git+https://github.com/sontrh/simnet@9ebb92cb41e8d11b3b69e90a37fa2379ac0b8c82'
python -m pytest -q tests/test_simnet.py
```

The adapter [test](../tests/test_simnet.py) shows the injection and the simulated
registration setup. The pinned simnet commit lacks the SDK 11.3.12 Shield nonce
reservation method used by the paid registration intent and the `SubnetState`
map used by metagraph. Use the official Docker runtime to test those SDK
paths. For a separately managed official node, point your generated miner and
validator at its loopback WebSocket URL with `--endpoint`, and supply a netuid
and hotkey registered on that node.
[simnet](https://github.com/sontrh/simnet) ·
[Official local development](https://www.bittensor.com/docs/guides/local-development)

The [unit-test workflow](../.github/workflows/tests.yml) runs the Python suite
without Docker. To include the localnet integration locally, start Docker and
run `BT11_RUN_LOCALNET=1 python -m pytest -q`.

## Add a migration rule

1. Reproduce the legacy expression in a fixture and verify its replacement in
   the pinned wheel. For a registered operation, start with `bt11 lookup`
   followed by the operation name.
2. Append a `(kind, name, operation, guidance)` tuple to `_RULES` in
   [catalog.py](../src/bt11_dev_mcp/catalog.py). Use an existing kind
   (`symbol`, `constructor`, `read`, `write`, `shield` or `cli`),
   the literal legacy spelling and the name accepted by `bt11 lookup`.
   Use `None` if the replacement lives outside the SDK. Each pair
   `(kind, name)` is unique. The scanner, MCP lookup and SARIF exporter use
   the same rule ID.
3. Add an example to [test_scanner.py](../tests/test_scanner.py) and run
   `python -m pytest -q tests/test_scanner.py tests/test_sarif.py`. Include a
   nearby valid call when the rule depends on SDK binding or call context.
   A new AST pattern belongs in [scanner.py](../src/bt11_dev_mcp/scanner.py).
