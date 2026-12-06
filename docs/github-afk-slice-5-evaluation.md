# GitHub connections evaluation

Use this runbook for Slice 5 acceptance from a fresh copied Software OS install. The offline fixtures cover credential selection and isolation. The live matrix is pending. [Slice 5 acceptance](github-afk-implementation-plan.md#slice-5-handoff) · [Slice 4 live baseline](github-afk-slice-4-evaluation.md#live-results)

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
