# Development and verification

Use the [quickstart environment](../README.md#quickstart). Run
`python -m pytest -q` for local unit and subprocess checks. The
[repository workflow](../.github/workflows/tests.yml) runs without Docker.
See the [verification record](../evidence/phase-a-verification.json) for
the installed versions, revision and optional checks actually exercised.

## Reproduce the public corpus

```sh
BT11_RUN_CORPUS=1 python -m pytest -qs tests/test_corpus.py
```

This opt-in test uses Git and network access. It fetches Python sources by
[commit SHA](../tests/corpus.json) into temporary directories, checks the
blob IDs and never installs or imports the projects. For offline reuse,
set `BT11_CORPUS_DIR` to the parent of clean checkouts named by repository
basename. Each must contain the pinned Git objects and the exact Python file set.

The hand labels cover direct legacy Subtensor reads and writes in application,
test and tutorial code. Match on relative path, method line and method name.
A match counts as TP, an extra method site as FP, and a missing label as FN.
Recall is TP / (TP + FN). Precision is TP / (TP + FP). Pool sites across
projects for the total. A low-confidence match still counts. The
[before/after record](../evidence/phase-a-corpus.json) includes missed sites
and inferred counts. The `findings` field also includes other rules and
depends on which non-Python files are present. Only method sites enter the
score. The comparison ran the same `score` function from
[test_corpus.py](../tests/test_corpus.py) with each revision's
`scan_legacy_bt` as its third argument. Additional
[negative controls](../tests/test_receivers.py) cover unrelated receivers,
shadowing, reassignment and migrated code.

## Disposable node

Use a local Docker daemon with a Unix socket. The [walkthrough](../demo/walkthrough.py)
manages its own temporary workspace and cleans up on exit. To inspect the
state between steps instead, run the following from the same checkout.
Replace NETUID with `netuid` from the seed output.

```sh
bt11 localnet up
bt11 localnet seed
bt11 localnet inspect NETUID
bt11 localnet weights --yes
bt11 localnet reset --yes
```

- The managed node uses `ghcr.io/raofoundation/subtensor-localnet:devnet`
  with a workspace label and a separate bridge. The tag is mutable. Compare
  the image ID with the [run record](../evidence/phase-a-verification.json).
  Put `--port` immediately after `localnet` for a different loopback port
  and use that port consistently. Start a new fixture with `up --real-blocks`
  to change the block interval.
- Dev Alice funds disposable wallets. With zero collateral lock share the
  fixture signs a capped `register_limit` locally. Other policies use the SDK
  `BurnedRegister` intent and its Shield routing. The validator stake uses
  direct local inclusion, with the SDK's slippage check. Seed waits for
  positive observed stake and a permit. These settings are local to this
  fixture. Never supply a personal wallet.
- The generated `intent.py` calls `plan` only. The separate `weights --yes`
  command signs with the seeded validator. It checks an initially empty
  row, submits once, waits for a finalized row and requires exact equality.
  The [integration test](../tests/test_product.py) also checks receipt reuse.
  It does not evaluate emission economics.
- Inspect `steps.jsonl` inside the container-specific state directory under
  `.runtime` if an operation stops. Completed steps return saved receipts.
  An uncertain submission blocks replay. Reset discards the managed chain
  and bridge while keeping local state, including disposable wallets.
  Keep this directory private. The automated walkthrough removes its
  temporary workspace.

## CI adoption

Copy [the consumer workflow](../examples/bt11-scan.yml) into the subnet's
`.github/workflows/` directory. Confirm the pinned scanner commit is public
and code scanning is enabled for that repository. The upload step needs
`security-events: write` and follows the scan even when the scan returns
a finding. [GitHub SARIF upload guide](https://docs.github.com/en/code-security/how-tos/find-and-fix-code-vulnerabilities/integrate-with-existing-tools/upload-sarif-file)

```sh
python -m pytest -q tests/test_workflow.py
```

The [test](../tests/test_workflow.py) executes the workflow's actual shell
command against temporary clean, legacy and invalid projects. It verifies
the exit status, SARIF locations and upload condition locally. It never
contacts GitHub Actions. Verify hosted alerts separately after publication.

## Optional simnet and full suite

```sh
uv pip install 'bittensor-simnet @ git+https://github.com/sontrh/simnet@9ebb92cb41e8d11b3b69e90a37fa2379ac0b8c82'
BT11_RUN_CORPUS=1 BT11_RUN_LOCALNET=1 python -m pytest -q
```

The [adapter](../tests/test_simnet.py) checks registration-dependent UID
lookup in process. Docker covers the actual runtime, including weights and
normal block startup. The [existing paired benchmark](../evidence/omlx-2026-12-16-sdk-11.3.12.json)
is a separate historical experiment. The harness supplies predetermined
MCP lookups and grades expressions against vetted AST forms. It makes no
claim about autonomous agent choice or project-level migration accuracy.
Use `bt11 benchmark --help` for model-endpoint options.

## Add a migration rule

1. Reproduce the legacy expression in a fixture and verify its replacement in
   the pinned wheel. For a registered operation, start with `bt11 lookup`
   followed by the operation name.
2. Append a `(kind, name, operation, guidance)` tuple to `_RULES` in
   [catalog.py](../src/bt11_dev_mcp/catalog.py). Use an existing kind
   (`symbol`, `constructor`, `read`, `write`, `graph`, `shield`, `dependency` or `cli`),
   the literal legacy spelling and the name accepted by `bt11 lookup`.
   Use `None` if the replacement lives outside the SDK. Each pair
   `(kind, name)` is unique. The scanner, MCP lookup and SARIF exporter use
   the same rule ID.
3. Add an example to [test_scanner.py](../tests/test_scanner.py) and run
   `python -m pytest -q tests/test_scanner.py tests/test_sarif.py`. Include a
   nearby valid call when the rule depends on SDK binding or call context.
   A new AST pattern belongs in [scanner.py](../src/bt11_dev_mcp/scanner.py).
