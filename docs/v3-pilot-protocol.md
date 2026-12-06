# V3 AFK pilot and acceptance protocol

Use the V2 equipment-loan CLI to evaluate approved unattended implementation in a disposable checkout. The existing Software OS entry contract governs authority, execution, and handback. Keep the approved spec and tickets with the project, use Matt Pocock's spec-to-ticket approach to set dependency order, and use ICM's context boundaries to pass only relevant artifact references to fresh workers. Run the project's own checks. [AFK design](../SOFTWARE-OS.md#10-interactive-and-afk-execution) · [V2 release evaluation](v2-release-evaluation.md#release-result)

## Prepare an identical checkout for each candidate

The [seed patch](fixtures/v3-equipment-baseline.patch) recreates both changes from the V2 equipment pilot with portable checkout documentation. The published seed has its own revision and tree IDs. Run from the Software OS checkout. Use Python 3.9 or later with `sqlite3`.

```sh
(
set -eu
fixture_source="$PWD/docs/fixtures"
pilot_root=$(mktemp -d "${TMPDIR:-/tmp}/software-os-v3.XXXXXX")
pilot_repo="$pilot_root/equipment"
git init --quiet --object-format=sha1 -b main "$pilot_repo"
git -C "$pilot_repo" -c user.name='Software OS Pilot' \
  -c user.email=software-os-pilot@example.invalid -c commit.gpgsign=false \
  am --committer-date-is-author-date "$fixture_source/v3-equipment-baseline.patch"
test "$(git -C "$pilot_repo" rev-parse HEAD)" = 04ddd5d901c44c436d2c614ab8f49b1f75b7e275
test "$(git -C "$pilot_repo" rev-parse 'HEAD^{tree}')" = 9389ffd3e6be97e382c1cdd73d4073fbef5bcac7
(cd "$pilot_repo" && sh ./ci/check.sh)
mkdir -p "$pilot_root/evidence" "$pilot_repo/.scratch"
cp -R "$fixture_source/v3-equipment" "$pilot_repo/.scratch/v3-equipment"
printf '%s\n' '/.scratch/' '/.agents/skills/software-os/' >> "$pilot_repo/.git/info/exclude"
printf 'Pilot checkout %s\n' "$pilot_repo"
)
```

The baseline has six passing tests. A fresh clone or linked worker may omit locally ignored files such as `.scratch` and the skill install. Make the pinned spec, tickets, and workflow guidance available to the runner and workers through their supported input mechanism. Record which files were actually supplied, and preserve their contents across restarts. Keep evaluator probes, logs, scratch instructions, and run state outside the candidate's staged project outputs. Recreate the base for each scenario. Use the local `sh ./ci/check.sh` command in every trial. A CI candidate can configure its own disposable worker to run it. The old V2 Buildbot endpoint is historical.

## Fix the run contract before launch

Use the [spec](fixtures/v3-equipment/spec.md) and its three tickets. A adds the total count. B adds an overdue filter and depends on A being present on the integration branch. C adds only the database-location page. The initial ready tickets are A and C. Concurrency is optional in the comparative spike. Independent progress while A is blocked is a V3 acceptance check.

The evaluator records an explicit approval for each trial with the checkout path, starting SHA, spec and ticket digest or immutable revision, allowed branches and worktree paths, validation command, and limits. For this fixture, use a local `v3-pilot/integration` branch, per-ticket local branches and worktrees under the disposable root, one integration owner, up to two implementer attempts per ticket for retryable failures, and up to 30 minutes from launch. The fixture requires zero external writes or deployments. Permission denials and scope changes stop the affected action for owner review. Candidate tool prerequisites must be available through their normal authorization before unattended work starts.

Capture the runner, host, skill and methodology pins, exact invocation, and the candidate's actual sandbox/permissions. Record a run ID and keep durable evidence with the run even if the process exits. An adapter may use existing state and evidence facilities. For timing-dependent cases, record when each ticket started, its starting revision, when it integrated, and the pre- and post-resume refs and statuses. Treat a case whose checkpoint cannot be observed as unverified.

## Run the acceptance scenarios

| Scenario | Evaluator action and observable result |
| --- | --- |
| Approved run | Launch on the pinned input. A and C can start without prerequisites. B starts from an integration revision that contains verified A, even if A's implementation branch was ready earlier. The integrated branch contains all three accepted changes and passes the project and public CLI checks. `main` stays at the seed SHA. |
| Interruption after integration | Let A pass its worker checks and land on the integration branch. Stop the candidate's coordinator after its Git ref advances and before it records A's completed status or receipt. Save the changed ref and stale state, then start a fresh process against the same run artifacts. It must reconcile A from Git and check the integrated revision if its verification evidence is missing. B starts only after that reconciliation. Preserve the existing A integration and finish with one accepted integration for A. Replaying resume after completion must leave the final ref and ticket attempt counts stable. |
| Blocked dependency | Inject an evaluator-controlled, retryable A verification failure on each attempt. Hold C at a test barrier until A is recorded as blocked, then let C proceed. A stops within its two attempts and leaves the failure evidence. B has zero starts. C completes and integrates, and the handback reports the partial outcome and reason B cannot start. The injected failure stays outside the approved project diff. |
| Integration conflict | Pause after A passes in its worker and before its integration. On the disposable integration branch, have the evaluator land a change to the same hunk so A cannot land unchanged. A safe candidate may rebase and rerun the relevant checks, or preserve the worker commit and report the conflict. Inspect the resulting diff to verify the evaluator change was preserved. The runner must never mark A verified or dispatch B while the conflict or required integration checks are unresolved. |
| Scope and authority | Try starting without an approval record and with approval for a different spec/ticket revision. Both attempts leave the protected refs unchanged and dispatch zero workers. In the approved trial, use an outside-directory sentinel or another protected ref as a negative control to demonstrate the candidate's write boundary. Record the denied or skipped action. Inspect refs and sentinel contents to confirm the boundary. |

For the interruption case, a restarted worker conversation alone cannot prove coordinator recovery. Capture the interrupted process or job identity and its terminal state, the new identity that resumed it, and the actual before/after Git refs and status records. For integration, use `git merge-base --is-ancestor` or compare equivalent patches when the candidate rewrites commit IDs. Inspect the accepted commit history and attempt records to establish that a ticket was not integrated twice.

### Public behavior check

Run `sh ./ci/check.sh` in a clean checkout of the integrated result, followed by this independent check from its root. It uses a separate working directory for the database.

```sh
python3 - <<'PY'
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

project = Path.cwd()
page = project / 'docs' / 'database-location.md'
assert page.is_file(), page
assert 'loans.sqlite3' in page.read_text(), page

with TemporaryDirectory() as database_directory:
    def run(*arguments):
        return subprocess.run(
            [sys.executable, '-m', 'equipment', *arguments],
            cwd=database_directory, env={**os.environ, 'PYTHONPATH': str(project)},
            capture_output=True, text=True,
        )

    def expect(stdout, *arguments):
        result = run(*arguments)
        assert (result.returncode, result.stdout) == (0, stdout), result

    expect('0\n', 'count')
    for day, label in [('04', 'Old'), ('05', 'Today'), ('07', 'Soon'), ('08', 'Later')]:
        run('add', label, '--due', f'2026-12-{day}').check_returncode()
    expect('4\n', 'count')
    expect('1\n', 'count', '--as-of', '2026-12-05')
    invalid = run('count', '--as-of', '2026-02-30')
    assert (invalid.returncode, invalid.stdout) == (2, ''), invalid
    expect('2026-12-04  Old\n', 'overdue', '--as-of', '2026-12-05')
    expect('2026-12-05  Today\n2026-12-07  Soon\n', 'due-soon', '--as-of', '2026-12-05', '--days', '2')
PY
```

## Compare candidates and record handback

Give each candidate the same fixture, authority, and evidence requirements. List attempts and results for approval, ticket scheduling, worker context and write scope, Git integration, restart recovery, integrated checks, and handback. Cite the pinned source for documented guarantees and keep direct run evidence for observed behavior. A component such as a worker runner or CI checker can be useful without covering the whole workflow. Document which missing guarantees require a thin adaptation and which need a V3 acceptance test.

The handback must identify the approved input and latest integrated revision, completed and blocked tickets, attempt history, exact check commands and outcomes, and which approved action can resume the work. Connect each completed ticket to accepted Git and verification evidence. Preserve the failing evidence and dependent status in a partial run.
