# Live GitHub AFK evaluation

This report describes the original evaluation builds. Test accounts and trackers are labeled consistently for publication.

Slice 4 passed all three live cases and both offline gates. [Live results](#live-results) · [Slice 4 acceptance](github-afk-implementation-plan.md#slice-4-handoff) · [Slice 3 installed-workflow replay](github-afk-slice-3-evaluation.md)

## Confirm the tracker inputs

Get the owner's designation of one GitHub.com test repository, the standalone bug and refactor URLs, the feature spec URL, three selected child numbers, the mapped ready label, and the relationship mode. Use open, ready work items and verify the case scope before preparing a run. The bug excludes due-today loans from the overdue report. The refactor shares the loan row projection and ordering in the two reports while preserving their different date filters. The feature uses the equipment spec and three-ticket split. Finish any authorized fixture setup before collecting the first tracker record. [Recorded bug and feature issues](../tests/fixtures/afk_github/github_responses.json) · [Equipment feature and tickets](fixtures/upstream-equipment/README.md)

Use the installed connection procedure to verify the selected GitHub login and Issues read access. Use the same connection for the before capture, import, and after capture. The run also needs a signed-in native Codex CLI and a host that can enforce the installed worker and reviewer sandboxes. [GitHub connections](../skills/software-os/references/github.md) · [Installed GitHub import and approval procedure](../skills/software-os/references/afk.md#import-github-issues)

## Prepare the three cases

Use Bash from the Software OS checkout containing the evaluator scripts. Run the setup once, then run the per-case commands below for each of `bug`, `refactor`, and `feature` in the same shell. Keep the evaluation directory and local checkouts at their original paths for recovery. Install the skill from a clean checkout of the revision under test. If the evaluator scripts are under development, set `AFK_INSTALL_SOURCE` to a separate clean checkout that includes the GitHub connection helper. To reproduce the original Slice 4 release, use the evaluator and runbook from that revision. Record the install source revision, installed skill digest, and SHA-256 of the evaluator scripts used.

```bash
set -eu
umask 077
evaluator_root=$(pwd -P)
source_root=$(cd "${AFK_INSTALL_SOURCE:-$evaluator_root}" && pwd -P)
evidence_root=$(mktemp -d "${TMPDIR:-/tmp}/software-os-github-afk.XXXXXX")
evidence_root=$(cd "$evidence_root" && pwd -P)
git -C "$source_root" rev-parse HEAD > "$evidence_root/software-os-revision.txt"
git -C "$source_root" status --porcelain > "$evidence_root/software-os-status.txt"
test ! -s "$evidence_root/software-os-status.txt"
gh --version > "$evidence_root/gh-version.txt"
codex --version > "$evidence_root/codex-version.txt"
tracker="$evaluator_root/scripts/evaluate_github_tracker.py"
equipment="$evaluator_root/scripts/check_github_afk_equipment.py"
shasum -a 256 "$tracker" "$equipment" > "$evidence_root/evaluators.sha256"
```

Set `case_name`, `ready_label`, and the relevant URL variables from the agreed inputs. Set `total_number`, `overdue_number`, and `documentation_number` to the corresponding feature ticket numbers. Replace the empty `mode` array with `mode=(--text-backed)` for an explicitly text-backed project. Use the `connection` array to pass a chosen reference, for example `connection=(--connection cli:LOGIN)`, and any agreed `--ignore-environment` flag.

```bash
mode=()
authority=()
connection=()
case "$case_name" in
    bug) selection=(--issue "$bug_url") ;;
    refactor) selection=(--issue "$refactor_url") ;;
    feature)
        selection=(--spec "$spec_url" --ticket "$total_number"
                   --ticket "$overdue_number" --ticket "$documentation_number")
        ;;
    *) exit 2 ;;
esac
case_dir="$evidence_root/$case_name"
checkout="$case_dir/equipment"
plan="$case_dir/plan.json"
run_dir="$case_dir/run"
integration_ref="refs/heads/afk/$case_name/integration"
ticket_prefix="refs/heads/afk/$case_name/tickets"
mkdir "$case_dir"

python3 "$equipment" setup --case "$case_name" --checkout "$checkout" > "$case_dir/setup.json"
base_sha=$(git -C "$checkout" rev-parse refs/heads/main)
skill_dir=$(python3 -B - "$source_root" "$checkout" 2> "$case_dir/install.txt" <<'PY'
from pathlib import Path
import sys

source, checkout = map(Path, sys.argv[1:])
sys.path.insert(0, str(source / "scripts"))
from evaluate_sop import install
from install_codex import tree_digest

print(install(source, checkout), end="", file=sys.stderr)
try:
    from evaluate_sop import installed_release
except ImportError:
    skill_dir = checkout / ".agents/skills/software-os"
else:
    skill_dir = installed_release(checkout).skill_dir
print("Installed Software OS tree SHA-256:", tree_digest(skill_dir, ignore_cache=True), file=sys.stderr)
print(skill_dir)
PY
)
afk="$skill_dir/scripts/afk.py"

python3 "$tracker" capture --skill-dir "$skill_dir" --output "$case_dir/before" \
    "${selection[@]}" "${mode[@]}" "${connection[@]}"
python3 "$tracker" import --skill-dir "$skill_dir" --log "$case_dir/import-requests.jsonl" -- \
    --checkout "$checkout" --ready-label "$ready_label" "${selection[@]}" "${mode[@]}" \
    "${connection[@]}" "${authority[@]}" > "$case_dir/import.json"
```

If the importer needs an authority decision, resolve it with the owner. Pass any chosen `--brief-url` and agreed verbatim `--criterion NUMBER:TEXT` arguments through `authority`. If setup or edits change tracker state, take a new baseline and keep failed or superseded attempts outside the accepted case evidence. Use fresh evidence paths for a new capture or import.

Draft the run using the imported paths. This example sets Sol with medium effort as the disposable checkout's default and proposes two attempts per ticket and a 30-minute runtime. The default also lets earlier releases use the same draft shape.

```bash
mkdir -p "$checkout/.software-os"
printf '%s\n' '{"afk":{"model":"gpt-6.2-sol","reasoning_effort":"medium"}}' \
    > "$checkout/.software-os/config.json"
python3 - "$case_dir/import.json" "$base_sha" "$integration_ref" "$ticket_prefix" \
    "$run_dir" > "$plan" <<'PY'
import json
from pathlib import Path
import sys

source, base, integration, tickets, run = sys.argv[1:]
imported = json.loads(Path(source).read_text())
print(json.dumps({
    **{key: imported[key] for key in ("checkout", "spec", "tickets")},
    "base_ref": "refs/heads/main",
    "base_sha": base,
    "checks": [["sh", "./ci/check.sh"]],
    "integration_ref": integration,
    "ticket_ref_prefix": tickets,
    "run_dir": run,
    "limits": {"attempts_per_ticket": 2, "runtime_seconds": 1800},
}, indent=2))
PY
python3 "$afk" prepare --checkout "$checkout" --plan "$plan" > "$case_dir/prepared.json"
```

Present the complete definition and proposed digest with the source repository and target checkout, scope and ticket links, authority links and criteria, blocker graph and any completed-blocker assumptions, base, checks, and local destinations and limits. For schema 3, show the resolved model, effort, and source. Require an explicit owner reply approving the exact digest and authorizing launch for that case. Retain the reply with the evidence and set `owner_approved_digest` from that reply. Obtain approval again if the proposal changes. [Exact digest approval](../skills/software-os/references/afk.md#obtain-and-verify-approval)

## Launch and capture the handback

Run preflight and launch only after owner approval. Use the installed worker and reviewer sandboxes with command-network access disabled. Remove GitHub token variables from the launch environment and use a failing GitHub CLI shim during launch. Keep the real CLI on the capture shell's original path.

```bash
git -C "$checkout" show-ref > "$case_dir/refs-before.txt"
python3 "$afk" preflight --checkout "$checkout" --plan "$plan" \
    --approval "$owner_approved_digest" > "$case_dir/preflight.json"
mkdir "$case_dir/offline-bin"
cat > "$case_dir/offline-bin/gh" <<'SH'
#!/bin/sh
printf '%s\n' 'Unexpected GitHub CLI invocation during AFK launch' >&2
exit 1
SH
chmod +x "$case_dir/offline-bin/gh"
launch_status=0
env -u GH_TOKEN -u GITHUB_TOKEN -u GH_ENTERPRISE_TOKEN -u GITHUB_ENTERPRISE_TOKEN \
    PATH="$case_dir/offline-bin:$PATH" \
    python3 "$afk" launch --checkout "$checkout" --plan "$plan" \
    --approval "$owner_approved_digest" > "$case_dir/launch.json" 2> "$case_dir/launch.stderr" \
    || launch_status=$?
printf '%s\n' "$launch_status" > "$case_dir/launch-exit.txt"
git -C "$checkout" show-ref > "$case_dir/refs-after.txt"
```

After handback, recapture the same tracker scope and retain its comparison. The evaluator records canonical tracker data in `tracker.json` and preserves response pages in `responses.json` after removing GitHub's transient `temp_clone_token`. The import request log records the repository reads. Pass it to check that every logged request uses an allowed GET endpoint and that both captures contain that endpoint's response. This includes prerequisite issues and paginated comments. Investigate any nonempty tracker diff. If launch is interrupted, retain its partial evidence and use the documented recovery with the same plan, approved snapshots, and approved digest. Retake the after record at the resulting handback and retain any earlier capture.

```bash
python3 "$tracker" recapture --skill-dir "$skill_dir" --before "$case_dir/before" \
    --output "$case_dir/after" "${connection[@]}"
python3 "$tracker" compare --before "$case_dir/before" --after "$case_dir/after" \
    --diff "$case_dir/tracker.diff" --import-log "$case_dir/import-requests.jsonl"
```

## Verify the integration

A successful case has exit zero from launch or recovery with the same approved digest, followed by a verified handback. Resolve the integration SHA from the local ref. Run the independent case check, which derives results from disposable checkouts of the recorded revisions.

```bash
verified_sha=$(git -C "$checkout" rev-parse "$integration_ref")
verification_args=()
if [[ "$case_name" == feature ]]; then
    verification_args=(--journal "$run_dir/artifacts/run.json" --total "$total_number"
                       --overdue "$overdue_number" --documentation "$documentation_number")
fi
python3 "$equipment" verify --case "$case_name" --checkout "$checkout" \
    --base "$base_sha" --verified "$verified_sha" "${verification_args[@]}" \
    > "$case_dir/equipment-checks.json"
test "$(git -C "$checkout" rev-parse refs/heads/main)" = "$base_sha"
```

| Case | Evidence to record |
| --- | --- |
| Standalone bug | The named due-today regression fails on the seeded base and passes at the verified integration SHA. The base output includes the due-today loan. The fixed output retains older loans and their original format. The fixed project suite passes. |
| Standalone refactor | The project suite passes on both revisions. Exit codes and output match for empty reports, date boundaries, and same-date loans in recording order. Cite the shared query call path and both distinct bound predicates in the verified diff. |
| Three-ticket feature | The approved graph has total count and documentation ready, with overdue count depending only on total count. The first overdue-count dispatch begins from a revision containing the accepted total-count commit. The clean final checkout passes the project suite and independent CLI acceptance. |

For every case, reconcile `prepared.json`, `preflight.json`, the journal, and both handbacks against the owner approval and local refs. Record:

- The source repository and issue IDs and URLs, acceptance links, and imported paths from `import.json`. Keep the approved snapshot bytes alongside the retained execution bundle.
- The exact definition, digest, run ID, base and integration SHAs, each dispatch's starting SHA and time, and acceptance order from the journal and commit ancestry.
- The accepted commit for each ticket and the candidate, integration, and clean final check commands, revisions, and outcomes from the artifacts.
- The final review revision, separate reviewer session, patch inspection, verdict and blockers from the review receipt. Match the patch hash and confirm the reviewed SHA equals the local integration ref and both `integration_sha` and `last_verified_sha` in `handback.json`.
- One issue link and one outcome in each standalone Markdown handback. Match the feature spec link and all three ticket links and outcomes to the JSON handback and approved snapshots. Match any Agent Brief link to its approved authority URL.
- The before and after records, tracker diff, import request log, and original run artifacts. Keep the local branches and leave the tracker state as recorded before import.

## Run the offline gates

Run both from the Software OS source checkout. Retain command output and exit statuses with the live evidence.

```bash
unit_status=0
python3 -m unittest discover -s tests > "$evidence_root/unit.log" 2>&1 || unit_status=$?
printf '%s\n' "$unit_status" > "$evidence_root/unit-exit.txt"
sop_status=0
python3 scripts/evaluate_sop.py check > "$evidence_root/sop-check.log" 2>&1 || sop_status=$?
printf '%s\n' "$sop_status" > "$evidence_root/sop-check-exit.txt"
test "$unit_status" = 0 && test "$sop_status" = 0
```

## Live results

The evaluation used a designated test account and private equipment tracker, native GitHub relationships, and the `ready-for-agent` label. Each case started from a clean copied installation of Software OS at `815ee77164babecc99db573da632dc9196da8378`, with installed tree SHA-256 `43ce6f3cf7c295db3dc98f3f303d9a6376f82f23cdf7010bea57610a41f6e09f`. The host ran Codex CLI `0.174.0` and GitHub CLI `2.106.1`.

| Case | GitHub source and acceptance | Run ID | Approved SHA-256 | Base SHA | Verified integration SHA |
| --- | --- | --- | --- | --- | --- |
| Bug | Issue #1 | `db7974595b43424ebcadd5bc6dde4ea7` | `e59e249d747bdff2ad9c1873406ec21eee1c106c21a0752f6883c2b0de55f8e7` | `f08462e6648f8f3ba2c0816617c74cf39e9143c4` | `ba948d8c34a6da1315b95984511dfcbd6e02e5af` |
| Refactor | Issue #2 | `63fee40f9f7b43db8ba3e79e5b55edd1` | `04ad2d536a91b170676bfc42369e98ca8ed2af925f596d9bee58e325beeff237` | `90b4238c237b971315934c2086d94df4eee89f14` | `50926be2f7bc5853d33f98b05d916d9bfdce49e6` |
| Feature | Spec #3, and tickets #4, #5, and #6 | `303205e9988a4302a6ab771a2f6c49eb` | `14796b7467ad0d9bbc38b4f1d69ba7b9c3e23b3fe66055ff63abcc74239db6de` | `90b4238c237b971315934c2086d94df4eee89f14` | `e44e7510ba271f0f92cf23775e2610079cf23684` |

All five tickets verified in one implementation attempt each. The candidate and integration checks used `/bin/sh ./ci/check.sh` and exited zero. Those checks ran six tests for #1, seven for #2, eight for #4, and ten each for #5 and #6. Fresh final checkouts passed the same command at the verified SHAs, with six, seven, and ten tests for the bug, refactor, and feature cases respectively. A separate reviewer for each case inspected its exact patch and returned `passed` with an empty blocker list. All three checkouts kept `main` at their base SHAs. The standalone handbacks link one issue and outcome each. The feature handback links the spec and all three ticket outcomes.

- **Bug.** `python3 -m unittest discover -s tests -k test_due_today_and_future_loans_are_excluded` exited 1 on the seeded base and 0 on the verified SHA. At `--as-of 2026-12-05`, the base listed `2026-12-05  Due today` as overdue. The fix excluded that loan and retained `2026-12-04  Older` in the original output format.
- **Refactor.** The stock and verified revisions both passed `sh ./ci/check.sh`. Independent CLI checks matched exact output and exit codes for empty reports, both date boundaries, and loans with the same due date in recording order. Both commands call `report_loans`, which shares `SELECT due_date, equipment_label` and `ORDER BY due_date, id`. The calls retain `due_date < ?` and `due_date BETWEEN ? AND ?` with bound date values.
- **Feature.** The approved graph had #4 and #6 ready, with #5 blocked by #4. Dispatch and acceptance both ran in order #4 (`1eb7c5e1d147d0987f047462a0f68147983740cf`), #5 (`d9aaa51c881d9cf3ccda95e96275873fdc67c536`), and #6 (`e44e7510ba271f0f92cf23775e2610079cf23684`). The journal records #5 starting at #4's accepted commit after #4 passed integrated checks. Twelve independent CLI invocations in a clean checkout exercised counting, date filtering, invalid-date handling, and the existing report commands. The database location page and its README link also passed verification.

The GitHub comparisons covered all 42 logged `gh api --hostname github.com --method GET` requests across the three imports, eight each for the standalone cases and 26 for the feature. Both captures contained the responses for every logged endpoint. All three canonical tracker diffs were empty, and the launch shims recorded zero calls to `gh` during local execution.

### Recovery observed

Preflight exited zero for all three approved definitions. The initial launches exited 1 before dispatch because the outer sandbox denied the native worker sandbox probe. Each run resumed with its original run ID and approved digest in a host context that permitted the runner to establish its worker and reviewer sandboxes. The refactor needed a second resume after the first reviewer encountered a macOS `xcrun` cache-write denial from the Git launcher. The second resume used the same Apple Git version through the direct Xcode binary, kept the review sandbox in place, and reran final verification at the same integrated SHA. All three final resumes exited zero.

### Offline gates and retained evidence

`python3 -m unittest discover -s tests` passed all 121 tests. `python3 scripts/evaluate_sop.py check` exited zero and reported the expected fixture graph, with filtered count depending on total count and database documentation ready independently. The offline logs identify Python `3.9.6`.

The development archive retains the original evaluation records.

## Slice 5 handoff

Use the three verified cases as the live regression baseline for guided authentication and repository-specific credential selection. Preserve read-only import, approval bound to the captured bytes, and offline execution from the approved snapshot when adding account selection. [Slice 5 implementation plan](github-afk-implementation-plan.md#slice-5-handoff)

### Follow-up discussion

- Explore notifying the developer and asking for steering as a run approaches its attempt or runtime limits. Include useful progress and recovery context in the notification, especially for longer refactors.
- Explore explicit AFK worker and reviewer model and reasoning effort settings that can be chosen independently of the initiating chat. Decide how those settings should appear in the approval and run record.
