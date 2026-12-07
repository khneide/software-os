# Upstream skill upgrades and rollback

The [upstream lock](../vendor/mattpocock-skills.lock.json) names the last verified revision. The [candidate checker](../scripts/check_upstream_pin.py) resolves an upstream commit and compares its Git objects against the lock. It reports the commit and file changes, required skills that moved or disappeared, dependency and license changes, affected procedures, tracker-template diffs, and the checks to run. It packages selected skill directories and their supporting files with their original bytes.

## Propose an update

Run from a Software OS checkout with Python 3.9 or later and Git. Default discovery checks the public upstream default branch and records the exact commit it inspected. An explicit revision in a mirror makes the check repeatable without network access. The proposal leaves the source, existing installations, and project configuration untouched.

```sh
trial="$(mktemp -d)"
python3 -B scripts/check_upstream_pin.py > "$trial/proposal.json"

git clone --bare https://github.com/mattpocock/skills.git "$trial/upstream.git"
python3 -B scripts/check_upstream_pin.py \
  --upstream "$trial/upstream.git" --revision "$candidate_revision" \
  --output "$trial/candidate" > "$trial/candidate.json"
```

Set `candidate_revision` to the full candidate commit from the first report. Exit 1 with a proposal and a nonempty `blockers` list means the package could not be materialized. A Git, filesystem, or input error reports its diagnostic on standard error. The output directory must be new and outside the Software OS source checkout.

Use `--project /path/to/project --tracker local` to compare an established local tracker with the two upstream templates. Select `github` or `gitlab` for those template families. Review `project_delta` and `proposed_template_delta` together. If an upstream template change applies, merge the applicable lines in the project with its owner. Preserve the project's label mapping, tracker policy, domain layout and local edits. Keep that change separate from the pin. The checker and installer leave `docs/agents/` and `AGENTS.md` untouched.

Review changed skill files and their linked resources before running the candidate. The report's reference scan flags changed mentions in packaged Markdown for review. Follow the actual invocation and resource references to decide which edges the package needs. Record a reviewed edge change by passing `--dependency-map` a JSON object whose values are the complete dependency lists for the named skills. A required name that disappeared is a blocker until the consuming Software OS procedures and lock entry points have been migrated and verified together. For changed license bytes, review the license itself and supply the verified SPDX identifier with `--license-id` before materializing the candidate.

File a generic upstream defect with a reproducible example and its pinned revision using upstream's [contribution instructions](https://github.com/mattpocock/skills/blob/f72828b1963140a33111a18bb3c4c64ebac305bc/CONTRIBUTING.md). Keep Software OS routing and import compatibility in its procedure or adapter. Keep project-specific changes with the project.

## Verify and promote

1. Preserve the previous source. Create a disposable Git branch or worktree, replace its vendored skill directory and lock together from `$trial/candidate/vendor`, and review the staged diff. Commit the proposed pair on that branch so evaluation can record its revision. Keep the proposal report with the review. Use the complete candidate directory so upstream file removals are included.
2. From the staged candidate, run `python3 -B scripts/evaluate_sop.py check`. Replay the affected handoffs with their recorded inputs and checks. Run at least one full supervised procedure with a copied install. Verify its reported integration revision independently. [Stage and live replay instructions](sop-replay-evaluation.md)
3. Run the bounded failure suite from the candidate checkout when the packaged execution dependency, approved inputs or runner change. Rehearse rollback with an interrupted run and preserve the test evidence. Review owner interventions, scope, ticket closure, and duplicated work before accepting the proposal.
4. Promote the reviewed commit through the repository's normal review and Git process. Install from that revision in a clean project first. For an existing managed stable installation, run the promoted checkout's installer with `upgrade --project` from the target worktree or `upgrade --global` for a user-wide installation. Start a fresh session to use the new bundle. Keep the project configuration and AFK run directories. [Install and update instructions](../README.md#check-upgrade-or-uninstall)

```sh
python3 -B scripts/evaluate_sop.py prepare "$trial/supervised" --case approved-backlog
python3 -B scripts/evaluate_sop.py live "$trial/supervised"
python3 -B scripts/evaluate_sop.py verify "$trial/supervised" --revision "$integration_revision"
python3 -B -m unittest discover -s tests -p 'test_afk*.py'
```

## Revert and resume

Revert the promotion commit so the lock and bundled files return to their verified versions together. Check that the vendor tree matches the last verified source. Use the reverted checkout, which retains the lifecycle installer, to run the same upgrade command for the installed scope. Start a fresh session and use `status` to confirm the restored upstream revision. [Upgrade commands](../README.md#check-upgrade-or-uninstall)

Run the recovery command printed in the existing AFK handback with its original plan and approved digest. The restored installation selects the retained execution bundle recorded in that run. Confirm its selected pin, reconciled Git revision, dependency start revision, final independent checks, and attempt counts. Keep the approved run directory and its refs available until handback is complete. [AFK recovery](../skills/software-os/references/afk.md#launch-or-recover-an-approved-run)

To replay the release-switch regression with two real materialized sources, set the two paths to Software OS source directories carrying the prior and candidate vendor trees. The regression uses installed code, an interrupted Git update, real checks and a deterministic worker and reviewer. The receipt is optional.

```sh
SOFTWARE_OS_ROLLBACK_PRIOR="$trial/verified-source" \
SOFTWARE_OS_ROLLBACK_CANDIDATE="$trial/candidate" \
SOFTWARE_OS_ROLLBACK_RECEIPT="$trial/rollback.json" \
python3 -B -m unittest discover -s tests -p test_upstream_update.py -k rollback
```

## Scheduled proposal check

This checkout has no configured remote or repository automation host. The Buildbot instance used by the bootstrap pilot belonged to its disposable project. Once a host is assigned to Software OS, schedule `python3 -B scripts/check_upstream_pin.py` in a clean checkout with public upstream Git access. Retain its JSON and exit status as the scheduled job's artifacts. Route changed revisions and blocking reports to a maintainer for review. The same command works from a local checkout, and `--upstream` supports an existing local mirror.

The local check against the public default branch resolved the existing `f72828b1963140a33111a18bb3c4c64ebac305bc` pin and returned success with no pending change.

## Disposable upgrade evaluation

The prior pin was `4536c43243015826ff5a107fa6379f3f2419ae6c` and the proposed forward update was `f72828b1963140a33111a18bb3c4c64ebac305bc`. The report found one changed packaged skill, `implement-spec`, and selected supervised delivery as the affected stage. The change makes the coordinator delegate hands-on work, including debugging. The dependency graph, MIT license and tracker templates matched. [Upstream change](https://github.com/mattpocock/skills/commit/f72828b1963140a33111a18bb3c4c64ebac305bc)

Real historical candidate `d574778f94cf620fcc8ce741584093bc650a61d3` changed the Local Markdown template from `spec.md` to `PRD.md` and removed the required `implement-spec` and `retro` entries. It also lacked two supporting skills. The check returned exit 1 before producing a candidate, and the earlier installation, lock and custom project closeout instruction retained their hashes. The earlier pin still passed the installed backlog graph check.

The good candidate passed the installed graph and full supervised approved-backlog run. Codex CLI 0.174.0 opened pinned `implement-spec`, `tdd` and `code-review`. The native session used separate worktrees for the initially ready tickets and started ticket 02 at a revision containing ticket 01. It took 199.51 seconds with zero owner follow-ups. The evaluator independently checked `2cc32df9dfffd9db14d6f11d6d8f3b9749186a01` in a clean clone. The project passed ten tests, its count and date behavior, its linked database location, and reconciliation of all three ticket resolutions. [Replay inputs and procedure](sop-delivery-evaluation.md#replay)

The independent candidate replay used the closeout procedure recorded in `929de0b`. It verified reviewed revision `bcb10f2cda9548ce07cfb0266784c33d26eafec6` in a clean checkout before resolving the three authorized tickets. The final revision `fb187ee211356ea0fcb4a262c21a9cd2fd3e8222` passed the ten project tests and public CLI checks again. The parent spec stayed byte-identical. The separate Stage 5A sequence trial passed the same checks with this pin. [Sequence replay](sop-replay-evaluation.md)

All 52 bounded AFK regression tests passed on the good candidate. They cover stale approval, a failed prerequisite and blocked dependent, a competing integration ref update, interrupted integration and failed final verification. The promotion changed the lock and coordinator skill in the disposable source and reverting it restored the prior vendor tree byte for byte. In the recovery regression a run approved under the promoted dependency was interrupted after the first Git advance. The prior install's public resume command selected the retained promoted bundle. The deterministic replay kept the original digest and run ID, verified the first existing revision, started the dependent from it and finished with one attempt per ticket. The independent clean check passed at the final SHA, the handback was verified, and a repeated resume preserved the evidence. [Candidate and rollback receipts](fixtures/sop-upgrade/results.json) · [Regression test](../tests/test_upstream_update.py)
