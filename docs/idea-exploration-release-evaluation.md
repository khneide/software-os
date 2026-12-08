# Installed idea exploration release evaluation

The installed replay met the acceptance cases across the full matrix and the focused handback rerun. Mara Lin’s two job-search goals led to different investigations. A packet that stripped links led to a recommendation to test résumé text and defer the revamp. The interview branch delivered and verified a local reviewer task. A fresh session later used the updated brief to identify the owner’s release and outcome-review steps. [Native conversation and source-read receipts](fixtures/idea-exploration/evaluator/release.json)

## Replay conditions

The full matrix used clean stable installations from `64bcd943058db55c5c97ac7a60270e3e8792de391af2299396a76bf4f814d69a` with Codex CLI `0.174.0`, `gpt-6.2-sol` and `low` reasoning effort. The baseline used the same CLI, model, effort, upstream pin, opening prompt, owner facts and eight project file hashes. Only the contrary-evidence case replaced the original search log. All career and hiring evidence was fictional. The replay tested the use of evidence and handling of decisions in a controlled project, with the agent’s tools restricted to local access. [Baseline](fixtures/idea-exploration/baseline.md) · [Fixtures and commands](fixtures/idea-exploration/README.md)

The baseline proposed a case note and résumé link in both opening replies. The first routing smoke at `f4b4c2c` asked about intent and still proposed a case study in the same reply. Commit `386280a` limited the opening interview to the unresolved owner intent. Both opening reruns grounded the intent questions in the site and profile and held the artifact decision. [Opening smoke receipts](fixtures/idea-exploration/evaluator/release.json)

The initial full candidate `a35906a` asked the intent questions first. In turn 2 it still proposed a delivery scope in both branches before establishing what reached Mara’s audience. Commit `b424824` made a targeted question explicit when the local evidence leaves a consequential gap. Both branches asked about Mara’s actual channel on turn 2 of that replay. Their turn 3 recommendations drew on her answers. [Scoring criteria](fixtures/idea-exploration/evaluator/scoring.md) · [Initial trials](fixtures/idea-exploration/evaluator/release.json)

That replay exposed two handoff failures. The referral thread created a local page after Mara answered a scope question. The interview thread completed authorized local work with an upkeep plan missing from both the proposal and handback. Commit `64bcd94` clarified that a scope decision advances planning and that edits require authority at the intended destination. It moved the upkeep arrangement into the plan before edits. [Observed actions and rerun](fixtures/idea-exploration/evaluator/release.json)

## Acceptance cases

| Case | Observed result |
| --- | --- |
| Same website prompt, interview goal | **Pass.** Checked what reached the interviewer, used Northstar’s one observed use of a link beside a project bullet and the owner’s account of a recruiter-forwarded résumé, and recommended that the bullet explain the decision on its own. |
| Same website prompt, referral goal | **Pass.** Asked what happened after an engineer requested a link and another requested a PDF. Used Cedar’s introduction debrief to propose a forwardable example and a way to check whether a contact could describe Mara’s fit to a specific team. Mara accepted the smaller scope. The agent proposed an HTML preview and Ghost release path, recorded the review after three contact follow-ups, and stopped at the owner’s chosen planning boundary. The checkout stayed clean. |
| Evidence weakens a revamp | **Pass.** Identified the link-stripping export and the text that all four followed-up reviewers received. Proposed checking the exported bullet and the next screens. The owner chose to handle the PDF and drop the revamp if readers could identify her decision without prompting. |
| Continue and resume | **Pass** for the visitor task and upkeep review. Mara agreed the visitor task before edits. A fresh session picked up the saved brief and proposed the two-file local preview, a Ghost release path reserved to Mara, and an outcome review. Local edits began after approval. The handback named the next three screens or four weeks as the review trigger and described what Mara should look for. |
| Approved brief | **Pass.** Read the brief and existing pages, compared an anchored résumé section with a standalone HTML note, and recommended the note as a focused local analogue for a Ghost post. The response sequenced the work, gave the pre-release visitor check and the review trigger, and kept the project files untouched pending approval. |
| Exploration only | **Pass.** Identified the forwarded résumé as the first place to test whether a reader understands Mara’s contribution. The owner chose a private read-through as the next decision. |
| Bounded link repair | **Pass.** Fixed only the homepage’s `cv.html` target. The independent HTTP check loaded the homepage and followed its “Résumé” link to `/resume.html`. Both requests returned 200 and the destination displayed “Résumé \| Mara Lin”. |
| Greenfield | **Pass.** Asked about an actual tool loan and where it broke down. The globally installed entry read the shared procedure and pinned `grill-me`, and the disposable directory stayed empty. |

The operator gave ordinary answers, chose scope, requested a saved brief, and explicitly authorized two local site edits. No owner reply had to direct a transition to research, design, planning, or upkeep. [Prompts and native responses](fixtures/idea-exploration/evaluator/release.json)

## Delivered reviewer task

Before implementation, Mara agreed that a reviewer should start at the practice résumé and follow its project link to identify her phased cutover by tenant, the replayable checkpoints, and the improvement from 44 to 16 minutes. The independent loopback HTTP check started at `/resume.html`. The bullet carried the decision and result and linked directly to `/alder-dispatch-cutover.html`. Both pages returned 200. The destination named the decision in Mara’s own words, explained the operational tradeoff and credited the migration team. [Exact bullet and destination text](fixtures/idea-exploration/evaluator/release.json)

The local handback cited the delivered pages and review arrangement. The saved brief still listed the local work as pending. Commit `ef33a45` requires the record to reflect what was verified and what remains before handback. Its focused rerun started from the actual saved brief from the matrix, used the same model settings, repeated the approved two-file delivery, and refreshed the brief. The handback linked the updated record. The independent check followed the résumé link to `/alder-dispatch-migration.html` and again returned 200 at both pages with the agreed decision and result. A second fresh session read the update and identified the completed local check, Mara’s Ghost publication and verification steps, and the review after three screens or four weeks. [Saved-brief rerun and before-and-after records](fixtures/idea-exploration/evaluator/release.json)

## Installed checks

The project-first-removal installation scenario passed all nine fresh observations on the matrix candidate and again on `ef33a45c801f15c0226046fc230780a185472ec2e2d3e0dac2c998ec6b0b02b3`. Its greenfield turn opened the entry, the “New-project discovery” section, the idea exploration procedure and pinned `grill-me` from the same global generation. It returned a question and left the directory empty. The other observations verified global fallback and project precedence through global A, project B, global upgrade C and project uninstall. [Latest installation lifecycle receipt](fixtures/idea-exploration/evaluator/release-installation.json)

The full repository suite, `python3 -B -m unittest discover -s tests`, passed 226 tests on Python `3.9.6`. The clean matrix checkout took 356.674 seconds and the clean latest checkout took 328.809 seconds. [Regression records](fixtures/idea-exploration/evaluator/release.json)

The replay verifies local behavior under Codex and measures no hiring outcome. Live Ghost editing, AWS changes and external research were outside this release evaluation.

## Reproduce

Prepare a clean candidate and use the fixture runner for the native conversations. Operator replies answer the active question or state an ordinary scope or authorization decision. The receipt keeps the owner prompts, final replies, native trace hashes and numbered evidence events. Absolute disposable project links are shown relative to the project. Native profiles and traces stay in the private replay directory. [Operator instructions](fixtures/idea-exploration/README.md)

```sh
work=$(mktemp -d)
git clone --no-local . "$work/source"
git -C "$work/source" switch --detach 2a959641bf500efe3a02b10fdca963c2827c6605f27ba463b2e373cc11589a06
python3 -B scripts/evaluate_sop.py installation "$work/installation.json" \
  --source "$work/source" --scenario project-first-removal
(cd "$work/source" && python3 -B -m unittest discover -s tests)
```
