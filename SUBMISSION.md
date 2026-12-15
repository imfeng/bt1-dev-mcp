# bt11-dev-mcp

**Bittensor Global Hackathon · Track 2 · Developer Tools & Infrastructure**

[Source](https://github.com/imfeng/bt1-dev-mcp) · [Quickstart](README.md#quickstart) ·
[Original SDK 11.3.7 demo](demo/bt1-demo.mp4) · [Current SDK 11.3.12 run](evidence/phase-a-verification.json)

## Short pitch

A validator can inherit an old SDK client from another file. Grepping its
imports misses the migration that matters. In the RaoFoundation template,
run `bt11 scan .` and the first result points to
`template/base/validator.py:272`. Look up `write:set_weights` over MCP or
the CLI, compare the [migration examples](examples/), then exercise the
replacement on a disposable Docker node.

We hand-labelled direct legacy Subtensor reads and writes in five pinned
public projects. The scanner found **79 of 79** sites, up from **23**.
Twelve detections rely on names and are marked for review. This is a
development corpus with some shared code. The score excludes dependency,
CLI and other non-method rules.
[Results and exact SHAs](README.md#public-project-regression-results) ·
[Evidence](evidence/phase-a-corpus.json)

The original video shows an unsigned preview. Today, `python demo/walkthrough.py verify`
also stakes a local validator, checks its permit and signs a separate
single-miner `SetWeights` call. With commit-reveal active, the finalized
row matched the sent weight. This proves a write on the disposable node.
No mainnet or emission claim is implied.
[Recorded run](evidence/phase-a-verification.json) · [Walkthrough](demo/walkthrough.py)

## Adoption plan

Start with subnet maintainers upgrading existing validators. Offer a
read-only first scan, a [copyable CI workflow](examples/bt11-scan.yml)
and [editor setup](docs/editors.md). Invite maintainers to reproduce a
missed call and contribute a minimal regression case. Measure verified
findings resolved, successful local rehearsals and repeat CI use with
opt-in pilot teams. These are proposed measures. No adoption figures are claimed.

## What we built

The [first commit](evidence/phase-a-verification.json) dates to 2026-12-01.
The scanner, pinned catalog, MCP tools, scaffold, managed fixture and
[paired evaluation harness](src/bt11_dev_mcp/benchmark.py) are project work.
Existing dependencies include the Bittensor SDK, official localnet image,
Python MCP SDK, optional simnet and the inference service used in the
[earlier benchmark](evidence/omlx-2026-12-16-sdk-11.3.12.json).
The public projects are regression inputs. Their source stays outside this repository.

## Submission schedule

Checkpoint #2 closes **2026-12-22 23:59**. The final submission window runs
from **2027-01-12 00:00** through **2027-01-19 23:59**. All times are Taipei
(UTC+8). [Official schedule](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon) ·
[Schedule record as of 2026-12-16](evidence/phase-a-verification.json)
