# BT-1 status

## Done

- New local repository with a pinned SDK catalog, AST scanner, stdio MCP
  server, CLI, generated miner/validator/intent example and tests.
- Docker fixture lifecycle with fast and real block modes, seeded dev
  wallets, metagraph inspection and reset. The generated example includes
  live registration/discovery checks and a weights preview.
- Optional simnet registration-lookup test. A 28-prompt paired benchmark
  ran against Mac Studio oMLX, with nine reference checks on the official
  localnet. [Rubric v2 run artifact](evidence/omlx-rubric-v2.json)
- The opt-in pytest suite passed all 40 tests, including the real Docker
  fixture and simnet adapter. A separate real-block seed and metagraph read
  verified three UIDs on the 12-second fixture. Local package build and uvx
  from checkout passed.
- Install and demo instructions in [README](README.md). HackQuest copy, short
  pitch and script in [SUBMISSION](SUBMISSION.md). The [2:45 narrated video](demo/bt1-demo.mp4)
  is ready as a local 1080p MP4.

## Blocked on user

- **License decision pending.** Recommend MIT for a small developer tool.
  The owner chooses the license before repository publication.
- Upload the recorded walkthrough, then enter its link and the repo
  link in HackQuest. Account, team, checkpoint and submission actions are
  pending.
- In the registered HackQuest project, confirm whether each checkpoint is
  mandatory. Publicly listed deadlines are 2026-12-06 23:59 UTC+8 for the
  proposal, 2026-12-22 23:59 UTC+8 for the prototype, and 2027-01-12
  23:59 UTC+8 for final submission. [Official schedule](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon)

## Next

- The nusa-host1 model endpoint refused a connection on 2026-12-01. Run the
  same benchmark when the endpoint is serving and compare its paired results.
- The demo shows a terminal MCP client and actual CLI output. Editor UI
  coverage is still outside the recorded walkthrough.


## Track 2 self-review

1. **Practical utility and adoption.** The original demo stopped at a scan and
   generic scaffold. Added a paired v10/v11 example and a guided command that
   validates the migrated code on a disposable chain and cleans up the fixture.
2. **Technical execution and reliability.** Rubric v1 rejected a valid
   explicit default hotkey. Added a regression test and reran all 28 paired
   cases under rubric v2. Scores were 1/28 without and 27/28 with MCP lookups.
3. **Interoperability and extensibility.** The scan output required CI
   consumers to build their own adapter. Added a schema-validated SARIF export
   with line locations, migration guidance and incomplete-scan diagnostics.

These changes also make the project’s SDK upgrade use case and its tested
workflow clearer to judges assessing problem relevance and differentiation.
[Official criteria](https://www.hackquest.io/hackathons/2026-Bittensor-Global-Hackathon)
