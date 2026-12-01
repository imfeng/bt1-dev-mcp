# HackQuest submission draft

- **Project** bt11-dev-mcp
- **Track** Track 2 · Developer Tools & Infrastructure
- **Public repository** [imfeng/bt1-dev-mcp](https://github.com/imfeng/bt1-dev-mcp)
- **Demo video** [Download the walkthrough](https://github.com/imfeng/bt1-dev-mcp/releases/download/v0.1.0/bt1-demo.mp4) · [Repository copy](demo/bt1-demo.mp4)
- **Deadline** 2027-01-12 at 23:59 UTC+8. [Official event](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon)

## Project overview

A Bittensor SDK migration can look complete while an old method name,
parameter, or result shape is still lurking in a miner or validator. That is
especially easy when a coding agent remembers v10 and the project depends on
v11. bt11-dev-mcp shows the offending line, grounds the fix in the pinned
11.3.7 wheel, and gives the developer a repeatable way to check the result.

Run the scanner in CI or call it from an IDE agent over MCP. Look up the exact
API, generate a small miner and validator, and seed a disposable Docker
localnet with three funded, registered development roles. Run the example
scoring loop and review a typed weights intent without signing it.

On one local model and a 28-task expression benchmark, the API contract pass
count rose from 1/28 with the task alone to 27/28 with MCP lookups. Nine cases
also had verified reference reads on the official Docker localnet, and the
MCP-assisted arm matched all nine. This benchmark measures a versioned
migration corpus and its accepted expression shapes.

## Short pitch

Start with subnet maintainers moving v10 repositories to v11 and teams
onboarding developers. Reach them through public migration recipes, a
small CI check and integrations with their existing IDEs. Track successful
fixture runs and migration findings resolved in pilot repositories. Offer
paid migration support or hosted compatibility testing after teams have
validated the open-core workflow.

simnet gives teams fast in-process chain tests. FlameWire exposes hosted
chain reads. bt11-dev-mcp adds repository-level migration findings, pinned
SDK context in the editor and a repeatable official Docker rehearsal. Teams
can start with any one of these tools and combine them as needed.
[simnet](https://github.com/sontrh/simnet) · [FlameWire MCP](https://docs.flamewire.io/docs/users/bittensor-mcp)

## Pre-existing components

The scanner, MCP interface, lifecycle controller, scaffold and benchmark were
built in this new repository during the event, starting 2026-12-01. They depend
on the existing Bittensor SDK, official node image, Python MCP SDK and local
model serving infrastructure. An optional test uses the separate simnet
project.

## Demo video script (2:45)

| Time | On screen | Narration |
| --- | --- | --- |
| 0:00–0:20 | Open `examples/legacy_subnet.py` and highlight its constructor and weights call. | “This validator was written for Bittensor v10. The old calls are plausible enough that a coding assistant may keep them. We pin the SDK at 11.3.7 and show what changed on each line.” |
| 0:20–0:55 | In the terminal MCP client, call `scan_legacy_bt`, then `lookup_migration_rule` and `lookup_v11_api` for weights. Show source and signature, then show the generated scaffold in the scoring segment. | “The scan resolves the Bittensor import and follows the client's use inside the class. The MCP result links the finding to the actual intent signature in the installed wheel. The generated example uses separate UID and weight lists.” |
| 0:55–1:40 | Show a clean `bt11 localnet up` and `seed` run with startup time compressed. Show the three UIDs in `inspect`. | “The CLI starts the official node and seeds only this disposable Docker chain. Dev Alice funds the three test wallets. The runtime assigns the subnet ID, and the tool verifies the owner, validator, and miner in the metagraph.” |
| 1:40–2:13 | Show generated miner and validator, score 1.0, then the weights preview and generated test output. | “The miner checks its registration and answers a small HTTP challenge. The validator finds it in the metagraph and scores the response. The weights command previews the intent and stops before signing.” |
| 2:13–2:45 | Show paired benchmark table, then README and one install command. | “In this 28-task run, the same local model went from one passing API contract to 27 with MCP-sourced context. Nine reads were checked against the real Docker fixture. Install from the repository and run the scanner against your own checkout.” |
