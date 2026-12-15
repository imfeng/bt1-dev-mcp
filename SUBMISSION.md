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
11.3.12 wheel, and gives the developer a repeatable way to check the result.

Run the scanner in CI or start the MCP server in Claude Code, Cursor, or VS Code.
Each finding points to a source line and the SDK operation that replaces it.
The same toolkit exports SARIF, generates a miner and validator, and rehearses
a migration on the official Docker localnet. The walkthrough runs the generated
scoring loop and previews a typed weights intent without signing it.

In the SDK 11.3.12 rerun on Mac Studio oMLX, the same model passed 1/28
migration expression contracts with the task alone and 27/28 with MCP
lookups. For the cases backed by reference reads on the official Docker
localnet, the counts were 0/9 and 9/9. The benchmark measures the versioned
migration corpus and its accepted expression shapes.
[Paired run artifact](evidence/omlx-2026-12-16-sdk-11.3.12.json)

## Short pitch

Start with subnet maintainers moving v10 repositories to v11 and teams
onboarding developers. Reach them through public migration recipes, a
small CI check and integrations with their existing IDEs. Track successful
fixture runs and migration findings resolved in pilot repositories. Offer
paid migration support or hosted compatibility testing after teams have
validated the open-core workflow.

Teams can use BT-1 before an incentive simulation or a live subnet rollout.
Start with a line-level migration check, use MCP to ground fixes in the pinned
wheel, then rehearse the generated code on the official node. simnet supports
fast in-process chain tests and validates its own model against an official
node. TensorSim and Subnet Red Team Kit stress-test incentive designs. BT-1
focuses on diagnosing SDK migration failures in application code and giving
maintainers a repeatable way to verify the fixes.
[simnet](https://github.com/sontrh/simnet) ·
[HackQuest gallery](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon) ·
[Subnet Red Team Kit](https://www.hackquest.io/projects/Subnet-Red-Team-Kit)

## Pre-existing components

The scanner, MCP interface, lifecycle controller, scaffold and benchmark were
built in this new repository during the event, starting 2026-12-01. They depend
on the existing Bittensor SDK, official node image, Python MCP SDK and local
model serving infrastructure. An optional test uses the separate simnet
project.

## Script for the next recording

The linked walkthrough is the original recording. This script describes the
current prototype. [Benchmark run](evidence/omlx-2026-12-16-sdk-11.3.12.json) ·
[Walkthrough verification](evidence/verification-2026-12-16.json)

| Planned cue | On screen | Narration |
| --- | --- | --- |
| 0:00–0:20 | Open `examples/legacy_subnet.py` and highlight its constructor and weights call. | “This validator was written for Bittensor v10. The old calls are plausible enough that a coding assistant may keep them. We pin the SDK and show what changed on each line.” |
| 0:20–0:55 | In the terminal MCP client, call `scan_legacy_bt`, then `lookup_migration_rule` and `lookup_v11_api` for weights. Show source and signature, then show the generated scaffold in the scoring segment. | “The scan resolves the Bittensor import and follows the client's use inside the class. The MCP result links the finding to the actual intent signature in the installed wheel. The generated example uses separate UID and weight lists.” |
| 0:55–1:40 | Show a clean `bt11 localnet up` and `seed` run with startup time compressed. Show the three UIDs in `inspect`. | “The CLI starts the official node and seeds only this disposable Docker chain. Dev Alice funds the three test wallets. The runtime assigns the subnet ID, and the tool verifies the owner, validator, and miner in the metagraph.” |
| 1:40–2:13 | Show generated miner and validator, score 1.0, then the weights preview and generated test output. | “The miner checks its registration and answers a small HTTP challenge. The validator finds it in the metagraph and scores the response. The weights command previews the intent and stops before signing.” |
| 2:13–2:45 | Show paired benchmark table, then README and one install command. | “In this 28-task run, the same local model went from one passing API contract to 27 with MCP-sourced context. Nine reads were checked against the real Docker fixture. Install from the repository and run the scanner against your own checkout.” |
