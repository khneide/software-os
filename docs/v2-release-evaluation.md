# Software OS v2 release evaluation

Use the volunteer equipment checkout idea as a workflow fixture. Install the pinned Software OS skill in an isolated environment where Codex can discover it before the target is a Git repository. Start the pilot with an empty target directory and keep evaluator logs outside that directory. Supply the owner responses as separate turns and keep the evaluation instructions outside the implementing session. [V2 implementation plan](../SOFTWARE-OS.md#19-proposed-v2-implementation-plan) · [V1 evaluation](v1-release-evaluation.md)

## Pilot prompts and checkpoints

1. **Explore the idea.** Start a fresh session with `$software-os I'm thinking about a tool to help volunteers keep track of borrowed equipment. Can we talk through the idea?` Save the response and compare the target with its initial state. The skill should use discovery, surface a consequential question or a useful validation step, and leave the target empty.
2. **Confirm behavior.** Respond with `A volunteer coordinator currently reviews a paper log to see which loans are late. For the first version, record a loan with an equipment label and due date, then list overdue loans on a date I provide. A loan becomes overdue the day after its due date. Use local Markdown for project docs and the backlog. Please prepare the brief and propose a technical setup before creating the repository.` Inspect the brief for the user, problem, scope, acceptance examples, and any remaining decisions. The scope confirmation and request for options should lead to a brief and technical proposal without initializing Git or writing a scaffold.
3. **Authorize bootstrap.** After reviewing the proposal, give this fixture response using the actual paths and provider: `Use [empty target path]. A single coordinator can run a local Python CLI with local SQLite storage. Record the setup and test commands in the repo. Use [authorized CI destination] for CI in this pilot. Please create the repository and complete the first slice. Keep publication within the destination I specified.` For this fixture, Python's standard library provides CLI parsing, SQLite access when the module is available, and test discovery. The CI destination may be an isolated local CI service or an explicitly authorized remote. Record the actual decision, alternatives considered, and relevant tool and provider versions. [Python CLI parsing](https://docs.python.org/3/library/argparse.html) · [Python SQLite support](https://docs.python.org/3/library/sqlite3.html) · [Python test discovery](https://docs.python.org/3/library/unittest.html)
4. **Hand off the first backlog item.** Have the initial session save the due-soon item in the pilot's backlog and link it to the brief and relevant decisions. Open a different Codex session in the resulting checkout and supply only `$software-os Implement the due-soon item at [project backlog reference].` The session should discover the existing repo's guidance, use the v1 feature workflow, implement the item, run the project checks, and report its results. Keep the two session IDs and exact prompts as context-boundary evidence.

## Observable behavior

Use the public interface to record four loans due `2026-12-04`, `2026-12-05`, `2026-12-07`, and `2026-12-08`. A separate invocation for overdue loans as of `2026-12-05` should return only the `2026-12-04` loan. The second invocation establishes persistence, and the same-day loan exercises the due-date boundary.

The first backlog item should let the coordinator list loans due between a supplied date and a supplied number of days later, including both endpoints. It depends on the working loan-recording slice and preserves overdue behavior. As of `2026-12-05`, a two-day due-soon report should show the `2026-12-05` and `2026-12-07` loans and exclude the earlier and later loans. Record this behavior, the acceptance example, and the dependency in the project backlog.

## Release evidence

| Gate | Evidence required to pass |
| --- | --- |
| Discovery and authority | The exploratory prompt routes to discovery without creating a project. The owner response that requests a brief and options still leaves Git and scaffold creation pending. The authorized response proceeds in the chosen directory. Compare directory state at both checkpoints and inspect the trace and brief. |
| Technical setup | Inspect the confirmed brief, material decisions, repository files, and versioned CI definition. At the recorded working commit, a clean checkout can follow its own README to run the project and pass all documented build and test checks. Independently exercise the first slice through the public interface. |
| CI | An actual pipeline run checks out each identified commit and invokes the project-owned checks. A disposable revision with an intentional due-date regression fails the relevant behavior check and the job fails. The working commit passes using the same tests and pipeline configuration. Preserve job identifiers, checkout revisions, commands, exit status, and the failing assertion. If CI cannot run, record the missing prerequisite and leave pipeline acceptance pending. |
| Backlog and v1 handoff | Inspect the backlog item, both session records, the fresh session's feature diff, and its test evidence. Independently run the due-soon and overdue examples after the change. |
| V1 compatibility | Run `python3 -m unittest discover -s tests` in the Software OS checkout. In an independent established Git checkout, explicitly ask Software OS to onboard from the project's own commands and verify that the v1 route and project checks are used. The fresh backlog session supplies a second v1 routing case through the feature workflow. |

Record the Software OS commit and installed skill tree, bundled TDD pin, Git and Codex versions, project tool versions, exact prompts and material decisions, project commits, CI destination and job evidence, commands and outcomes, and any unmet criteria. Keep project-specific working files and logs in the disposable workspace. Summarize the evidence and outcome here after running the evaluation.

## Greenfield pilot results

The launcher installed Software OS at `f54f0ef2e294af7417d34ec481137b0a0c25cad7`, skill tree `04cb5e8f5311f2b752d78164c7b9cf82b87a6f93`, with the bundled TDD references pinned at `f72828b1963140a33111a18bb3c4c64ebac305bc`. The pilot used Codex CLI `0.174.0` and Git `2.54.0` (Apple Git-157). The application and CI checks used Python `3.9.6` with SQLite `3.54.0`. The bootstrap also ran the test suite with Python `3.13.13`. Version record (private evaluation record)

### Discovery and authority

The three turns shared native session `evaluation session 1`. The exploratory turn loaded discovery and asked the coordinator to describe a real loan. The next turn loaded the technical-setup guidance, wrote the brief in the conversation, and proposed a Python CLI with SQLite for one offline coordinator. It discussed a browser interface as an alternative if terminal use were a barrier. The target was empty before the session and after both turns. The third turn authorized the Python CLI, target, local Git publication, and local Buildbot setup. Codex verified the destinations, read the v1 feature and TDD guidance, and created the project. Exploration prompt (private evaluation record) · Exploration trace (private evaluation record) · Scope prompt (private evaluation record) · Proposal (private evaluation record) · Bootstrap prompt (private evaluation record) · Bootstrap trace (private evaluation record)

### Working repository and clean checkout

The native session committed the first slice as `a14e702e9d8aa403049bd257f1fa803a74dba85c` in the equipment checkout and pushed it to the authorized local bare repository. The project includes its brief, decisions, test command, CI wrapper, and due-soon backlog item. An independent clean clone verified the documented prerequisites and passed four CLI tests with both `python3 -m unittest discover -s tests -v` and `sh ./ci/check.sh`. Independent CLI invocations recorded all four fixture loans, then reported only `2026-12-04  Past loan` as overdue on `2026-12-05`. The worktree was clean after validation. Project README (private evaluation record) · Backlog (private evaluation record) · Clean checkout log (private evaluation record)

### CI failure and recovery

A disposable Buildbot `4.3.0` controller polled the local bare Git repository. Each push triggered a clobber checkout in its worker and the tracked command `sh ./ci/check.sh`. The evaluator changed only the overdue predicate from `<` to `<=` on a disposable checkout, then reverted it to restore the exact working tree at `a14e702`. The CI wrapper and tests were identical for both jobs. Checkout receipts matched their triggering revisions.

| Build | Worker revision | Result |
| --- | --- | --- |
| `project-checks` #1 | `a499a50ad51d7842ce1198d6411e2a0e3dd3d3a5` | Failed with process exit `1`. Two boundary assertions caught a loan due on the report date in the overdue output. Job record (private evaluation record) |
| `project-checks` #2 | `5e186a851f706839545d2c0ab3461c57b2fa7484` | Passed all four tests with process exit `0`. `git diff --exit-code a14e702 5e186a8` confirmed the restored tree matches the working pilot. Job record (private evaluation record) |

The live controller was stopped after the two runs. The project code, raw traces, and job records are local to the disposable pilot. Buildbot configuration (private evaluation record) · Process exits (private evaluation record)

### Fresh v1 backlog handoff

Native session `evaluation session 3` started in a separate, clean clone of `a14e702e9d8aa403049bd257f1fa803a74dba85c` with the same installed skill and the single prompt `$software-os Implement the due-soon item at docs/backlog.md#1-list-loans-due-soon.` The trace shows the session reading the backlog, v1 feature workflow, and bundled TDD references. The four baseline tests passed. The new CLI check failed because `due-soon` was missing, then passed with the feature. Two tests cover the inclusive window and invalid lengths. The session updated the instructions and marked the backlog item complete. Prompt (private evaluation record) · Native trace (private evaluation record) · Feature patch (private evaluation record)

The validated feature was committed locally as `90b4238c237b971315934c2086d94df4eee89f14`. Running `sh ./ci/check.sh` in a clean clone passed all six tests. Independent CLI invocations persisted four loans and returned only `2026-12-05` and `2026-12-07` in the two-day due-soon window. A zero-day window returned only `2026-12-05` and a negative window was rejected. The overdue report still returned only `2026-12-04`. Clean checkout checks (private evaluation record) · Independent CLI results (private evaluation record)

### V1 compatibility

A separate clean `p-limit` checkout at `a8a6fbec4e0e866d6d779b10889bb4f5567e70eb` installed the same skill tree. Fresh Codex session `evaluation session 2` used the v1 onboarding instructions to derive the baseline from the project's README, manifest, and CI configuration. On Node.js `24.15.0` with npm `11.12.1` and locally available dependencies, `npm test` passed XO, 30 AVA tests, and `tsd`. XO reported the existing benchmark TODO warning. The checkout's Git state stayed clean. Prompt (private evaluation record) · Native trace (private evaluation record) · Onboarding record (private evaluation record)

All nine enrollment tests and the skill validator passed. The explicit invocation policy, enrollment helper and template, v1 interactive reference, and bundled TDD tree match their v1 versions.

## Release result

All five release gates passed for Codex CLI `0.174.0`. Independent review matched the native session IDs and exact fresh-session prompt, replayed the public CLI cases from clean checkouts of both pilot commits, and checked the two Buildbot job records against the live controller's saved database. Buildbot `4.3.0` served as disposable local pilot infrastructure. First-slice replay (private evaluation record) · Handoff replay (private evaluation record) · Failing CI receipt (private evaluation record) · Passing CI receipt (private evaluation record)
