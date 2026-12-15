# bt11-dev-mcp

Find the old `set_weights` call a subnet validator inherited, look up its replacement in the pinned Bittensor SDK, then verify a real weights write on a disposable local chain. **bt11-dev-mcp** is the package and MCP server, **bt11** is its CLI, and [bt1-dev-mcp](https://github.com/imfeng/bt1-dev-mcp) is the GitHub repository. The scanner works offline after installation and never imports the target project.

## Public project regression results

We hand-labelled direct legacy Subtensor read and write calls in Python,
including example and mock clients. The scanner now finds the RaoFoundation
template's inherited `serve_axon` and `set_weights` calls. Counts are
**TP / FP / FN**. Recall includes low-confidence review items.
These five projects were also used to develop the rules, so treat this as a
development-set result, not a blind test; a held-out evaluation on other
subnets is planned.

| Project | Pinned commit | Before | Now | Recall before → now | Precision before → now |
| --- | --- | ---: | ---: | ---: | ---: |
| RaoFoundation/bittensor-subnet-template | `539b77c30d60dea236ab1c48a3bde7f495caf516` | 1 / 0 / 18 | 19 / 0 / 0 | 5.3% → 100% | 100% → 100% |
| macrocosm-os/data-universe | `45adf5a142a19194b30f438f26bb050812911a3e` | 9 / 0 / 14 | 23 / 0 / 0 | 39.1% → 100% | 100% → 100% |
| taoshidev/proprietary-trading-network | `95b0c0f22bf7e8e94d3e02c23e5cb2d577dd4aab` | 5 / 0 / 3 | 8 / 0 / 0 | 62.5% → 100% | 100% → 100% |
| opentensor/subnet-template | `65002ae62164b3577ff81da4c23dede3358d5965` | 3 / 0 / 3 | 6 / 0 / 0 | 50.0% → 100% | 100% → 100% |
| omegalabsinc/omegalabs-bittensor-subnet | `b944654004fecf8a281ffef44027175d29d12847` | 5 / 0 / 18 | 23 / 0 / 0 | 21.7% → 100% | 100% → 100% |
| Total | — | 23 / 0 / 56 | 79 / 0 / 0 | 29.1% → 100% | 100% → 100% |

[Run and missed sites](evidence/phase-a-corpus.json) · [Labels](tests/corpus.json) ·
[Reproduction](tests/test_corpus.py). Both `d30b274` and `654ad9e` used the same labels.
Of 79 matches, 12 depend on name inference. High confidence alone
covers 67/79. Treat these as regression results on a development set.
Some projects share template code. Generalization remains unmeasured.
The score excludes non-method rules, substrate calls and wrapper APIs.
The corpus stores locations only.

## Quickstart

Use Git and [uv](https://docs.astral.sh/uv/getting-started/installation/) on macOS or Linux.
The scan requires neither Docker nor a wallet.

**1. Open the checkout.** Skip this step if you are already at its root.

```sh
git clone https://github.com/imfeng/bt1-dev-mcp.git
cd bt1-dev-mcp
```

**2. Install the scanner and test tools.**

```sh
uv venv --python 3.12
source .venv/bin/activate
uv pip install -e '.[test]'
```

**3. Compare the same validator before and after migration.**

```sh
bt11 scan examples/legacy_subnet.py
bt11 rule write:set_weights
bt11 scan examples/migrated_subnet.py --check
```

The [verified local checkout](evidence/phase-a-verification.json) reports **5 → 0**
findings with SDK **11.3.12**. The first result is `legacy_subnet.py:13`.
Open the [old code](examples/legacy_subnet.py) beside the
[migrated version](examples/migrated_subnet.py) to see how the client and intent changed.
For your own project, point `bt11 scan` at its root so the scanner can see base classes.

## Read the report

- **Must fix** highlights likely breaking changes, with writes shown first.
  **Review** includes name-based guesses, logging, wallet aliases, CLI flags and dependencies.
  Only one `bt.logging` site appears per file. `bt11 rule RULE_ID` explains a finding.
- `bt11 scan . --format json` returns all findings with file, line, UTF-8 byte
  column and guidance. A low `confidence` indicates an inferred receiver.
  `bt11 lookup SetWeights` reads the installed SDK catalog.
- `bt11 scan . --check` returns **1** for any finding, including review,
  **2** for errors or truncation, and **0** otherwise. Check the file count
  before interpreting a clean run. [Output tests](tests/test_summary.py) ·
  [Local command results](evidence/phase-a-verification.json)

The scanner follows imports, typed parameters, assignments and common parent
classes under the scanned root. It also checks requirements files, pyproject
dependencies, literal Docker install commands, and old btcli flags in READMEs,
Dockerfiles, shell and Python subprocess calls. Dynamic imports, runtime
overrides, generated commands and dependency resolution still need human review.
A clean scan cannot establish runtime compatibility.

## Prove the write on a disposable chain

With a local Docker daemon running, use the installed checkout.

```sh
python demo/walkthrough.py verify
```

This starts a labelled [official localnet](https://www.bittensor.com/docs/guides/local-development),
registers disposable roles, stakes the validator and waits for its permit.
The generated miner answers a localhost HTTP challenge. The validator scores
the response and the example previews an unsigned intent. A **separate**
fixture step signs a fixed single-miner `SetWeights` call and compares the
submitted row with a finalized chain read. The walkthrough resets its own node.

[Observed run](evidence/phase-a-verification.json) · Commit-reveal enabled,
validator UID **1**, miner UID **2**, sent **1.0**, read back **1.0**
at finalized block **158**. IDs and block heights vary. This verifies the
local write path only. Production networking and emissions remain untested.

[Manual fixture steps and safety](docs/development.md#disposable-node) ·
[Original SDK 11.3.7 video](demo/bt1-demo.mp4) (ends at preview) ·
[Current walkthrough source](demo/walkthrough.py)

## Use it in an editor or CI

[Connect an editor](docs/editors.md) over MCP stdio. Ask the agent to run
`scan_legacy_bt`, look up `write:set_weights` and inspect `SetWeights`.
The CLI and MCP use the same scanner and pinned catalog.

For a subnet repository, copy [the GitHub Actions example](examples/bt11-scan.yml)
to `.github/workflows/bt11-scan.yml` once its pinned commit is public.
It uploads SARIF even on findings. [Local verification and prerequisites](docs/development.md#ci-adoption)
cover the scan step and permissions. Hosted upload is unverified.

```sh
bt11 scan . --format sarif --check > bt11.sarif
```

[Reproduce the corpus and tests](docs/development.md) ·
[Track 2 pitch](SUBMISSION.md) · [Verification status](STATUS.md) ·
[Migration guide](https://www.bittensor.com/docs/migration) ·
[MIT License](LICENSE)
