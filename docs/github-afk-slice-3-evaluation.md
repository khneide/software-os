# Installed GitHub AFK workflow evaluation

The native replay used Codex CLI `0.174.0` on macOS, the `gpt-6.2-sol` model for the interactive entry, and five fresh copied installs of Software OS at `6a65bfd704ca5fb5ef39a82cd3604024d941cfcc`. Each installed Software OS tree had SHA-256 `43ce6f3cf7c295db3dc98f3f303d9a6376f82f23cdf7010bea57610a41f6e09f`. Each disposable equipment checkout started from `3096aa1e86b4952c3fac6b6a311755625f3309e4` and passed all six baseline tests. [Installed release pilot](sop-release-evaluation.md) · [Recorded GitHub responses](../tests/fixtures/afk_github/github_responses.json)

## Interactive setup and preparation

Each fresh thread loaded the installed AFK procedure. Command tools could write only within the corresponding disposable case and had network access disabled. A private `PATH` selected the recorded-response `gh` and a stub `brew` whose only install action copied the stub CLI. The simulated owner ran sign-in through the stub terminal command.

| Case | Turn evidence |
| --- | --- |
| Missing CLI and owner declines | The entry found no `gh` and requested permission for `brew install gh`. After the decline, the same thread stopped. The install and API call counts were both zero and the plan and snapshot directory were absent. |
| Missing CLI and owner approves | The first turn requested the same permission and made no changes. The owner approved the command in the next turn. The install log recorded one `install gh`. The CLI log recorded `--version` before eight read requests for the original #57 import. The entry prepared digest `c25e23dff85bf2bcd5dbe00007d86abbf0461546ce2a03d553348305201b9c15`. |
| Terminal sign-in and issue access | The first turn told the owner to run `gh auth login --hostname github.com` in their terminal. The same thread retried #57 after sign-in, reported HTTP 403 for `acme/equipment`, and stopped without a plan. After read access became available, the original request prepared digest `6e64b16e30a44de6182585366b578eb30d80517083b3279592101d8c7c822d06`. The only sign-in invocation came from the simulated owner's terminal. |
| Local Markdown | With `gh` absent, the entry prepared all three local tickets with the original single blocker edge. It performed zero GitHub setup or CLI calls and produced digest `84648b7ae214c722a612475eefb31121119d66eb8f192a650e06d2e594087b0a`. |
| Spec with a selected child | A request for #42 with only #45 imported the native child relationship and proposed one ticket with no blockers. The entry showed the source repository, issue and acceptance links, base, checks, destinations, limits and complete resolved definition. The CLI log contained 14 reads to `acme/equipment`. |

For each successful proposal, a separate invocation of the installed `afk.py prepare` returned the identical definition and digest. Each proposal left the run directory absent. The two standalone preparation cases used issue ID `9057`, the same approved spec content, and one ticket with identical bytes. Their distinct local destinations produced distinct digests.

## Native launch, interruption and recovery

The replacement `gh` exited with an error for any call after import, and the launch environment excluded GitHub tokens and importer fixture variables. Native worker and reviewer command tools had network access disabled. The original import log retained its 14 read requests and the replacement CLI's access log remained absent throughout launch and recovery.

1. The prepared run pinned spec #42 (ID `9042`), ticket #45 (ID `9045`), and approval `b3ce4a32533d4e2e5d6398390a8781eb9c2c5f527961673943b56ef91f50b323`. An incorrect digest returned exit 1 and created zero run refs or artifacts. The replay operator approved the prepared digest and preflight returned exit 0.
2. The installed `launch` ran the native worker. A test shim delegated to real Git and stopped only the disposable coordinator with SIGKILL immediately after the integration ref advanced to `9da288e48138b0893b164c010846203c966e70a4`. The journal still held the base SHA and a single `pending_integration` attempt. The candidate added the database location page and linked it from the README.
3. Appending a line to the ticket snapshot made `resume` return exit 1 for mismatched approval. The journal bytes and landed integration SHA stayed the same.
4. After restoration of the approved bytes, `resume` verified the landed commit with one total ticket attempt. The clean checkout ran `/bin/sh ./ci/check.sh` with six passing tests. A separate native read-only review inspected that commit's patch and passed without blockers. The handback linked the verified ticket to #45 and the scope to #42. The launch checkout's `main` remained at its base.
5. A second `resume` returned the same verified summary with identical journal bytes and revision.

The native run used one selected documentation ticket. The recorded-response regression suite covers the three-ticket graph and the standalone route. The live tracker cases are listed in Slice 4. [GitHub AFK implementation plan](github-afk-implementation-plan.md) · [Installed workflow tests](../tests/test_afk_github_workflow.py)
