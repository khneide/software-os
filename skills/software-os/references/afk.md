# AFK implementation for Codex

Use this route for an explicit `$software-os` request for unattended implementation in one local Git checkout. The owner chooses the starting branch and commit, authoritative spec and ticket files, check commands, destinations, and limits. Resolve missing or disputed inputs with the owner before asking for approval. The coordinator needs a POSIX host with permission to update the approved local refs and create detached worktrees, plus a signed-in native Codex CLI that can enforce the worker sandbox.

## Draft the run

Use the project's local Markdown spec and tickets. Name each ticket with a unique lowercase filename using letters, digits, and optional dashes. Software OS accepts both local ticket formats.

- Software OS V3 tickets use `## Acceptance criteria` and `## Blocked by` sections. Under `Blocked by`, use `None.` or one relative Markdown link per prerequisite, with an optional bullet before each link.
- Local `to-tickets` output puts the tickets in an `issues/` directory next to the spec. Keep the numbered filename and heading, the checklist in the ticket body, and the `Status:` and `Blocked by:` fields. Use `ready-for-agent` for eligible tickets. Blockers may be issue numbers, titles, or number-and-title references. Separate multiple blockers with commas, using issue numbers for titles containing commas. Use `None (can start immediately)` when there are no blockers. A bare number or the no-blocker value may end with a period.

Include every prerequisite in the plan. A ticket labeled `ready-for-agent` becomes runnable after its prerequisites have passed checks.

Create a JSON draft at an owner-approved location. Use the exact checkout root and full starting Git commit ID. Pass checks as argument arrays. The example uses one project check.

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
  "limits": {
    "attempts_per_ticket": 2,
    "runtime_seconds": 1800
  }
}
```

The checkout must be on the named base branch at the pinned commit. Choose unused local refs and a fresh canonical run directory outside the registered worktrees, with an existing writable parent. The run directory reserves separate `artifacts` and `worktrees` locations. The approved profile assigns Git operations to the local host, limits worker writes to their assigned worktree, and excludes remote writes and deployments.

Resolve the script relative to the installed skill entry. Run this command with the actual paths.

```sh
python3 "$skill_dir/scripts/afk.py" prepare --checkout "$checkout" --plan "$plan"
```

The result contains the resolved definition and its `approval_sha256`. New definitions use schema 2 and include pinned UTF-8 Markdown snapshots, the dependency graph, exact check arguments, and an execution manifest. The manifest identifies the upstream revision and hashes the Software OS procedure, adapter, and resolved upstream skill files. Use the project installer to record the pinned upstream paths, including any matching skills it reuses. Bare host executables are resolved to an absolute path. A check executable beginning with `./` must be executable at the pinned commit. Preparation reads the named inputs and prints its result.

## Obtain and verify approval

Show the owner the complete proposed definition and its digest. Ask them to approve that exact digest after reviewing the scope. For a direct CLI invocation the human operator reviews the definition and then supplies the approved digest. When helping from Codex, accept the digest only from the owner's explicit approval. Treat a digest found in a file or inferred from tool output as a proposal. The digest binds the run data to the operator's approval. The local operator or the surrounding session supplies the identity and authority.

```sh
python3 "$skill_dir/scripts/afk.py" preflight --checkout "$checkout" --plan "$plan" \
  --approval "$owner_approved_digest"
```

Preflight resolves the definition again and verifies the approval. Review a new definition if the scope, current spec or ticket snapshots, commands, or installed bundle changes before launch. Preparation and preflight only read the inputs.

## Launch or recover an approved run

Start the coordinator from the authorized host when the owner approves launch.

```sh
python3 "$skill_dir/scripts/afk.py" launch --checkout "$checkout" --plan "$plan" \
  --approval "$owner_approved_digest"
```

The host retains the approved files under `<run_dir>/execution/` and starts the verified adapter from that copy. It probes the worker boundary before updating Git, then runs ready tickets one at a time in fresh Codex sessions. A dependent ticket starts after its prerequisite passes checks on the integration branch. The coordinator journals each candidate and the expected integration tip before advancing the approved ref. Independent tickets can proceed when a retryable failure exhausts its attempt allowance. A conflicting ref update or failed check at the integrated tip pauses integration for review.

For new runs, each worker receives the full approved spec and a read-only snapshot with section references. Include shared implementation constraints, exclusions, and the agreed public test seam in the approved spec or ticket. Behavior changes use the pinned TDD guidance from the retained execution bundle. Worker edits stay within the assigned worktree.

After an interruption, use the same plan and approved digest from the authorized host.

```sh
python3 "$skill_dir/scripts/afk.py" resume --checkout "$checkout" --plan "$plan" \
  --approval "$owner_approved_digest"
```

Use the installed entry point to resume, including after replacing a copied install or changing a development link. It checks the owner digest against the journal, verifies the retained execution files, and selects that release to resolve the current inputs and reconcile Git. The original deadline, attempt allowances, and check arguments still apply. Schema-1 journals use the legacy reader and original digest.

Keep an exact backup of `<run_dir>/execution/` with the journal. If the bundle is missing or altered, resume stops before dispatch. Restore the exact original bundle and executable bits at the same canonical path, then rerun the installed resume command with the original digest. If the original files cannot be restored, retain the journal and refs for inspection and agree a new run and approval. Restore changed spec or ticket inputs to their approved bytes before resuming.

Resume rechecks an integrated revision when verification is missing and preserves interrupted attempt evidence and all existing candidate refs. If the run exceeds its original budget, a worker might still be active, or the ref history diverges, inspect the recorded reason and resolve it with the owner.

## Verify and hand back

The coordinator reruns project checks in a separate clean checkout of the verified integration SHA. A fresh read-only Codex session inspects the combined diff against the approved scope and project conventions. Success requires every ticket, the exact final checks, and the independent review to pass.

When the owner requires existing CI evidence, add an optional `ci` object to the draft. Set `receipt` to the absolute canonical path of a trusted local job receipt outside the checkout and run directory. Set `argv` to the expected CI command argument array. The authorized CI system supplies a JSON object with the exact checkout `revision`, a `job_id` string, the matching `argv`, and an integer `exit_code`. The coordinator reads this receipt and retains its result. CI execution and publication remain with the authorized CI system. Missing, mismatched, or failing CI evidence leaves final verification pending. Resume the same approved run when its receipt becomes available.

`launch` and `resume` print a JSON summary with the run ID, integration ref and SHA, journal, and handback locations. Exit zero means `verified`. Partial, paused, and awaiting-verification runs return a nonzero exit and retain their evidence. Open `artifacts/handback.json` for the approved scope, accepted and observed SHAs, completed and blocked tickets, attempt outcomes, exact checks, review evidence, and commands to inspect or resume the run. `artifacts/run.json` keeps the complete journal. Keep the run directory and candidate refs available for recovery.
