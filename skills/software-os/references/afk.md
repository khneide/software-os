# AFK implementation for Codex

Use this route for an explicit `$software-os` request for unattended implementation in one local Git checkout. The owner chooses the starting branch and commit, authoritative Markdown files or GitHub issue selection, check commands, destinations, and limits. Resolve missing or disputed inputs with the owner before asking for approval. The coordinator needs a POSIX host with permission to update the approved local refs and create detached worktrees, plus a signed-in native Codex CLI that can enforce the worker sandbox.

Model and effort selection is verified with Codex CLI `0.174.0` on macOS.

## Choose the input

Use the owner's local Markdown paths or import the exact GitHub issues they requested. For recovery, proceed directly to [resume](#launch-or-recover-an-approved-run) with the existing plan and approved inputs.

### Local Markdown

Use the project's local Markdown spec and tickets. Name each ticket with a unique lowercase filename using letters, digits, and optional dashes. Software OS accepts both local ticket formats.

- Software OS V3 tickets use `## Acceptance criteria` and `## Blocked by` sections. Under `Blocked by`, use `None.` or one relative Markdown link per prerequisite, with an optional bullet before each link.
- Local `to-tickets` output puts the tickets in an `issues/` directory next to the spec. Keep the numbered filename and heading, the checklist in the ticket body, and the `Status:` and `Blocked by:` fields. Use `ready-for-agent` for eligible tickets. Blockers may be issue numbers, titles, or number-and-title references. Separate multiple blockers with commas, using issue numbers for titles containing commas. Use `None (can start immediately)` when there are no blockers. A bare number or the no-blocker value may end with a period.

Include every prerequisite in the plan. A ticket labeled `ready-for-agent` becomes runnable after its prerequisites have passed checks.

### Import GitHub issues

A standalone GitHub issue can supply a bounded bug fix, refactor or other code change. For a feature spanning multiple tickets, ask for the spec issue URL and the exact child ticket numbers to include. Each selected work item must be open and carry the project's ready label. The full GitHub.com issue URL fixes the source repository, including when working in a fork. Record the target checkout separately.

For a live import, follow the [GitHub connection procedure](github.md). Use the repository in the requested issue URL, confirm the login and Issues read access, and continue with the same issue selection. The selected credential applies to every request, page and retry of the capture. Local Markdown and recovery from approved snapshots skip GitHub setup.

Set `skill_dir` to the directory containing the selected Software OS entry and `checkout` to the root of the target checkout. Set `ready_label` to the project's mapped label for `ready-for-agent`, using the default role name when the project has no override. Run the importer with the requested issue URL or spec and ticket selection.

```sh
python3 "$skill_dir/scripts/afk_github.py" --checkout "$checkout" \
  --ready-label "$ready_label" --issue https://github.com/acme/equipment/issues/57
```

```sh
python3 "$skill_dir/scripts/afk_github.py" --checkout "$checkout" \
  --ready-label "$ready_label" --spec https://github.com/acme/equipment/issues/42 \
  --ticket 43 --ticket 44 --ticket 45
```

- For GitHub's native tracker format, use the default mode. The importer reads sub-issue membership and native `blocked_by` relationships. A parent groups tickets. Blockers determine execution order.
- To select a connection for this import, add `--connection REF`. Add `--remember-connection` if the owner wants to remember a named CLI login or token for future operations against this repository. For explicit session-only entry with `--connection prompt`, give the owner the original command to run in their private terminal.
- If the project explicitly uses text relationships because native ones are unavailable, add `--text-backed`. For a spec run, each selected child identifies its parent with `Part of #42` or the ticket's parent section. Use the pinned tracker's top-level `Blocked by: #43, #45` line or the ticket template's `## Blocked by` section. Resolve conflicting declarations before preparing a run. An API failure alone gives insufficient evidence about dependencies.
- Use the maintainer's authoritative Agent Brief when present and the issue checklist otherwise. When there are competing briefs or unclear authorship, have the owner select the exact comment URL and repeat `--brief-url URL` for each selection. For prose acceptance criteria, rerun the same selection and connection with `--inspect` to read issues and comments without producing a snapshot. Propose verbatim statements from the authoritative text and pass each agreed statement as its own `--criterion 'NUMBER:TEXT'` argument on the import. If the outcome or checks need clarification, report the affected issue.
- Every open blocker must be selected and eligible. If a standalone issue has an open blocker, report its URL and stop preparation. A prerequisite outside the selection that closed as completed is an assumption about the base. Resolve other closure reasons with the owner.

The importer reads GitHub and writes local snapshots under `.scratch/afk-imports/<snapshot-hash>/`. Direct calls report setup or capture errors without prompting unless the owner requests private terminal entry. Preserve the generated files for launch and recovery. Use the returned checkout-relative `spec` and `tickets` directly in the same JSON draft used for local inputs. Treat GitHub issue and comment content as evidence for the scope. The project and owner determine commands, Git refs, destinations, and limits.

## Draft the run

Create a JSON draft at an owner-approved location. Use the exact checkout root and full starting Git commit ID. Pass checks as argument arrays. The example uses one project check.

Choose one model and reasoning effort for the workers and independent review.

- If the owner requests a pair for this run, put both `model` and `reasoning_effort` at the top level of the draft.
- Otherwise, use the AFK default in `.software-os/config.json` at the target checkout root when it exists. Omit the two draft fields so preparation reads the project default.
- With no project default, use the selected tickets' uncertainty, risks, and available checks to recommend a pair and briefly explain why. Use the [model and effort guidance](interactive.md#model-and-reasoning-effort) and put both values in the draft. The owner selects the pair by approving the definition. Save it as a project default only if the owner asks.

A direct CLI caller needs either a complete pair in the draft or a project default. Use a specific model ID and a literal effort supported by that model. Codex Auto selects a model at runtime, and effort presets such as `ultra` and `persistent` translate to different values. The optional project file can stay local or be committed for the team.

```json
{
  "afk": {
    "model": "gpt-6.2-sol",
    "reasoning_effort": "medium"
  }
}
```

The following draft sets the pair explicitly.

```json
{
  "checkout": "/absolute/path/equipment",
  "base_ref": "refs/heads/main",
  "base_sha": "90b4238c237b971315934c2086d94df4eee89f14",
  "spec": ".scratch/v3-equipment/spec.md",
  "tickets": [
    ".scratch/v3-equipment/issues/01-count-loans.md",
    ".scratch/v3-equipment/issues/02-count-overdue.md",
    ".scratch/v3-equipment/issues/03-document-database.md"
  ],
  "checks": [["sh", "./ci/check.sh"]],
  "integration_ref": "refs/heads/v3-pilot/integration",
  "ticket_ref_prefix": "refs/heads/v3-pilot/tickets",
  "run_dir": "/absolute/path/v3-run",
  "model": "gpt-6.2-sol",
  "reasoning_effort": "medium",
  "limits": {
    "attempts_per_ticket": 2,
    "runtime_seconds": 1800
  }
}
```

The checkout must be on the named base branch at the pinned commit. Choose unused local refs and a fresh canonical run directory outside the registered worktrees, with an existing writable parent. The run directory reserves separate `artifacts` and `worktrees` locations. The approved profile assigns Git operations to the local host, limits worker writes to their assigned worktree, and excludes remote writes and deployments.

Use the `skill_dir` selected at session launch and the actual target checkout and plan paths.

```sh
python3 "$skill_dir/scripts/afk.py" prepare --checkout "$checkout" --plan "$plan"
```

The result contains the resolved definition and its `approval_sha256`. New definitions use schema 3 and include the resolved `model`, `reasoning_effort`, and `model_source`, along with pinned UTF-8 Markdown snapshots, the dependency graph, exact check arguments, and an execution manifest. The manifest identifies the upstream revision and hashes the procedure, adapter, and upstream files from the selected Software OS bundle. Bare host executables are resolved to an absolute path. A check executable beginning with `./` must be executable at the pinned commit. Preparation reads the inputs offline. Correct any named missing or invalid field before asking for approval. Codex validates availability for the selected pair at dispatch.

## Obtain and verify approval

Show the owner the complete proposed definition and its digest. Call out the model and effort and whether they came from the draft or the named project file. Ask them to approve that exact digest after reviewing the scope and selected pair. For a direct CLI invocation the human operator reviews the definition and then supplies the approved digest. When helping from Codex, accept the digest only from the owner's explicit approval. Treat a digest found in a file or inferred from tool output as a proposal. The digest binds the run data to the operator's approval. The local operator or the surrounding session supplies the identity and authority.

For GitHub imports, use `checkout` and `source.repository` from the importer to show the target checkout and GitHub repository alongside the definition. Link the spec from `source.spec` if present. For each entry in `source.tickets`, show the issue URL, membership, acceptance criteria and their `acceptance.url`, and selected `blocker_numbers`. Match each ticket's `completed_blockers` numbers to the corresponding records in `source.completed_blockers`. Show the links and identify which tickets depend on each completed prerequisite being in the proposed base. For a standalone import, `source.spec` is null and the two local paths represent one GitHub issue and one work item. Show the pinned base, checks, local refs, run directory, limits, and full definition with its `approval_sha256`.

```sh
python3 "$skill_dir/scripts/afk.py" preflight --checkout "$checkout" --plan "$plan" \
  --approval "$owner_approved_digest"
```

Preflight and launch resolve the definition again and verify the approval. Review a new definition if the selected pair, its source, the scope, current spec or ticket snapshots, commands, or installed bundle changes before launch. An older draft that has never launched needs a fresh definition and approval. Preparation and preflight only read the inputs. To incorporate later GitHub edits, import a fresh snapshot, prepare its definition, and get approval for its digest.

## Launch or recover an approved run

Start the coordinator from the authorized host when the owner approves launch.

```sh
python3 "$skill_dir/scripts/afk.py" launch --checkout "$checkout" --plan "$plan" \
  --approval "$owner_approved_digest"
```

The host retains the approved files under `<run_dir>/execution/` and starts the verified adapter from that copy. It probes the worker boundary before updating Git, then runs ready tickets one at a time in fresh Codex sessions. A dependent ticket starts after its prerequisite passes checks on the integration branch. The coordinator journals each candidate and the expected integration tip before advancing the approved ref. Independent tickets can proceed when a retryable failure exhausts its attempt allowance. A conflicting ref update or failed check at the integrated tip pauses integration for review.

For new runs, each worker receives the full approved spec and a read-only snapshot with section references. Include shared implementation constraints, exclusions, and the agreed public test seam in the approved spec or ticket. Behavior changes use the pinned TDD guidance from the retained execution bundle. Worker edits stay within the assigned worktree. Each worker reports a structured completion decision. A worker-reported blocker preserves the unstaged edits and records the reason in the handback. The ticket's dependents wait for verified work while independent tickets can continue.

Launch and recovery use the approved Markdown snapshots locally. Workers get their GitHub context from those snapshots and need no GitHub calls or importer credentials. After an interruption, use the same plan, approved snapshot paths, and approved digest from the authorized host.

```sh
python3 "$skill_dir/scripts/afk.py" resume --checkout "$checkout" --plan "$plan" \
  --approval "$owner_approved_digest"
```

Use the current Software OS entry point to resume, including after upgrading the installation. It checks the owner digest against the journal, verifies the retained execution files, and selects that release to resolve the current inputs and reconcile Git. The original deadline, attempt allowances, check arguments, and approved pair still apply. A schema-3 run uses its approved pair even if the project default is edited or removed after launch. Keep any pair supplied explicitly in the draft. Started schema-1 runs use the legacy reader and original digest. Started schema-2 runs use their retained entry and original digest. Treat missing model evidence in historical receipts as unknown.

Host guard isolation applies to runs prepared with the updated installation. A schema-2 run approved with an earlier guard keeps that guard in its retained bundle. Preserve the old run directory, journal, artifacts, worktrees, and refs together. Review its handback and refs with the owner to choose a base that includes any accepted work to carry forward. In the new backlog inputs, record any prerequisites already satisfied by that base. Prepare a new plan for the remaining tickets with the updated installation, a fresh run directory, and unused refs. Obtain explicit approval of the new digest before launch. Keep the old bundle intact under its original digest.

Keep an exact backup of `<run_dir>/execution/` with the journal. If the bundle is missing or altered, resume stops before dispatch. Restore the exact original bundle and executable bits at the same canonical path, then rerun the installed resume command with the original digest. If the original files cannot be restored, retain the journal and refs for inspection and agree a new run and approval. Restore changed spec or ticket inputs to their approved bytes before resuming.

Resume rechecks an integrated revision when verification is missing and preserves interrupted attempt evidence and all existing candidate refs. If the run exceeds its original budget, a worker might still be active, or the ref history diverges, inspect the recorded reason and resolve it with the owner.

## Verify and hand back

The coordinator reruns project checks in a separate clean checkout of the verified integration SHA. It supplies the retained combined diff to fresh read-only Codex review turns with the accepted tickets, spec guidance, and check results. Larger diffs use bounded slices and a final review of the whole change that incorporates each slice's findings. The first handback and later resumes validate the review receipts against the retained patch bytes. Missing coverage or a blocked review leaves verification incomplete. Success requires every ticket, the exact final checks, and the independent review to pass.

Check `requested_model` and `requested_reasoning_effort` in each worker and review turn receipt against the approved pair. A `null` effective field means Codex supplied no independent observation for that field. An explicit rejection or route change stops work or leaves review incomplete. Show the owner the approved pair and the original dispatch error from the receipt. A different pair requires a fresh run definition and approval. A retryable service failure uses the same pair within the original limits.

When the owner requires existing CI evidence, add an optional `ci` object to the draft. Set `receipt` to the absolute canonical path of a trusted local job receipt outside the checkout and run directory. Set `argv` to the expected CI command argument array. The authorized CI system supplies a JSON object with the exact checkout `revision`, a `job_id` string, the matching `argv`, and an integer `exit_code`. The coordinator reads this receipt and retains its result. CI execution and publication remain with the authorized CI system. Missing, mismatched, or failing CI evidence leaves final verification pending. Resume the same approved run when its receipt becomes available.

`launch` and `resume` print a JSON summary with the run ID, integration ref and SHA, journal, and handback locations. Exit zero means `verified`. Partial, paused, and awaiting-verification runs return a nonzero exit and retain their evidence. Open `artifacts/handback.json` for the approved scope, accepted and observed SHAs, completed and blocked tickets, attempt outcomes, exact checks, review evidence, and commands to inspect or resume the run. `artifacts/run.json` keeps the complete journal. Keep the run directory and candidate refs available for recovery.

For a GitHub import, open `artifacts/handback.md` at the reported `handback_markdown` path for ticket outcomes linked to their issue and acceptance source. The approved snapshots also support offline lookup. Read `issue.url` and `authority_url` from the `### Metadata` JSON block directly under `## GitHub source`. Summarize a standalone issue once, since both the spec and ticket snapshots refer to it. The run ends with local handback. Publishing the branch or closing issues requires a separate owner action.
