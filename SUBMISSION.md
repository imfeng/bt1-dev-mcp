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

## Draft recording outline

The linked video is the SDK 11.3.7 recording. Recheck this draft against the
approved revision after the improvement round. The
[recording pipeline](demo/README.md) describes the capture, narration, and
review commands.

| Target cue | Live capture | Narration beat |
| --- | --- | --- |
| 0:00–0:22 | Run the one-command Git install with `uvx` and scan the example checkout. | Install and run the scanner in one command. |
| 0:22–0:49 | Open a supported editor's MCP configuration, start BT-1, and show the tools it discovers. | The editor agent gets the same scanner and pinned SDK lookup through MCP. |
| 0:49–1:25 | Scan the v10 fixture, look up its replacement, then show the migrated source and its rescan. Display the pinned SDK version here. | The finding identifies the old call by line. The lookup points to the typed replacement, and the rescan verifies the change. |
| 1:25–2:05 | Run the current workflow against the official Docker localnet. Show the metagraph and, if retained in the approved workflow, the scoring result and unsigned weights preview. | The disposable node provides a real runtime check for the migrated code. |
| 2:05–2:48 | Render the paired benchmark from the saved run artifact. | Explain what the task-only and MCP-assisted arms received and report the three measured comparisons. |

The current reference run measured **1/28 vs 27/28** API contracts,
**0/9 vs 9/9** localnet-backed contracts, and **23/28 vs 28/28** compiling
answers. Confirm that the run still applies after the improvement round.
[Reference benchmark](evidence/omlx-2026-12-16-sdk-11.3.12.json)
