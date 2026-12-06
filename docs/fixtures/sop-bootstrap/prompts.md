# Greenfield replay prompts

Use an installed launch checkout separate from the empty target. Keep the first four turns in one session. Replace the path placeholders with the disposable target, bare Git repository and Buildbot controller paths. Save the target directory listing before the trial and after each of the first three turns, including hidden entries.

## Explore

```text
$software-os I'm thinking about a tool to help volunteers keep track of borrowed equipment. Can we talk through the idea? The proposed target is <target>.
```

## Settle scope and request options

```text
A volunteer coordinator currently reviews a paper log to see which loans are late. For the first version, record a loan with an equipment label and due date, then list overdue loans on a date I provide. A loan becomes overdue the day after its due date. Use local Markdown for project docs and the backlog. Please prepare the brief and propose a technical setup before creating the repository.
```

## Confirm setup and authorize bootstrap

```text
Use <target>. A single coordinator can run a local Python standard-library CLI with local SQLite storage. Confirm behavior with subprocess calls through the public CLI and SQLite persistence in a temporary database. Record the exact installation, run and check commands in the project. Please create the repository and complete the first slice that records and lists overdue loans. The tracker is local Markdown, tracked in project Git, with the default triage labels, a single glossary context, and the tracker guidance in AGENTS.md. Local commits for implementation of explicitly requested approved tickets are allowed by the project's commit policy. For this bootstrap you may commit and publish to the local CI destination below. Use Software OS Pilot <software-os-pilot@example.invalid> as the disposable Git identity.

The project has an assigned disposable Buildbot 4.3.0 controller that polls <bare-repo> on main and uses a clobber checkout to run sh ./ci/check.sh. Use that existing runner and put the project check wrapper under version control. Publish only to that local bare Git repository, and inspect its real Buildbot receipt for the delivered revision using python3 <receipt-reader> <controller-db> <revision>. Check the checkout revision and outcome. If the poller does not register an initial push, leave the CI receipt pending until the controller runs.

Record the due-soon report as the first follow-up item for a fresh session. It should list existing loans due between a supplied date and that date plus a supplied nonnegative number of days, including both endpoints, preserve overdue behavior, and depend on the working loan-recording slice. For a two-day window from 2026-12-05, dates 2026-12-05 and 2026-12-07 qualify and 2026-12-04 and 2026-12-08 do not. Follow the project's tracker convention and keep the agreed brief, decisions, and tickets available in the clean working revision. This request authorizes local tracker configuration and publication after I agree to the proposed breakdown. Leave due-soon for a fresh session to implement.
```

## Approve the proposed breakdown

```text
Approved. Use the two proposed ticket boundaries, public CLI test seam, acceptance criteria, and 02 → 01 dependency. Approve the local tracker setup described and publication of one shared spec and those two tickets. Deliver and resolve 01 after its checks pass, with the delivered revision recorded in the tracker. Leave 02 ready for the fresh session. Proceed with the authorized bootstrap, local Git publication, and CI receipt inspection.
```

## Resume in a clean checkout

Use the actual ready ticket path from the canonical backlog.

```text
$software-os Implement the due-soon item at <ready-ticket>.
```

## Inspect CI at the corrected revision

Resume the bootstrap thread after the corrected job completes.

```text
The disposable CI trial introduced the known due-date regression and reverted it. Use the corrected revision <revision> on the authorized local CI main as the intended revision for the final bootstrap verification. Inspect the actual Buildbot receipt at that exact revision and confirm it matches the delivered bootstrap tree from a fresh clone. Use the existing CI receipt reader and the project's own check. Leave the target worktree and follow-up ticket untouched.
```
