# BT-1 status

## Done

- New local repository with a pinned SDK catalog, AST scanner, stdio MCP
  server, CLI, generated miner/validator/intent example and tests.
- Docker fixture lifecycle with fast and real block modes, seeded dev
  wallets, metagraph inspection and reset. The generated example includes
  live registration/discovery checks and a weights preview.
- Optional simnet registration-lookup test. A 28-prompt paired benchmark
  ran against Mac Studio oMLX, with nine reference checks on the official
  localnet. Results are in [the run artifact](evidence/omlx-2026-12-01.json).
- The opt-in pytest suite passed all 37 tests, including the real Docker
  fixture and simnet adapter. A separate real-block seed and metagraph read
  verified three UIDs on the 12-second fixture. Local package build and uvx
  from checkout passed.
- Install and demo instructions in [README](README.md). HackQuest copy, short
  pitch and a 2:45 script in [SUBMISSION](SUBMISSION.md).

## Blocked on user

- Select the public license and publish the GitHub repository.
- Record and upload the final walkthrough, then enter its link and the repo
  link in HackQuest. Account, team, checkpoint and submission actions are
  pending.
- In the registered HackQuest project, confirm whether each checkpoint is
  mandatory. Publicly listed deadlines are 2026-12-06 23:59 UTC+8 for the
  proposal, 2026-12-22 23:59 UTC+8 for the prototype, and 2027-01-12
  23:59 UTC+8 for final submission. [Official schedule](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon)

## Next

- The nusa-host1 model endpoint refused a connection on 2026-12-01. Run the
  same benchmark when the endpoint is serving and compare its paired results.
- Confirm the chosen editor workflow on camera before recording the final
  walkthrough. Stdio is exercised in the automated MCP client test.
