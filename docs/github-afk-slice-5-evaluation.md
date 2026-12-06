# GitHub connections evaluation

The copied-install fixtures passed both onboarding routes and the multi-repository matrix. Live CLI checks passed in one authorized private repository. Live private token checks are pending. [Slice 5 acceptance](github-afk-implementation-plan.md#slice-5-handoff) · [Slice 4 live baseline](github-afk-slice-4-evaluation.md#live-results) · [Live results](#live-results)

## Offline evidence

Run both gates from the Software OS source checkout.

```sh
python3 -m unittest discover -s tests
python3 scripts/evaluate_sop.py check
```

| Acceptance | Evidence from the automated suites |
| --- | --- |
| Select and remember a connection | First use with one login, two logins sharing a repo, one login shared by two repos, a one-operation override, a changed preference, and reuse from a clone with a different origin. The fixture checks the normalized source URL key and verifies the login before repository reads. [Copied import tests](../tests/test_afk_github_connections.py) |
| Onboarding and isolation | The credential tests exercise named CLI retrieval, private terminal input, named token storage and session-only use, reuse of the original issue request, matching and conflicting environment credentials, expired credentials, and denied reads. The fixture overlaps a CLI import with a token import, changes an issue between capture passes, and checks each page and retry against the expected login and connection. [Connection tests](../tests/test_github_connection.py) · [Copied import tests](../tests/test_afk_github_connections.py) |
| Approved publication | The copied adapter publishes a spec through a named CLI login and labelled tickets through a write token. It checks repository, authors, parent membership and blocker edges. The read-only token case leaves both fake trackers unchanged even with a broader CLI login for the same account. Approval, identity mismatch and partial-write cases exercise the stopping conditions. [Copied publication tests](../tests/test_github_publish.py) |
| Credential and AFK boundaries | Distinct fake secrets exercise terminal output, logs, user-local preferences, saved inputs and offline artifacts. The approved equipment snapshot runs through interruption and recovery with no GitHub calls or token variables in workers and review. Local Markdown recovery also runs without `gh`. [Copied AFK workflow tests](../tests/test_afk_github_workflow.py) |

The full unit suite passed all 147 tests, including 25 focused connection, copied import, and copied publication tests. The offline SOP check returned the expected dependency graph, and `git diff --check` passed. The fake GitHub CLI and fake OS credential store provide controlled request and token evidence. Browser consent, the real OS credential store, and GitHub-enforced permissions require the live checks below.

## Copied-install onboarding replay

Two native Codex sessions started with fresh copied Software OS installs and disabled tool network access. Each offered both setup routes before tracker access and resumed the original equipment issue #57 (fixture ID `9057`) after the simulated setup. A separate invocation of the installed `afk.py prepare` reproduced each approval digest. Both sessions kept fixture token values out of retained files and stopped at approval.

| Route | Turns | Tracker reads using the selected connection | Approval SHA-256 |
| --- | ---: | ---: | --- |
| Simulated CLI browser consent, `cli:equipment-reader` | 2 | 9 | `5d044145340f3042a85594078e822d74f11b28f4fc4e0124c42840d786591e92` |
| Private terminal entry with a fixture token, `token:equipment-local` | 3 | 9 | `cc8fe01d0e05d7b6be7b3535d67eff0da2f816285c58fdff96ed9bf96d9eb49e` |

The development archive retains the evaluation records.

The copied install from `c7a39e35c1aa8b32764c103c19e6e0abd7ff7205` also replayed the archived Slice 4 bug, refactor, and equipment captures. The replay used the saved tracker responses and made zero live requests. All eight snapshot files were byte-identical to their approved copies. Source metadata, snapshot paths, and the feature graph matched. The tracker request sequence matched all 42 archived GETs, with 8 each for the bug and refactor and 26 for the feature. The sanitized receipt is the private evaluation records. [Slice 4 live baseline](github-afk-slice-4-evaluation.md#live-results)

## Live setup and onboarding

Use two owner-designated disposable GitHub.com repositories with Issues enabled and two test accounts that can read both. Arrange enough access for the approved publication cases. Use a resource owner that permits the fine-grained tokens needed for the cases. Get approval for fixture writes and use only the designated repositories. Reuse the bug, refactor, and equipment feature from Slice 4 as the regression baseline. Record ready-label mapping, source URLs and issue IDs before the test. [Slice 4 fixture definitions](github-afk-implementation-plan.md#slice-4-handoff)

Install Software OS in copy mode in disposable local checkouts. Include a second clone and a fork checkout whose origin differs from the source issue repository. Record the source revision and copied skill digest. Use fresh Software OS preferences outside the checkouts, with `SOFTWARE_OS_GITHUB_CONFIG_DIR` set to an absolute directory under the evaluation root. Use a disposable CLI configuration for the initial sign-in and a unique name for each remembered token. [Installer instructions](../README.md#install-for-codex-in-one-repository)

1. With no saved connection, ask the installed `$software-os` entry to prepare a local AFK run for the chosen issue URL. Follow the installed CLI login instructions. The owner selects the first test account in the browser, then resumes the same issue request. Retain the pre-setup request, the verified repository and login, and the returned snapshot paths. Record the CLI account after browser consent as the baseline for later operations.
2. Start another fresh setup for the token route. Follow the installed procedure to select the resource owner, expiration, repos and **Issues read** permission. Use private terminal entry to save the named connection, or run the original importer with `--connection prompt` for a session-only check. Confirm the reported login and read access, then resume the original request. Check that the remembered connection works from another clone. [Installed setup procedure](../skills/software-os/references/github.md)

## Live operation checks

Record the active CLI login before and after the operation matrix, with environment tokens removed for the status command. Keep only the login in the receipt.

```sh
env -u GH_TOKEN -u GITHUB_TOKEN -u GH_ENTERPRISE_TOKEN -u GITHUB_ENTERPRISE_TOKEN \
  gh auth status --hostname github.com --no-refresh --json hosts \
  --jq '.hosts["github.com"][] | select(.active) | .login'
```

| Case | Required result |
| --- | --- |
| One account across two repos | Use the CLI connection on the first repo and reuse it on the second. Remember the choices. On another clone, `status --repo` shows the same source repository preference. Import from the fork checkout using a source URL under the other repo and confirm the source and checkout in the response. |
| Two accounts on one repo | Choose the second account explicitly for one import and confirm the saved preference stays in effect for the next import without an override. Change it with `prefer --repo ... --connection ... --issue ...`, then confirm the next import and `status` show the changed login. |
| Two accounts and two methods at the same time | Run the two copied importers in separate processes, with the first account's CLI connection on one repo and the second account's named token on the other. Retain separate start and finish times. Verify overlapping execution, the login and repository on every recorded command, and identity consistency across paginated reads and capture passes. |
| Environment credentials and denied access | With the matching read-only token provided privately as `GH_TOKEN` or `GITHUB_TOKEN`, run the same import. Try an explicitly conflicting selection and an expired test credential. Verify that the named variable or connection is identified, that no repository reads occur before identity verification succeeds, and that the original import resumes after correcting the choice. For a denied read, record the named repository and failed check, and verify that no broader connection is attempted. |
| Approved spec and tickets | Use the installed planning procedure to author the spec and tickets, then approve the exact drafts, logins, targets, label and graph. Publish the spec through the designated CLI connection and the tickets through the designated write-enabled connection. Verify the issue authors, URLs, labels and parent and blocker relationships on GitHub. [Installed publication procedure](../skills/software-os/references/discovery.md#publish-planning-artifacts-to-github) |
| Read-only publication | Use the same read-only credential that imported successfully for an approved disposable test publication. Keep a broader saved CLI login for that account available. The attempt must report the repository and **Issues write** requirement. Compare the complete paginated issue listing across open and closed states, labels and relationship records before and after to detect any unexpected issue or tracker change. |

For request evidence, record timestamps, method, endpoint, and the verified login and connection reference. A local GitHub CLI audit shim can check `GET user` privately with the same operation environment before a repository call and record only the resulting login. For `--paginate`, retain the endpoint and page evidence with the same per-command credential. Keep the test tracker read-only during the import evidence window and compare canonical before and after records for the selected issues, comments and relationships. [Read-only baseline procedure](github-afk-slice-4-evaluation.md)

Keep token values and browser device codes out of terminal transcripts, request logs, and receipts. Retain the copied install hash, issue IDs and URLs, approved publication inputs, resulting authors and edges, active login comparison, canonical tracker diffs, and both offline gate results. Use the fake-token suites for explicit leak checks.

## Live results

The developer authorized live operations in one new private repository, test repository A. The two-repository and two-author success cases have offline fixture coverage. Live verification of those cases requires authorization for a second disposable repository and access for both accounts.

| Check | Observed result |
| --- | --- |
| CLI login and identity | After browser consent, Software OS verified the CLI connection for test account A and issue read access, then remembered that connection for the test repository. The active CLI login was test account A before and after the checks. |
| Approved spec and ticket publication | test account A authored spec #1 and tickets #2, #3, and #4. All four carried the mapped `enhancement` label. The tickets were native sub-issues of #1, and #3 was blocked by #2. |
| Read-only import and preference reuse | Two copied installs with different checkout origins imported the same source using the remembered connection. Each made 26 tracker GET requests. Both wrote byte-identical snapshots, preserved the acceptance criteria and dependency order from the Slice 4 equipment baseline, and yielded an empty tracker diff. |
| Denied access | The explicit the CLI connection for test account B selection verified that login and reported denied read access to the test repository. The import stopped. |
| Private token | Live private terminal entry, read-only import, and denied publication are pending. |

Both live copied skill trees had SHA-256 `910d6197d5806563203d9e357668d95770d7fb3b20b03e959de7f0abc81412f4`. The shared snapshot directory was `605b71da40188506ae77e8cf242afff828d079235c8fdd81b58fcf6bd84c4492`. The sanitized CLI receipt is the private evaluation records on the evaluation host.
