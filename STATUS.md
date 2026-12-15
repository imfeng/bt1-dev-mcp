# bt11-dev-mcp status

**Local verification on 2026-12-16** · [Run record](evidence/phase-a-verification.json) ·
[Reproduction](docs/development.md). The results below apply to the recorded
local revisions. Public availability, hosted checks and checkpoint receipts
require separate verification.

| Area | Observed result | Evidence |
| --- | --- | --- |
| Real-project scanner | Across five pinned projects, direct legacy method recall increased from 23/79 to 79/79. Both runs had zero false positives in that category. 12 hits use name inference. Logging reports dropped from 1,118 to 74. | [Per-project counts](README.md#public-project-regression-results) · [Misses and raw totals](evidence/phase-a-corpus.json) |
| Dependencies and documentation | Requirements, pyproject and Docker install checks caught old SDK pins and separate CLI and wallet packages. Tests cover README and Docker commands, continuations and aliases. | [Fixtures](tests/test_manifests.py) · [Suite](evidence/phase-a-verification.json) |
| CLI and MCP | Fresh local clone reproduced 5 → 0 findings. Grouped summaries, full JSON, SARIF, help, MCP discovery and workspace checks passed. | [Run](evidence/phase-a-verification.json) · [Snapshots](tests/test_summary.py) · [stdio](tests/test_product.py) |
| Local runtime | The validator had positive stake and a permit. With commit-reveal enabled, UID 1 submitted weight 1.0 to UID 2. Read-back matched at finalized block 158. The integrated test also verifies receipt reuse. | [Walkthrough stdout and receipts](evidence/phase-a-verification.json) · [Integration test](tests/test_product.py) |
| Consumer CI | Local execution of the example's scan line verified exits 0, 1 and 2 and SARIF output. Hosted upload remains untested. | [Workflow](examples/bt11-scan.yml) · [Test](tests/test_workflow.py) · [Run](evidence/phase-a-verification.json) |
| Full test run | **88 passed** with public corpus, Docker and simnet enabled. The clean install run without those extras passed 80, skipped 6 and deselected 2. | [Commands, counts and environment](evidence/phase-a-verification.json) |

## Owner checklist

Checkpoint #2 closes **2026-12-22 23:59**. The final submission window runs
from **2027-01-12 00:00** through **2027-01-19 23:59**. All times are Taipei
(UTC+8). [Official schedule](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon) ·
[Schedule record as of 2026-12-16](evidence/phase-a-verification.json)

- Review and publish the local commits, preserving the workflow pin
  `654ad9e`. Check the [public checkout](https://github.com/imfeng/bt1-dev-mcp),
  confirm the quickstart works from it and review the hosted unit-test jobs.
- Check the prior checkpoint receipt and the registered project's current
  requirements. Submit the prototype and walkthrough links through the
  organizer's checkpoint form before the checkpoint closes. Save the receipt.
- Use the [short pitch](SUBMISSION.md) and label the [video](demo/bt1-demo.mp4)
  as the original SDK 11.3.7 preview. Link the [current proof](evidence/phase-a-verification.json)
  separately for finalized weights. No new recording or public submission
  is included in this work.
