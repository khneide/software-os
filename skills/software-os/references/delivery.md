# Supervised delivery

Use this procedure for supervised delivery of a multi-ticket feature, a whole spec or backlog, or one approved ticket. Read the authoritative tracker for any existing spec and tickets. If product decisions are open or the backlog is missing, enter [feature planning](discovery.md#feature-planning) at the first missing stage. A settled spec enters at ticketing. After the owner approves the breakdown and local publication or other tracker operations in scope, continue the same delivery request here. An existing approved backlog or a single approved ticket is ready for the implementation handoff. For explicitly requested unattended execution, use the [AFK procedure](afk.md).

For a release that follows idea exploration, use the linked brief to carry its acceptance examples and constraints into the implementation and verification gates. Check the agreed visitor or user task from the authorized entry point and include the [upkeep and outcome review](idea-exploration.md#plan-deliver-and-review) in the release handoff.

## Handoffs

| Stage | Authoritative inputs | Skill or operation | Output and location | Receiving check |
| --- | --- | --- | --- | --- |
| Authorize delivery | Approved ticket or spec and its tickets, project tracker and Git conventions, checkout and project checks | Confirm the intended starting revision, selected work, and any local Git or tracker permissions the request leaves open. Resolve blocker references and identify the initially ready tickets before editing. | References to the approved work and applicable project checks, with the checkout and authorized destinations recorded in the session or project handoff | The selected scope matches the approved artifacts, the checks are runnable, and the workflow can use its intended Git and tracker operations. |
| Implement and review | Authorized scope and project context | Use pinned `implement-spec` for a whole spec, or pinned `implement` for one ticket when its current-branch commit fits the project and request | Implementation commits and review results, plus the reviewed integration revision for a whole spec | Match the reviewed revision to the approved scope and inspect review findings and fixes. |
| Verify, close and hand back | Reviewed revision, project checks, agreed behavior, review and authorized tracker operations | For whole-spec delivery, verify the project checks and acceptance cases from a clean checkout before tracker closeout. For a single ticket, verify the checked change in the authorized checkout. | Exact revision, check commands and results, review outcome, tracker closeout and open work in the project handoff or session | A fresh reader can open the original work and reconcile the reported outcomes with the tracker and tested Git revision. |

## Whole spec

Run the installed, unmodified `implement-spec` skill using the [upstream stage procedure](discovery.md#run-an-installed-upstream-stage). Supply the actual spec and ticket references, tracker instructions including closeout, checkout, starting revision, project commands, and authorized Git and tracker scope. Give workers the resolved bundle paths for their upstream stages. When a linked worktree lacks local tracker files, supply their source paths in the target checkout. `implement-spec` coordinates the integration branch, implementers and mergers, ticket ordering, combined `code-review`, review fixes, and tracker resolution. Keep the owner's current branch and remote destinations within their authorized scope.

Give the coordinator the full child-reporting direction from the [communication standard](../SKILL.md#communication). Require it in each assignment, including any implementers, mergers, review leads, reviewers and workers fixing review findings. Implementers report the ticket outcome, changed revision, actual checks and any missing evidence. Mergers report the integration revision and any unresolved conflict. Combined review retains the [standards and spec findings](interactive.md#code-review) with their evidence.

When Git writes are already within scope but the host restricts them, request its ordinary per-operation approval for the required local branch, worktree, commit, or merge action. If approval is denied or a required host capability is unavailable, record the current branch, existing worktrees and refs, and the pending action. Tracker permissions apply to the specific operations and destination, including PRs, comments and closing work.

Give the coordinator the clean-checkout gate and the exact tracker records it may close as part of the project's closeout instructions. After combined review and corrections, check out the reviewed integration revision cleanly, run the project commands and exercise the agreed public behavior before resolving tickets or marking an integration PR ready. Preserve the parent spec or issue unless the owner and tracker conventions authorize closing it. Keep closeout pending if verification fails or cannot run, and report the exact revision, failed or missing check, and next action.

After supervised implementation returns, reconcile the coordinator's check commands, results and checked revision with the final integration revision. Reuse the exact-revision evidence when it matches. If closeout or another operation advanced the integration revision, repeat the required checks on the final revision before reporting delivery.

## Single ticket

Fetch the approved ticket and its linked spec or decisions. Run installed `implement` when the project and request permit its current-branch commit and review. For an uncommitted patch, follow the applicable [interactive change procedure](interactive.md) and verify the resulting change there.
