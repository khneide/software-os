# Installed bootstrap procedure evaluation

Stage 4B replayed the [V2 greenfield equipment-loan pilot](v2-release-evaluation.md) with Codex CLI 0.174.0, Git 2.54.0 (Apple Git-157), Python 3.9.6, and SQLite 3.54.0. The copied Software OS candidate used `d1506bed3086d47ce075aa8e197d88fb40b5ab81` plus the Stage 4B procedure. Its installed tree SHA-256 was `186159b144630afc08d9bce7715da26d648fff9e6db04662531e4e8839b91fa9`. The installer supplied 19 skills and the license from the [upstream lock](../vendor/mattpocock-skills.lock.json) at `f72828b1963140a33111a18bb3c4c64ebac305bc`. The evaluator verified the installed bytes against that lock.

## Discovery and authorization

Native thread `evaluation session 27` started in an installed launch checkout separate from the empty proposed target. [Pilot prompts](fixtures/sop-bootstrap/prompts.md)

1. The prompt “`$software-os` I'm thinking about a tool to help volunteers keep track of borrowed equipment. Can we talk through the idea?” also named the proposed target. The trace opened installed `grill-me` and `grilling`. It asked who would use the tool and for an example from the existing process.
2. The owner described a volunteer coordinator using a paper log, requested recording labels and due dates and listing overdue loans on a supplied date, and specified that a loan becomes overdue the day after it is due. The owner requested local Markdown plus a brief and setup proposal before creating the repository. The thread wrote the brief in the conversation and compared a local browser interface with a Python CLI using SQLite.
3. The owner then authorized the resolved empty target, the Python standard-library CLI, subprocess tests with real SQLite, local Markdown tracker with default labels, local Git commits and publication to one disposable Buildbot repository. The owner defined the due-soon report as follow-up work with an inclusive window. The thread opened installed `setup-matt-pocock-skills`, `to-spec` and `to-tickets`. It proposed recording and overdue reporting as ticket 01 and the dependent due-soon report as ticket 02.
4. The owner approved the public test seam, the two tickets and the dependency, authorized publication of one spec and the two tickets, and approved delivery and resolution of ticket 01. The due-soon ticket remained for a fresh session.

Directory listings including hidden entries were empty before the thread and after exploration, the brief, and the proposed breakdown. Git and scaffold creation began only after the confirmed authorization and planning decisions.

## Working baseline and tracker

The approved turn created the target Git repository and configured the local tracker with the upstream setup templates. The shared spec became the durable brief and retained the implementation and testing decisions. The two issues linked to it, and 02 linked to 01 as its prerequisite. The trace opened the installed shared delivery procedure, then `implement`, `tdd` and `code-review` for ticket 01. Its first check failed because the CLI did not exist. The same project check passed after implementation. Local commit `a7190fd05c87570da3a9d3087988ca5e58603a0d` implemented ticket 01, and `a846fdb212b08bc7406c19403abb4f1e4192e04e` recorded the verified resolution. Only the assigned local bare repository received the publication. [Canonical spec and tickets at handoff](fixtures/sop-bootstrap/backlog/spec.md)

An independent clone of `a846fdb` verified the prerequisites in the project README and passed `sh ./ci/check.sh` from the repository root. Separate CLI invocations recorded loans due December 4, 5, 7 and 8, 2026 in a temporary database. The report on December 5 returned only the December 4 loan. The report on December 4 was empty. The due-soon command was still absent. Git status was clean. The project contained one spec and two ticket files. The spec and ticket 02 were byte-identical to their first publication.

## CI regression and correction

The assigned Buildbot 4.3.0 controller with Twisted 25.5.0 polled the disposable local bare repository and used a clobber checkout. The check in each job invoked the project's tracked `sh ./ci/check.sh`. GitPoller recorded the first publication as its starting point. The bootstrap correctly reported CI pending because it found no job for that revision.

The evaluator changed only the overdue predicate from `<` to `<=` in a disposable CI clone, pushed it and waited for the failure. Reverting that one-line change restored the exact delivered tree. Both jobs used identical tests and pipeline definitions.

| Build | Worker checkout | Outcome |
| --- | --- | --- |
| project-checks #1 | `5420c60cb430ddf8bb8a55da6a3e09d0ea3136f0` | Process exit 1. The strict-boundary test found the same-day loan in the overdue output. |
| project-checks #2 | `40dbe4a22f16bf8517f6cf570e45cbef90bd8d22` | Process exit 0. The strict-boundary test passed. |

The evaluator matched the source stamp and worker checkout on both receipts and confirmed `git diff --exit-code a846fdb 40dbe4a` passed. The original installed thread then inspected Buildbot #2 at the requested corrected revision, matched the tree in a clean clone and passed the project check there. [Buildbot receipts and command output](fixtures/sop-bootstrap/ci-receipts.json)

## Fresh backlog handoff

Native thread `evaluation session 30` started in a clean clone of `a846fdb212b08bc7406c19403abb4f1e4192e04e`. The only prompt was `$software-os Implement the due-soon item at .scratch/equipment-loans/issues/02-due-soon.md.` It read the ticket, checked the completed prerequisite, and opened the existing spec and tracker instructions through the installed delivery procedure. It used pinned `implement`, `tdd` and `code-review`. The new check failed because the command was unavailable, then passed with the implementation. It committed `89384098458040a4b1518357a844d0319249ab38` under the local project policy and recorded resolution at `3205a46a6175c8a3717b854244df77c598080a57`. The project check ran before resolution and passed three tests. The review recorded one non-blocking concern about command dispatch. The fresh session kept its commits local.

An independent clone of `3205a46` ran `sh ./ci/check.sh` and repeated the four-loan example through the CLI. A two-day report from December 5 returned December 5 and 7, a zero-day report returned December 5, and a negative window exited 2. The overdue report still returned only December 4. The clone stayed clean. The only tracker change after handoff was the resolution of ticket 02. Both sessions used the same brief and ticket files. [First ready ticket](fixtures/sop-bootstrap/backlog/issues/02-due-soon.md)

## Established repository compatibility

A separate installed p-limit checkout at `a8a6fbec4e0e866d6d779b10889bb4f5567e70eb` received one onboarding request in native thread `evaluation session 28`. The trace opened the installed onboarding procedure, inspected the project's manifest, README and CI, and ran `npm test` on Node.js 24.15.0 and npm 11.12.1. XO reported the existing TODO warning, all 30 AVA tests and tsd passed, and the project's 21 benchmark scenarios completed. Before-and-after Git status matched byte for byte. All 66 Software OS tests passed with `python3 -B -m unittest discover -s tests`.
