# GitHub issues as input to local AFK runs

**Approved for implementation.** Give the local AFK runner either one GitHub issue describing a bounded code change or a feature spec with selected child tickets. The developer reviews the scope and approves the run. The result is a local integration branch, a verified commit, and a handback linked to the original issues.

Matt’s `to-spec` and `to-tickets` already publish to the configured GitHub tracker. The missing piece is the handoff from those issues to Software OS, whose AFK runner accepts checkout-relative Markdown files. Keep the upstream skills as the authors and use the existing local runner for approval, sequential execution, recovery, and review. The scope ends at local handback. [Upstream ticket format](../vendor/mattpocock-skills/skills/engineering/to-tickets/SKILL.md) · [Current AFK contract](../skills/software-os/references/afk.md) · [Release roadmap](sop-integration-plan.md#stage-6-verify-the-installed-release)

## Developer workflow

### One code-change ticket

In the target checkout, ask `$software-os Prepare a local AFK run for https://github.com/acme/equipment/issues/57. Show me the definition and digest.` An open, ready ticket with a clear outcome and verifiable acceptance criteria can enter directly. The issue body or its authoritative agent brief supplies the assignment. Skip `$to-spec` and `$to-tickets` for this route.

| Example ticket | What verification should establish |
| --- | --- |
| Fix a bug in the overdue count | Reproduce the reported failure on the starting revision. Demonstrate that the regression test passes after the fix. |
| Refactor the loan query | Check the named public behaviors before and after the refactor. Also verify the requested structural change, such as removing a duplicate query. |
| Add a flag, update a dependency, or change a build script | Exercise the outcome the ticket specifies using the relevant CLI, integration test, or build. |

These are verification examples. Ticket type labels are optional context. The same importer, approval and runner apply to every kind of code change. If the outcome or checks are unclear, preparation identifies the missing decision. After approval, inspect or resume the run as in steps 4 and 5 below.

### A spec with selected tickets

| Step | What the developer does | What they get |
| --- | --- | --- |
| 1. Write the spec | In the target checkout, ask `$software-os Draft a spec for our agreed feature and show me what will be published to the configured GitHub tracker.` Review the test approach and authorize publication. Software OS uses pinned `to-spec` to author the draft. | A spec issue, for example `acme/equipment#42`. |
| 2. Create tickets | Ask `$software-os Break down https://github.com/acme/equipment/issues/42 into implementation tickets and show me what will be published.` Review the split and blockers, then authorize publication. Software OS uses pinned `to-tickets` for the breakdown. | Ready-labeled tickets. In this example, #43 and #45 can start independently. #44 needs #43. |
| 3. Prepare locally | Ask `$software-os Prepare a local AFK run for https://github.com/acme/equipment/issues/42 with tickets #43, #44 and #45. Show me the definition and digest.` Start here if the backlog already exists. | Source links, acceptance criteria, blocker graph, base commit, checks, local destinations, limits, the complete definition and its approval digest. |
| 4. Launch | After reviewing the definition, reply `I approve <exact SHA-256>. Launch this run.` | The local runner starts one eligible ticket at a time. #44 becomes runnable once #43 passes integration checks. |
| 5. Inspect or resume | Open the reported handback or ask `$software-os Resume the same run with my approved digest <SHA-256>.` | Ticket outcomes, exact integration SHA, checks and independent review. Publishing the branch or closing tickets is a separate developer action. |

Selecting a single child ticket works the same way. The developer initiates every import and launch. The ready label filters eligible work. Only explicit approval of the run digest authorizes execution.

### Working across company and personal repositories (Slice 5)

Start with the repository and the task, for example `$software-os Prepare a run for https://github.com/acme/equipment/issues/57`. If GitHub needs setup, Software OS walks the developer through it in that conversation. It offers existing credentials and two ways to connect an account. The browser or a private terminal prompt handles the steps that require the developer's identity or secret.

| Connection method | What Software OS guides the developer through |
| --- | --- |
| GitHub CLI login | Start `gh auth login --hostname github.com --web`, explain the Git protocol prompt, and identify the intended account on GitHub's authorization screen. Explain the access shown there so a developer who wants repository-specific permissions can choose the token route. |
| Personal access token | Use an existing token or open GitHub's fine-grained token form. Walk through resource owner, expiration, selected repositories and permissions. For issue import, request Issues read access. For authorized issue publication, explain the Issues write access it needs. Accept the token through private local entry or an existing environment variable. [GitHub token settings](https://github.com/settings/personal-access-tokens/new) |

Verify the login and access to the requested repository, show both to the developer, then continue their original task. One account can serve several repositories. Work and personal accounts can use different connection methods side by side. When accounts share a repository, let the developer choose which to use and inspect or change the remembered preference.

## Import design

### GitHub CLI setup

Check for `gh` when the developer requests a live GitHub import. Local Markdown runs, resume from a saved snapshot, and tests with a fake `gh` can proceed without an installed GitHub CLI.

- If `gh` is missing, show the exact install command for the developer’s platform and ask permission to run it. On approval, install it and verify that `gh --version` succeeds. If the developer declines, stop the import.
- If sign-in is needed, guide the developer through CLI login or private token setup. After setup, verify read access to the requested issues and continue the original import. If access fails, identify the repository and the failed read. [Installed GitHub connection procedure](../skills/software-os/references/github.md)

The interactive Software OS procedure handles setup and permission. Direct importer calls return an actionable setup error unless the owner explicitly selects private terminal entry with `--connection prompt`.

### Import command

Run the importer from the local host. `skill_dir` is the installed Software OS skill directory. The authenticated `gh` CLI needs read access to the selected repository’s issues.

```sh
python3 "$skill_dir/scripts/afk_github.py" --checkout "$PWD" \
  --spec https://github.com/acme/equipment/issues/42 \
  --ticket 43 --ticket 44 --ticket 45
```

For a standalone ticket, use the same importer with one issue URL.

```sh
python3 "$skill_dir/scripts/afk_github.py" --checkout "$PWD" \
  --issue https://github.com/acme/equipment/issues/57
```

Accept either `--issue` or `--spec` with one or more `--ticket` arguments. The supplied URL fixes the GitHub.com repository for every request, including in a fork. Show both the source repository and target checkout during review. Reject PRs and leave unselected work out. The command prints JSON with the existing plan’s `spec` and `tickets` paths and a source summary for the operator. The procedure fills in checks, limits, Git refs and the run directory from project and owner choices. Issue and comment text cannot set those fields.

**Capture the source.** Use argument arrays with `gh api --hostname github.com --method GET`. Read the selected issues, comments and blocker relationships. For a spec run, also read the spec and its child membership. Follow pagination. Preserve stable repository and issue IDs, issue numbers, URLs, titles, bodies, labels, state, source update times and comment IDs, authors, bodies and update times. Re-read the relevant content and relationships before publishing a snapshot. Retry a changing capture a bounded number of times, then report the issues that changed. Authentication, rate limits, incomplete pages or inaccessible blockers must produce an actionable error. [GitHub CLI pagination](https://cli.github.com/manual/gh_api) · [Issue comments](https://docs.github.com/en/rest/issues/comments)

**Interpret the tickets.** Apply these rules before preparing a run.

| Input | Proposed behavior |
| --- | --- |
| Eligibility and membership | Require an open ticket with the project’s mapped `ready-for-agent` label. Standalone tickets can have any type and need no parent. For a spec run, verify membership using native sub-issues or the pinned tracker’s explicit parent reference. A parent groups work. Only a blocking relationship orders it. |
| Acceptance criteria | Use the maintainer’s authoritative `Agent Brief` when present, otherwise use the issue’s checklist. For a prose ticket, the procedure proposes verbatim statements of the expected outcome and the importer validates them against the captured text. Show those statements and their source during normal approval. If authorship is unclear or multiple briefs compete, let the owner select the exact comment URL. Join continuation lines into each criterion and preserve the original formatting in the full brief. If criteria are missing, identify the issue to clarify. Other comments are attributed context. |
| Dependencies | Read native `blocked_by` relationships. Support the pinned tracker’s top-level `Blocked by:` line and the ticket template’s `## Blocked by` section for text-backed tickets. Conflicting declarations need resolution. Use an explicit text-backed mode if the project uses that convention and native relationships are unavailable. An API failure alone cannot establish an empty graph. |
| Scope and closed blockers | Every open prerequisite must be selected and eligible. Report missing prerequisites by URL. Record an out-of-scope prerequisite closed as completed in the approved snapshot, and show it as an assumption about the chosen base. A closure for another or unknown reason needs clarification. Reject cycles, self-dependencies and cross-repository blockers in this first version. |

[Matt’s GitHub tracker conventions](../vendor/mattpocock-skills/skills/engineering/setup-matt-pocock-skills/issue-tracker-github.md) · [Agent brief examples](../vendor/mattpocock-skills/skills/engineering/triage/AGENT-BRIEF.md) · [GitHub sub-issues](https://docs.github.com/en/rest/issues/sub-issues) · [GitHub issue dependencies](https://docs.github.com/en/rest/issues/issue-dependencies)

**Bind GitHub evidence to the approval.** Generate `.scratch/afk-imports/<snapshot-hash>/spec.md` and `issues/<number>-github-<id>.md` underneath the same snapshot directory. Each ticket starts with the numbered title, normalized status, selected blocker numbers and complete acceptance checklist expected by the local parser. Put the attributed source, authoritative brief reference and relationship evidence under a separate heading in the same approved Markdown file. Keep source text out of control fields. Re-parse the generated files with the existing AFK parser and compare the resulting criteria and graph to the captured issues before publishing.

For `--issue`, render both local files from the same captured issue revision. The scope file identifies the issue and reproduces its authoritative description and constraints. The ticket file supplies its criteria and blocker evidence. Show one GitHub issue and one work item in the approval and handback. The two local paths satisfy the runner’s existing input contract. An open blocker stops a standalone import and is reported by URL.

Sort by stable identifiers, use deterministic rendering, and exclude the local clock from the snapshot hash. Build in a temporary sibling directory and publish the complete directory atomically. Reuse an existing snapshot only after checking its bytes and ordinary file paths. Keep snapshots outside the AFK run directory and retain them for resume. A failed import must leave existing snapshots and Git refs intact.

**Run from the approved copy.** The regular `afk.py prepare`, `preflight`, `launch` and `resume` commands consume the generated paths. The existing digest covers their paths and bytes, including provenance. Workers need no GitHub calls or credentials from the importer. Later GitHub edits require a fresh import and approval to enter a run. Editing a local approved file prevents launch or resume with the old digest. The human-readable handback can recover URLs from the approved snapshots alongside the existing JSON results. [Approval and recovery](../skills/software-os/references/afk.md#obtain-and-verify-approval)

## Implementation order and acceptance

| Slice | Work | Acceptance before moving on |
| --- | --- | --- |
| 1. Read GitHub issues | Add the installed `scripts/afk_github.py` reader and recorded-response tests for both entry points. Cover a standalone issue without a parent or type label, a prose ticket, Matt’s published ticket, and a triaged brief. | A fake `gh` records only GET requests to the explicit repo. A brief on page two is found. PRs, denied reads, changing input and ambiguous briefs produce specific errors. |
| 2. Produce AFK inputs | Add deterministic rendering and atomic publication. Reuse `markdown_snapshot` and `ticket_snapshots` for validation. | A standalone issue yields one runnable ticket, and an open blocker prevents its launch. The three-ticket graph and multiline acceptance criteria survive a round trip. Repeated imports reuse identical bytes. An edited brief or changed choice of acceptance statements changes the snapshot. Quoted headings in comments cannot add blockers. Missing, closed, conflicting and cyclic dependencies exercise the rules above. |
| 3. Connect the installed workflow | Update the skill entry, AFK procedure and README with the interaction above, both tracker formats, and handback lookup. Feed the generated paths to the existing plan builder procedure. | From a clean installation, prepare the definition, approve its exact digest, launch, interrupt and resume locally with GitHub access disabled for the run. A modified local snapshot stops recovery. Existing local Markdown runs and schema-1/schema-2 recovery pass. |
| 4. Verify against GitHub | Run a standalone bug, a standalone refactor, and the three-ticket equipment feature from GitHub in a designated test repo. Run the unit suite and offline SOP checks. Record source IDs, digests, dependency order, verified SHAs, checks and review. | The bug regression fails on the base and passes on the fix. The refactor preserves public behavior and achieves the requested structural change. The feature retains the expected graph and CLI behavior. Each handback maps outcomes to the original issues. Compare tracker state before and after the AFK runs to verify read-only behavior. |
| 5. Guide GitHub setup and select credentials per repository | Guide CLI login and personal access token setup from the installed Software OS entry. Remember the developer's choice for imports and authorized publication. | From a fresh install, finish each method using the instructions Software OS supplies and resume the original task. Cover one or several repositories and accounts, including concurrent use of both methods. Verify issue authors, the active CLI account before and after the operations, and credential isolation. |

### Slice 3 handoff

Feed the importer's checkout-relative `spec` and `tickets` into the existing AFK plan. Use `checkout` and `source.repository` to show the target and GitHub repository during review. Use `source.spec` and `source.tickets` for issue links, membership, acceptance criteria and their source URLs, and selected blockers. `source.spec` is `null` for a standalone issue. Show each `source.completed_blockers` record as an assumption about the approved base, associated with the tickets that list its issue number in `completed_blockers`.

Pass the mapped label with `--ready-label` and use `--text-backed` for projects that explicitly use text relationships. When the owner disambiguates an Agent Brief or selects verbatim criteria, repeat `--brief-url` or `--criterion NUMBER:TEXT` as needed. For handback, recover `issue.url` and `authority_url` offline from the `### Metadata` JSON block directly under `## GitHub source` in each approved snapshot. For a standalone import, report the issue once even though the plan has separate spec and ticket paths. [Recorded equipment responses](../tests/fixtures/afk_github/github_responses.json)

Exercise a missing CLI with installation both approved and declined, an installed CLI needing sign-in, and an authenticated account lacking read access. Verify that successful setup resumes the original import and local Markdown runs skip setup entirely.

Use `python3 -m unittest discover -s tests` and `python3 scripts/evaluate_sop.py check` for the regression gates. Reuse the equipment fixture and existing installed-release pilot for the end-to-end comparison. [Equipment fixture](fixtures/upstream-equipment/README.md) · [Installed-release evaluation](sop-release-evaluation.md)

### Slice 4 handoff

All three live cases and both offline gates passed. Use the runbook to repeat the evaluation and retain the verification evidence. [Live results](github-afk-slice-4-evaluation.md#live-results) · [Evaluation runbook](github-afk-slice-4-evaluation.md)

The live evaluation needs an owner-designated GitHub.com test repository, a signed-in `gh` with read access, and the actual URLs and numbers for the two standalone tickets, feature spec, and three selected children. Agree on the mapped ready label and relationship mode. Complete any authorized tracker setup before recording the initial tracker state. Use a fresh copied install, disposable equipment checkout, and separate local refs and run directory for each case. [Equipment seed and checkout setup](v3-pilot-protocol.md#prepare-an-identical-checkout-for-each-candidate) · [Installed GitHub workflow](../skills/software-os/references/afk.md#import-github-issues)

| Case | Starting revision and verification |
| --- | --- |
| Standalone bug | In the disposable bug checkout, commit a seeded regression that changes the overdue report predicate from `due_date < ?` to `due_date <= ?`. Use a standalone ticket matching the recorded due-today issue. Run `python3 -m unittest discover -s tests -k test_due_today_and_future_loans_are_excluded` on the seeded base and on the verified SHA. Record the due-today loan appearing on the base and the same test passing on the fix. Run `sh ./ci/check.sh` on the fix and check that the report still lists older loans in the original format. |
| Standalone refactor | Start from the stock equipment seed. Give the ticket one structural outcome. Share the duplicated row projection and ordering between the `overdue` and `due-soon` queries in `equipment.py`. Run `sh ./ci/check.sh` on both revisions. Compare exit codes and output for empty reports, date boundaries, and same-date loans in recording order using the same inputs in fresh databases. Inspect the final diff to confirm both commands use the shared query and retain their distinct parameterized date predicates. |
| Three-ticket feature | Start from the stock equipment seed and use the equipment spec and ticket split. Total count and database documentation are initially ready. Overdue count depends on total count. Confirm the approved graph and show from the journal that overdue count started from an integration revision containing the verified total-count commit. Run the project suite and independent CLI acceptance on a clean checkout of the verified SHA. |

[Recorded due-today issue and feature graph](../tests/fixtures/afk_github/github_responses.json) · [Equipment spec and tickets](fixtures/upstream-equipment/README.md) · [Independent CLI acceptance](v3-pilot-protocol.md#public-behavior-check)

Before import and after each handback, collect the same GitHub evidence with `gh api --hostname github.com --method GET` against the designated repository. Save repository and issue records, all comment pages, the spec's child membership and each ticket's blocker relationships. Include any prerequisite issues read by the importer. In text-backed mode retain the bodies containing relationship declarations. Compare canonicalized records ordered by stable ID, including state, labels, bodies, comments, update times and relationships. Retain the before and after records and their diff, along with the import request methods and endpoints. Keep the run local through handback.

For each case, retain the source repository and issue IDs and URLs, authoritative acceptance links, importer snapshot paths, exact approved definition and digest, run ID, base and integration SHAs, dispatch and acceptance order, check commands with outcomes, and independent review at the verified SHA. Reconcile `artifacts/run.json`, `artifacts/handback.json`, and `artifacts/handback.md` with the local Git refs and check and review receipts. Each standalone handback should link one issue with one outcome. The feature handback should link the spec and all three ticket outcomes. Run the unit suite and offline SOP checks above and record their results with the live evidence.

### Slice 5 handoff

Use the [Slice 5 evaluation runbook](github-afk-slice-5-evaluation.md) to repeat the copied-install checks and record live acceptance evidence.

Use the verified bug, refactor, and feature cases as the live regression baseline. Preserve checkout-local approval, read-only import, and offline dispatch from the approved snapshot as credential selection changes. [Verified baseline and follow-up discussion](github-afk-slice-4-evaluation.md#slice-5-handoff)

1. **Resolve the credential for the source repository.** Key the user-local preference by normalized GitHub hostname and `owner/repo` from the issue URL or configured publication target. Record the login, method and non-secret credential reference outside the checkout. This distinguishes a user's repo-limited token from their CLI login. Reuse the selection across clones. With one usable credential, show it and proceed. When a choice is needed, offer saved CLI logins and named token connections, plus the guided setup above. Let the developer reuse a connection for another repo, change the preference or select a different connection for one operation. Direct calls can specify a connection and return an actionable setup error without prompting.
2. **Use the chosen credential for one operation.** For CLI login, retrieve the credential privately with `gh auth token --hostname github.com --user LOGIN`. For a personal access token, offer private terminal entry and store remembered tokens in the OS credential store. Support session-only use when secure storage is unavailable. Pass the chosen credential as `GH_TOKEN` only to the GitHub subprocesses performing the operation. Also accept an explicitly supplied `GH_TOKEN` or `GITHUB_TOKEN` for unattended use without a saved CLI login. Verify the identity before the first repository request. If an inherited token is invalid or conflicts with the selected connection, identify its source, guide the developer through correcting it, and retry the original task with their choice. For insufficient access, name the repo and required permission. An import must never fall back from a restricted token to a broader login. [Named-account credentials](https://cli.github.com/manual/gh_auth_token) · [GitHub CLI environment precedence](https://cli.github.com/manual/gh_help_environment)
3. **Connect the installed entry points.** Show the repository and login before the first tracker operation. Use the same account for every page and retry of a capture and for each authorized publication through `to-spec` and `to-tickets`, including labels and relationships. Keep the upstream skills as authors and retain their publication approval. The importer stays read-only. Handle credentials in a local helper so the model, logs, plan, snapshots, handback and workers never receive token values. Local Markdown runs and recovery from approved snapshots continue offline. [AFK importer](../skills/software-os/scripts/afk_github.py) · [Installed planning procedure](../skills/software-os/references/discovery.md#feature-planning)
4. **Verify from a copied install.** Give both test logins access to both repos. Overlap two imports, check the login on every request, and confirm the same CLI account is active before and after. Use a fork checkout with a different source issue URL to exercise the mapping key. Verify first use, reuse from another clone, changing a preference, a matching read-only environment token, a conflicting or expired credential, and denied access. Exercise authorized spec and ticket publication and verify the resulting authors and target repository. Use distinct fake tokens to check output, retained files and worker environments for leaks. Run the unit suite and offline SOP checks listed above.

   Exercise both onboarding routes starting with no saved connection. Follow only the instructions from the installed entry through browser consent or private token entry, access verification and resumption of the issue request. Cover one account with one and then two repositories, two accounts sharing one repository, and two accounts across two repositories with a CLI login and a token active concurrently. Verify that a read-only token for an account with a broader saved CLI login can import and that attempted publication with that token makes no tracker change.

**Approved scope.** Give a standalone code-change ticket a direct path to AFK. Use the spec-and-tickets route when shared requirements or dependencies span several tickets. Both routes show the selected work, verification and starting commit before launch.
