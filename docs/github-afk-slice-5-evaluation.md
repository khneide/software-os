# GitHub connections evaluation

This report describes the original evaluation builds. Test accounts and trackers are labeled consistently for publication.

All four live scenarios passed with two authorized private test repositories, saved GitHub CLI logins, and a scoped read-only token. The copied-install fixtures also passed both onboarding routes and the multi-repository matrix. [Slice 5 acceptance](github-afk-implementation-plan.md#slice-5-handoff) · [Slice 4 live baseline](github-afk-slice-4-evaluation.md#live-results) · [Live results](#live-results)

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

Use two owner-designated private GitHub.com test repositories with Issues enabled. Start with each account able to access its own repository. After verifying that separation, use approved temporary grants to test both accounts' access to both repositories. Arrange enough access for the approved publication cases and use a resource owner that permits the fine-grained tokens needed for the cases. Get approval for fixture writes and use only the designated repositories. Reuse the bug, refactor, and equipment feature from Slice 4 as the regression baseline. Record ready-label mapping, source URLs and issue IDs before the test. [Slice 4 fixture definitions](github-afk-implementation-plan.md#slice-4-handoff)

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

Each repository has one spec (#1) and three native sub-issues (#2–#4). Issue #3 is blocked by #2, and all four issues carry the mapped `enhancement` label. The installed publication adapter confirmed authorship for both accounts. The active GitHub CLI login was test account A before and after live operations.

| Private test repository | Author of spec #1 and issues #2–#4 |
| --- | --- |
| Test repository A | Test account A |
| Test repository B | Test account B |

| Check | Observed result |
| --- | --- |
| 1. Separate repos and account isolation | Before collaborator access, the owner-only token and CLI cases imported their respective repos. Both alternate-account CLI checks returned HTTP 404. Four imports used 26 tracker GETs each, with the source repository and expected actor verified for every request. The opposite-origin clones reused the source preferences, and each repo's tracker digest stayed the same. Recorded request intervals overlapped by 16.240 seconds for the original checkouts and 16.152 seconds for the opposite-origin clones, measured from the audit logs on the same filesystem clock. |
| 2. One account across two repos | After reciprocal access, the CLI connection for test account A was saved separately for each source repository. Both opposite-origin clones reused those choices and imported their intended source. |
| 3. Read-only token | After private terminal entry, CLI and token imports produced identical source data and snapshots. A one-time token selection preserved the saved CLI choice, and a saved token preference worked from another clone before the original preference was restored. GitHub rejected publication with HTTP 403, the adapter exited `2`, and the tracker snapshots were byte-identical with SHA-256 `062024482a9064c30a13d4c392a68d89ec15f1f2decb5cdc4305bbfd01f1d16e`. |
| 4. Two accounts on one repo | A one-time import of test repository A through test account B’s CLI connection preserved the saved token preference. The next import reused that preference. Changing the saved preference to the CLI connection for test account B applied in the opposite-origin clone. Both isolated preferences were restored after the checks. Across cases 2 and 4, all 130 tracker GETs were attributed to the intended actor and the tracker digests stayed the same. |

After browser consent, Software OS successfully verified the CLI connection for test account A before reading the first repository. The initial CLI imports matched byte for byte and preserved the acceptance criteria and dependencies from the Slice 4 equipment baseline. All four copied installs in the live matrix matched the source skill tree at revision `290459ef26ffc18c5c0248b0ff537e2ec2dbefaa` and SHA-256 `910d6197d5806563203d9e357668d95770d7fb3b20b03e959de7f0abc81412f4`. The approved access grants were then added to the two test repositories and all four account–repository pairs successfully read their target spec.

The live environment check supplied the scoped test token privately as `GH_TOKEN`. Choosing the CLI connection for test account B named the conflicting variable and made zero repository requests. Retrying with `env:GH_TOKEN` made one identity GET followed by 26 tracker GETs and matched the saved source and snapshot bytes. The active CLI login and saved preferences stayed the same. The expired-token case was covered in the automated fixtures.

Separate offline AFK runs used the approved snapshots from both live trackers. The local Git control commits used different configured identities. All six AFK ticket commits used `Software OS <software-os@localhost>` as author and committer. The runs preserved both Git configurations and `main` tips and made zero GitHub requests during AFK.

The development archive retains the evaluation records.

## Reuse and cleanup

- Keep the two repositories, their issue graphs, and both saved GitHub CLI logins for future live checks. Retain the copied-install fixtures and sanitized receipts for regression comparisons.
- After owner approval, remove the temporary reciprocal collaborator grants when the shared-access tests are finished. Revoke the evaluation-only PAT and remove its corresponding saved connection. Delete the temporary checkouts and AFK run directories after retaining the sanitized evidence.
