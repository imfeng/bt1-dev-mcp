# BT-1 status

## Done

- SDK 11.3.12 is pinned. The catalog and scanner guidance were checked against
  the wheel and official migration guide. The scanner covers legacy subnet
  identity calls and clarifies weight inputs, capped registration, and CLI
  compatibility aliases. [Verification](evidence/verification-2026-12-16.json)
- The one-command Git install and example quickstart were exercised from a
  cold uv cache in 20.53 seconds using the unpushed Git revision. Claude Code,
  the Cursor agent CLI and VS Code's Local harness connected with the published
  URL. The three configurations also passed SDK lookup and workspace-relative
  scan calls using the unpushed revision. [Quickstart and editor evidence](evidence/verification-2026-12-16.json)
- The full macOS suite passed all 46 tests, including Docker and simnet. Local
  Linux runs of the CI commands passed on Python 3.11 and 3.12. Each reported
  43 passed and skipped the optional simnet adapter. The GitHub workflow is
  local pending owner review and publication. Missing Docker, a stopped daemon,
  and an unavailable image have actionable CLI errors.
  [Verification](evidence/verification-2026-12-16.json)
- The official Docker fixture seeded three roles with the current SDK. The
  walkthrough verified the migrated validator, localhost scoring, and typed
  weights preview. The managed zero-collateral fixture now uses a capped dev
  burn after Shield expiry was observed with ordinary paid registration.
  The [development guide](docs/development.md) covers simnet, official localnet,
  and how to add rules. [Walkthrough evidence](evidence/verification-2026-12-16.json)
- The paired Mac Studio oMLX rerun on SDK 11.3.12 scored **1/28 vs 27/28**
  on the pinned API contract and **0/9 vs 9/9** on contracts backed by live
  localnet reads, with zero request errors.
  [2026-12-16 benchmark transcript](evidence/omlx-2026-12-16-sdk-11.3.12.json)
- The December 16 public recheck found TensorSim in the indexed gallery and
  confirmed Subnet Red Team Kit's incentive simulation and CI gate. simnet's
  public head still matched the pinned integration commit, and its README
  describes differential testing against the official node. The pitch now
  leads with source-level SDK migration, pinned MCP guidance and a Docker
  rehearsal. Coverage is limited to the indexed gallery and public project
  pages checked. [HackQuest gallery](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon) ·
  [Subnet Red Team Kit](https://www.hackquest.io/projects/Subnet-Red-Team-Kit) ·
  [simnet](https://github.com/sontrh/simnet)

## Blocked on user

- Review and push the local commits. The published repository and its MIT
  license are already in place.
- Re-record the walkthrough or label the existing video as the original SDK
  11.3.7 demo. The updated script and current benchmark are in
  [SUBMISSION](SUBMISSION.md).
- Confirm checkpoint requirements in the registered project and submit the
  repository and walkthrough links. Checkpoint #2 closes on 2026-12-22 at
  23:59 UTC+8. Final submission closes on 2027-01-12 at 23:59 UTC+8.
  [Official schedule](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon)

## Next

- After publication, verify that the public one-command install resolves
  SDK 11.3.12 and that GitHub reports both CI jobs passing.
