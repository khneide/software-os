# Discovery

Use the project's authoritative docs, tracker, domain terms, and relevant implementation to resolve what the available evidence already answers. For an unclear routine change, ask the smallest question that resolves the next consequential uncertainty. Once scoped, return to [interactive routing](../SKILL.md#interactive-development).

For intake and published planning artifacts, use the configured tracker and role mapping in the project's instructions. If configuration is needed, open the installed `setup-matt-pocock-skills` and use its exploration and owner discussion to settle the backend. For GitHub feature planning, confirm the explicit `OWNER/REPO` and follow the [scoped setup](#publish-planning-artifacts-to-github) before contacting the tracker. Use the installed setup procedure for other backends. Software OS enrollment controls the default workflow and is a separate choice.

## Intake

| Stage | Authoritative input | Skill and owner decision | Output and receiving check |
| --- | --- | --- | --- |
| Assess report | Original report, linked comments and briefs, project tracker and prior decisions | Run `triage` to look for existing behavior, issues and prior rejections. Present the disposition and wait for the maintainer's direction before changing the tracker. | The recommendation links the original report and explains the evidence. For assessment-only, stop here. |
| Apply disposition | Report, recommendation and explicit maintainer decision | Continue `triage` within authorized tracker scope. | Update the existing issue and append its brief where applicable, or point to existing work. Reopen the linked record to verify the disposition, brief or destination. Use that record for any requested follow-on work. |

For a conversational report without an issue, assess the supplied report first. Create one issue only if the maintainer authorizes a new record and the search found no existing one to use.

## Feature planning

Choose the first missing stage needed for the requested outcome. Use an existing issue brief or set of settled decisions as input to specification. An authoritative spec enters at ticketing. An approved backlog enters after planning. Reopen its spec and tickets and check what scope and dependencies are already covered before proposing any changes. A new feature does not need a triage record unless it came through intake. Honor a request for a single stage and stop at its artifact. For an explicit draft, load the applicable stage for its analysis and format, and keep its output in the conversation or the named draft location. Skip publishing, status and configuration writes.

| Stage | Authoritative input | Skill and owner decision | Output and receiving check |
| --- | --- | --- | --- |
| Settle behavior | User goal, concrete examples, linked issue or brief, project glossary and ADRs | Use `grill-with-docs` when the repo is relevant and decisions are open, or `grill-me` before a repo exists. Resolve open product decisions with the owner. Keep any glossary or ADR edits within the agreed scope. | Pass the settled outcome, examples, exclusions and links to existing decisions to specification. Record any decision a fresh session needs at its agreed location. Confirm the next stage can identify what is settled and what remains open. |
| Specify | Settled behavior and relevant project tests and decisions | Use `to-spec` and confirm its proposed public test seam with the owner before publication. | One spec in the configured tracker or an explicit draft. Open it and check the agreed scope, examples, exclusions and testing decisions before ticketing. |
| Break down | Authoritative spec and agreed testing decisions | Use `to-tickets` to propose slices and blockers. Get the owner's agreement on the breakdown, acceptance criteria and dependencies before publishing. | Tickets in the configured tracker linked from or to the spec, or a requested draft. Check the published tickets cover the spec, each blocker resolves and the initially ready set follows the graph. Pass the spec, ticket references and test seam to [supervised delivery](delivery.md) when the owner requested delivery. For planning alone, return those references. |

For Markdown trackers using the upstream local convention, use the pinned `to-tickets` file's `<local-ticket-template>` as written. Check the numbered `# NN: Title` line, inline blocker and status fields, and the unheaded acceptance checklist before handing off. In the local blocker field, prefer bare ticket numbers such as `01`. Exact titles also work when unambiguous. Separate multiple references with commas and put navigation links outside the field. These fields let supervised and unattended delivery read the same backlog.

### Publish planning artifacts to GitHub

For a GitHub tracker, resolve the explicit configured GitHub.com repository and [select a connection](github.md). Show the repository and verified login. Use the installed adapter for planning issue reads and publication. A GitHub issue URL used as a source fixes its repository for that read. Confirm the publication target separately when it differs. Use the same connection for each page, issue write, label and relationship request within an operation. Use the configured tracker procedure for other backends.

For first-time GitHub tracker configuration, follow the pinned setup stage for local guidance and record the confirmed `OWNER/REPO` in `docs/agents/issue-tracker.md`. Use the connection helper's `verify` with that repository and the selected connection for the setup access check. If the repository lacks labels agreed for the setup, get the owner's approval for their names and repository, then guide the owner through creating them on that repository's Issues labels page while signed in as the intended account. Resume planning after setup. The publication adapter checks the mapped ready label before creating any issues.

Resolve `skill_dir` relative to the installed Software OS entry. Set `repo` to the source `OWNER/REPO`, `issue_number` to the issue number, and `connection` to the selected reference. For a GitHub input to `to-spec` or `to-tickets`, read its full issue body and comments through the adapter.

```sh
python3 "$skill_dir/scripts/github_publish.py" read \
  --repo "$repo" --issue "$issue_number" --connection "$connection"
```

Use the pinned upstream skills to author the content and hold their owner reviews. Give them the captured issue as context and keep the draft in the conversation or a local file until the owner approves publishing. Make planning tracker requests through the scoped adapter or connection helper. Carry out the pinned authoring instructions in the current conversation if the host cannot invoke the stage with publication deferred.

Save the exact draft as UTF-8 JSON. For `to-spec`, wrap the authored title and full Markdown body as `{"spec":{"title":"...","body":"..."}}`. For `to-tickets`, supply the parent issue number if there is a GitHub spec, the relationship mode and the ticket drafts.

```json
{
  "parent": 42,
  "relationships": "native",
  "tickets": [
    {"key": "count", "title": "Count equipment loans", "body": "...", "blocked_by": []},
    {"key": "overdue", "title": "Count overdue loans", "body": "...", "blocked_by": ["count"]}
  ]
}
```

Each `blocked_by` uses unique draft ticket keys or existing issue numbers in the target repository. Native relationships are the default. For a project explicitly using text relationships, set `"relationships": "text"`. Supply ticket bodies without duplicate parent or blocker declarations so the adapter can render those relationships from the approved graph.

Set `repo` to the publication target, `draft` to the draft file, `connection` to the selected reference, and `ready_label` to the mapped label. For an explicitly unlabelled publication use `--no-ready-label` in place of `--ready-label` in both commands. Carry forward `--ignore-environment` only when the owner chose to ignore inherited tokens.

```sh
python3 "$skill_dir/scripts/github_publish.py" prepare \
  --repo "$repo" --draft "$draft" --connection "$connection" --ready-label "$ready_label"
```

Show the owner the complete `publication` and `approval_sha256` from `prepare`. Review the spec or ticket content, repository, verified login and connection, ready label, parent and blockers. In text-backed publication, the preview uses `#<draft:key>` where GitHub will assign a new issue number. Explain that publication requires Issues write access and wait for the owner to reply `I approve <exact SHA-256>. Publish this draft.` Use the digest from that reply and the verified `login` from the review. Run `prepare` again and get a fresh approval when the effective publication changes.

```sh
python3 "$skill_dir/scripts/github_publish.py" publish \
  --repo "$repo" --draft "$draft" --expected-login "$login" \
  --connection "$connection" --ready-label "$ready_label" --approval "$owner_approved_digest"
```

For a session-only credential, have the owner run `prepare` in a private terminal with `--connection prompt` or the chosen environment connection. Ask them to share the review output and confirm the intended login and exact digest. Give them the matching `publish` command with the same connection and approved digest to run in that terminal. With `prompt`, the adapter requests hidden token entry again for publication. Keep the token entry in the private terminal.

Return the verified issue URLs and authors from the receipt. Check the published content and the approved relationships and label before handing off. If an attempt reports partial writes, reconcile the confirmed issue URLs and current tracker state with the draft before asking the owner to approve a recovery action.

### Run an installed upstream stage

Use the pinned skill that the Software OS installer exposed. On a host with a skill invocation tool, call it. In Codex without such a tool, open the selected installed `SKILL.md` as instructions and carry it out in the current conversation, keeping the outcome, permissions and stopping point from this procedure. For a nested skill call in that file, use the same method for the named dependency and read any linked resource from its installed directory.

For a standard copied or linked installation, find the entry at `.agents/skills/software-os-upstream/<name>/SKILL.md` relative to the Git root where Software OS was installed for the session. For pre-repository discovery, this is the launch checkout. If the installer reused a matching skill elsewhere, use its path from Codex's skill inventory or the installer output. If the pinned copy cannot be resolved, report the missing stage.

## New-project discovery

Run installed `grill-me` for a pre-repository idea. Establish who has the problem, how they handle it now, the outcome they need, and the assumption most worth validating. Use concrete examples to resolve ambiguities in the first useful slice. An exploratory request can end with a question or an agreed validation step. Leave the proposed target untouched during exploration.

Once the owner confirms the scope, synthesize it into a short project brief. Use the project's authorized docs or local Markdown as appropriate. Before project creation, keep the brief in the conversation or in an authorized task location outside the uninitialized target. Reuse the same brief when the project has a home. Capture what the next stage needs.

- Intended users, current problem, and desired outcome.
- The first demonstrable slice and what falls outside its scope.
- Observable acceptance examples, including relevant boundary cases.
- Decisions already made, assumptions to validate, and material choices still open.

Use the brief for [technical setup or authorized bootstrap](bootstrap.md). A request for options or a confirmed product scope leaves project creation pending. An existing repository follows its own guidance unless the request establishes a separate new project.
