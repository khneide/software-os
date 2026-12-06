# Software Development OS
## Product vision, architecture and implementation handoff

**Date:** December 5, 2026  
**Status:** Milestones 1 through 4 completed. The v1 evaluation passed in Codex across two pilot repositories.
**Audience:** People and coding agents maintaining the shared skill and its harness integrations

## 1. Mandate for the receiving agent

Continue designing a reusable Software Development Operating System (Software OS, or SDOS). The objective is to eliminate ad hoc software development across all of the owner's projects by expressing development practices as repeatable, inspectable, versioned processes.

Distribute Software OS as a portable AI coding agent skill. Write shared workflows so a compatible agent can perform them using its own tools. Keep harness-specific discovery, invocation, repository defaults and worker controls in the integration for that harness. Codex is the first integration tested in this repository.

In this repository, make a local Git commit after each meaningful, verified change. Keep related implementation and tests together, and describe the outcome in the commit subject.

This is a handoff of a design conversation, not an approved implementation specification. Distinguish requirements from candidate designs. Do not scaffold a full framework, select a stack for the OS, fork upstream skills, or implement all workflows immediately. First inspect the current upstream projects, produce a capability and gap analysis, and discuss consequential decisions with the owner. Prefer existing implementations and native coding-harness capabilities. Do not assume that source names or capabilities mentioned in the discussion remain current.

## 2. Vision and success criteria

The owner wants a consistent way to develop software regardless of repository, technology stack, or project maturity. Every development request should enter a defined process rather than relying on improvised prompting. The system should capture the owner's evolving software engineering methodology and make improvements reusable across projects.

The system must support:

- Taking a new idea through discovery, product definition, technical decisions, bootstrapping, implementation and delivery.
- Developing features in existing codebases, diagnosing and fixing bugs, refactoring, and other normal software lifecycle activities.
- Both collaborative human-in-the-loop work and autonomous/AFK execution after an appropriate handoff.
- Reuse of skills and workflows across repositories, with project-specific knowledge and artifacts remaining separate from shared methodology.
- Clear completion criteria, meaningful verification, and risk-proportionate quality gates.
- Reusable, independently improvable components rather than a monolithic prompt or tightly coupled agent framework.
- A shared skill that can be invoked from compatible coding agents and whose methodology is independent of any particular agent runtime.

Success means the owner can open a supported project, invoke the Software OS, describe an intent, and have the system route to a suitable process. The process can be resumed, reviewed, improved, and reused. For approved AFK work, the owner can return to verified changes, evidence, and an explicit report of anything unresolved.

Non-goals for the first version: building a general-purpose agent framework, replacing Git or CI, building a custom UI, making every task heavyweight, or achieving autonomy by bypassing user decisions and safety constraints.

## 3. Requirements versus design proposals

### Established user requirements

1. Never develop software across projects in an ad hoc fashion; use defined processes.
2. Cover ideas/new projects, features, bug fixes, refactors, and the wider lifecycle.
3. Build on Jake Van Clief's ICM for workflow and context structure and Matt Pocock's skills for engineering practices. Adapt outside ideas only when they address a concrete gap and fit that design.
4. Support AFK workflows comparable to Matt's implement-spec approach as well as interactive collaboration.
5. Reuse the OS across multiple repositories and projects.
6. Make Software OS available by explicit invocation across repositories. On request, the entry skill or a command can make Software OS the default for development work in the current repository and refresh those instructions from the shared methodology. Preserve project-authored guidance and keep this choice scoped to the selected repository. The Codex integration creates or updates the root `AGENTS.md`.
7. Deliver interactive work in existing repositories in v1, interactive greenfield bootstrap in v2, and approved AFK execution in v3. Section 15 records the agreed release scope.
8. Keep the core skill portable across compatible AI coding agents. Describe required capabilities by the work they enable. Confine runtime-specific commands, configuration and instruction-loading behavior to their integrations.

### Working design proposals, subject to validation

- ICM-inspired context hierarchy and workflow composition; native skills as reusable capabilities; Codex as the first execution adapter.
- One opt-in entry skill that routes requests to workflows.
- Fresh worker contexts at appropriate stage boundaries, with artifacts passed through files.
- Shared, versioned methodology separated from project context and per-run state.
- Adaptive rigor, deterministic gates, dependency pinning, and workflow evaluations.
- Use built-in workers initially; add custom TOML agent profiles only when runtime configuration requires them.

No exact directory structure, workflow DSL, state schema, upstream revision, orchestration engine, or skill inventory has been approved yet.

## 4. Architectural tenets

| Tenet | Consequence |
|---|---|
| Process first | Classify work and choose a defined workflow before making changes. |
| Reuse before creation | Find and evaluate existing capabilities before authoring new ones. |
| Exercise independent engineering judgment | Treat suggested tools and patterns as candidates for investigation. The agent owns the technical recommendation. Start from the agreed requirement, compare credible alternatives including the existing approach, and explain which tradeoff decides the choice. Decline a suggestion when the evidence favors another approach. |
| Ground technical decisions in practice | Before recommending a technical choice, look online for how a reputable project or practitioner has used the approach. Cite the implementation, tests, maintainer guidance or firsthand account. Explain what it demonstrates, what transfers to Software OS, and what still needs validation. If a close precedent cannot be found, record that gap and label the choice as a proposal. |
| Compose before customize | Prefer combining upstream skills with local policies to rewriting them. |
| Extend before fork | Keep local adaptations explicit and outside upstream source when possible. |
| Project awareness | Honor project conventions and architecture; do not impose a universal stack. |
| Progressive context | Load only relevant knowledge; isolate workers when actual context isolation matters. |
| Durable artifacts | Store handoffs and decisions in files or an explicitly configured project system. |
| Adaptive rigor | Small safe changes have a lightweight process; high-risk changes have stronger gates. |
| Evidence over assertions | A model saying tests passed is not a substitute for actual test results. |
| Human authority | Consequential product and architecture decisions require authorization; approved execution can be autonomous. |
| Runtime portability | Express workflows and handoffs in the skill and its references. Verify discovery, opt-in behavior, project instructions and execution features separately for each harness that claims support. |
| Continuous improvement | Improve shared workflows through versioned changes and evaluations, not silent self-modification. |

## 5. Existing approaches to leverage

### 5.1 Jake Van Clief — Interpretable Context Methodology (ICM)

Primary references:
- https://github.com/RinDig/Interpretable-Context-Methodology
- https://arxiv.org/abs/2603.16021

ICM is the architectural inspiration for representing workflows through filesystem structure, context contracts, references and durable artifacts rather than making specialized agent instances the primary abstraction. Our discussion emphasized a hierarchy of identity, routing, stage contracts, reference material and working artifacts. Verify the precise terminology and current conventions against the upstream source.

What to reuse: directory/context organization, progressive disclosure, explicit stage boundaries, routing, artifact contracts, inspectability and portable instructions. Treat these as patterns to adopt, not an obligation to copy every directory or create a separate ICM framework.

Important limitation: a single continuous agent session can accumulate prior prompts, file reads and outputs. Selective loading does not remove prior context. True isolation requires a fresh context or a runtime that reconstructs it. A fresh agent should receive only relevant instructions, artifact paths, project constraints and task context; verify what the harness actually inherits. Filesystem access isolation is a separate concern.

### 5.2 Matt Pocock — reusable engineering skills

Primary reference: https://github.com/mattpocock/skills

Matt's work is a candidate source of reusable engineering disciplines and orchestration skills. The discussion mentioned grill-with-docs, domain-modeling, research, prototype, to-spec, to-tickets, implement, implement-spec, tdd, diagnosing-bugs, improve-codebase-architecture, code-review, retro, and Sandcastle. These names are historical leads from the conversation, not a verified current manifest. Some may have been renamed, consolidated, moved, or may be separate projects. Inspect actual SKILL.md files, their prerequisites, invocation patterns, licensing and output contracts before adopting them.

Candidate reuse areas:
- Collaborative discovery and ambiguity resolution; domain vocabulary, durable decisions and specification.
- Ticket decomposition and implementation planning.
- TDD and vertical slices; debugging and regression testing.
- Architectural improvement and review.
- AFK specification implementation and dependency-aware execution.
- Retrospectives and learning from work.

Investigate Matt's implement-spec and Sandcastle approaches before implementing ticket orchestration or worktree management ourselves. In particular verify whether upstream already provides dependency scheduling, parallel workers, worktrees, integration, retry and verification behavior, and whether it works with Codex. Do not assume all those properties belong to one skill.

### 5.3 Skill format and the first tested integration

The Agent Skills specification defines a directory with a `SKILL.md` entry and optional resources. Behavioral test review uses the proposed test, the project's public interface and existing tests, and the installed `tdd` skill at the Software OS dependency pin. [Agent Skills specification](https://agentskills.io/specification) · [Software OS entry](skills/software-os/SKILL.md)

Codex discovers repository skills under `.agents/skills/`. Its `agents/openai.yaml` policy controls implicit invocation. The enrollment helper writes a versioned section to the root `AGENTS.md`, checks for a higher-priority `AGENTS.override.md`, and warns about Codex's default instruction size limit. These behaviors belong to the Codex integration. The two pilot repositories used Codex CLI `0.174.0`. [Codex skill discovery and invocation](https://developers.openai.com/codex/skills/) · [Codex project instructions](https://developers.openai.com/codex/guides/agents-md/) · [Milestone 2 pilot](#milestone-2-result)

Claude Code also consumes `SKILL.md`, but documents `.claude/skills/` for project installation and slash commands for explicit invocation. This illustrates which details vary across hosts. Software OS has yet to pilot review or enrollment on another agent. [Claude Code skills](https://code.claude.com/docs/en/skills)

Custom agent TOML profiles under `~/.codex/agents/` or repository `.codex/agents/` are optional, not required simply to invoke a skill. Use them only if different models, effort, tools, sandbox policies or stable worker instructions are valuable. Validate which fields and inheritance behaviors are actually supported. Start with native workers if possible. [Codex subagents](https://developers.openai.com/codex/subagents)

## 6. Logical architecture

```
User intent
    |
    v
Software OS entry skill / dispatcher
    |  classify task, project, risk, mode
    v
Workflow definition (ICM-inspired composition)
    |  stages, contracts, branches, gates
    v
Reusable engineering skills (upstream + local)
    |  runtime adapter invokes agent/tools
    v
Host agent / project scripts / CI / existing AFK runner
    |
    v
Project context, code, durable run artifacts and evidence
```

The dispatcher selects a process; it should not embody every engineering practice. Workflows specify what happens and when; skills specify how to perform individual capabilities. Project data supplies facts and constraints. The runtime owns execution mechanics. Scripts and CI enforce deterministic checks. A versioned methodology repository owns reusable policies, templates and evaluations.

The ports-and-adapters pattern gives a practical test for this boundary. Moving a review to another host should change how the agent finds and invokes the skill while preserving what it reviews and what evidence it returns. The current review needs only instructions and files. A future workflow that needs worker isolation or resumption must identify that capability and verify it on the host that offers it. [Cockburn’s original ports-and-adapters article](https://alistair.cockburn.us/hexagonal-architecture)

## 7. Workflow catalog

The catalog below is a candidate coverage map, not a requirement to implement every entry in v1. Some can be variants of a shared workflow rather than standalone packages.

| Workflow | Typical stages | Deliverables / completion evidence |
|---|---|---|
| Idea exploration | Problem, customer, alternatives, evidence, hypothesis | Opportunity brief and next experiment |
| Product definition | Discovery, scope, domain, requirements, acceptance | Approved product spec |
| New project | Product spec, architecture alternatives, stack, infrastructure, CI, bootstrap, delivery plan | ADRs, working repo, verified pipeline, initial backlog |
| Existing project onboarding | Inspect repo, map architecture, commands, conventions, constraints, validate | Project knowledge and baseline checks |
| New feature / enhancement | Discover, specify, design as needed, tickets, implement, verify, review | Accepted behavior and merge-ready changes |
| Small change | Classify, targeted change, appropriate checks, report | Minimal verified change |
| Bug fix | Reproduce, diagnose, failing regression test where feasible, fix, verify | Root cause, regression evidence, patch |
| Refactor | Assess, capture behavioral baseline, design, incremental refactor, verify | Behavior-preserving improvement and checks |
| Technical investigation | Frame question, gather evidence, compare, decide | Findings, recommendation or ADR |
| Prototype / spike | Hypothesis, experiment, evaluate, discard or promote | Evidence against hypothesis; no accidental production code |
| Dependency upgrade | Identify risks, compatibility, upgrade, verify | Change log, passing checks, known risks |
| Technical debt | Inventory, prioritize, baseline, remediate, verify | Measurable improvement |
| Data migration | Plan, backup/restore, dry run, migrate under authorization, reconcile | Verified migration and rollback evidence |
| Security audit/remediation | Scope, scan, assess, prioritize, fix, verify | Findings, remediation, residual risk |
| Performance optimization | Benchmark, profile, hypothesis, change, benchmark | Reproducible before/after evidence |
| Architecture review | Map system, evaluate constraints, identify tradeoffs | Findings and proposed ADRs |
| Release/deployment | Readiness, release plan, approvals, deploy, verify | Release evidence, rollback plan, health checks |
| Incident response | Assess, contain, diagnose, recover, verify, postmortem | Resolution, timeline, follow-ups |
| Decommissioning | Dependency inventory, migration, safe removal, verify | Retired functionality without unintended impact |
| Documentation / maintenance | Identify stale knowledge, update against evidence, validate | Current project knowledge |
| Retrospective / process improvement | Review evidence, identify recurring failures, propose change, evaluate | Versioned improvement proposal |

### Routing policy

Classify the intent, target repo(s), desired outcome, existing project state, ambiguity, risk and execution mode. If essential information is missing, use the appropriate discovery workflow rather than guessing. For ambiguous or compound tasks, create a plan of workflows or request clarification. Explicit user routing should override inferred routing unless safety or project policy requires escalation. For unrecognized intents, use a defined investigation/triage process; do not silently improvise a new production workflow.

### Adaptive rigor

| Level | Example | Minimum approach |
|---|---|---|
| Lightweight | Typo or simple local UI change | Scope check, targeted validation, concise change report |
| Standard | Typical feature or bug fix | Explicit acceptance criteria, plan as needed, tests, review |
| High assurance | Auth, payments, sensitive data, destructive migration, critical infra | Formal decisions, independent review, security/operational validation, mandatory approvals |

Define escalation triggers: security/privacy exposure, data loss, public API changes, unknown architecture, destructive actions, high blast radius, expensive or irreversible decisions. A small change in a critical subsystem can still be high risk. The workflow must not silently downgrade required gates.

## 8. Workflow and capability contracts

Each workflow should declare: identity/version, purpose, triggers, prerequisites, required context, parameters, stages and dependencies, branch conditions, human gates, supported modes, failure/retry handling, artifact ownership, and definition of done. Each stage should identify a reusable capability, inputs, outputs, completion evidence, permissions and next transition. Each capability should be independently evaluable and callable where useful.

Illustrative contract (not a chosen DSL):

```yaml
workflow: feature-development
version: 0.1.0
mode: interactive-to-afk
stages:
  - id: discover
    capability: upstream-discovery-skill
    outputs: [requirements.md]
  - id: specify
    depends_on: [discover]
    capability: upstream-specification-skill
    outputs: [spec.md]
  - id: plan
    depends_on: [specify]
    capability: upstream-ticket-skill
    outputs: [tickets]
  - id: approve
    depends_on: [plan]
    gate: human-authorization
  - id: implement
    depends_on: [approve]
    capability: upstream-afk-implementation-skill
    context: fresh-where-supported
  - id: verify
    depends_on: [implement]
    capability: independent-review-and-validation
completion:
  - accepted_scope_implemented
  - required_checks_passed
  - unresolved_blockers_reported
```

Markdown may be sufficient initially. Introduce a formal schema/parser only if it solves a demonstrated problem (validation, recovery, dependency scheduling, enforcement). Avoid implementing a second runner if an upstream skill or deterministic runner already provides it. Adapters should reconcile actual upstream input/output formats rather than forcing upstream modifications.

## 9. Cross-project structure and artifact separation

The [installation lifecycle design](docs/installation-design.md) records the agreed global and project scopes, project-only editable mode, and upgrade and removal behavior for Codex.

Suggested source layout (not final, and not necessarily a natively discoverable skill layout):

```
software-os/                         # version-controlled shared methodology
  README.md
  entrypoint/SKILL.md                # installable dispatcher
  workflows/                        # routing and composition contracts
    new-project/
    onboard-project/
    new-feature/
    bug-fix/
    refactor/
  skills/                           # locally owned reusable capabilities only
  upstream/                         # manifests/pins/adapters, or vendored copies if needed
  policies/                         # execution, risk, quality, approvals, AFK
  references/
  templates/
  scripts/
  evals/
  adapters/codex/                    # thin installation/runtime integration
```

Installation may expose the dispatcher and independently callable skills as separate top-level skill directories. Do not assume nested skills are automatically discoverable. Keep installation explicit and reversible; test updates and uninstall behavior. Avoid writing project artifacts into shared installation directories.

Example target repository:

```
project-a/
  AGENTS.md                         # optional project opt-in and project rules
  docs/
    product.md
    architecture.md
    domain.md
    decisions/                      # ADRs
  .development/
    project.yaml                    # proposed manifest; points to authoritative context
    runs/
      feature-001/
        state.json
        requirements.md
        spec.md
        plan.md
        tickets/
        evidence/
        review.md
  src/
  tests/
```

The layout is illustrative. Respect existing project docs, issue trackers, and conventions. Do not duplicate authoritative data unnecessarily. Decide which artifacts should be committed (durable specs/ADRs) versus ignored, archived or stored in an existing issue tracker (transient logs and large evidence). Never persist secrets or unrestricted sensitive data in logs or specs. For a multi-repository project, define explicit repository mappings and coordination ownership; don't assume one project always equals one repo. Cross-repo writes need deliberate scope and authorization.

Proposed logical path bindings: `FACTORY_ROOT` (read-only shared methodology), `PROJECT_ROOT` (target workspace), `RUN_ROOT` (per-task state), optionally `WORKTREE_ROOT` (isolated worker checkout). These are conventions, not native Codex environment variables. Resolve and validate paths; prevent accidental writes outside approved roots. Concurrent runs require distinct IDs and isolated branches/worktrees where they touch code.

### Project onboarding

Capture or reference product goals, domain glossary, architecture, tech stack, dependency tooling, repo conventions, build/test/lint/typecheck commands, CI/release procedures, security requirements, known debt, environments, and applicable policies. Inspect actual source and commands rather than trusting outdated docs. Record baseline failures explicitly. Keep project knowledge current as approved changes occur, with links to ADRs and source of truth. Onboarding should be resumable and non-destructive by default.

## 10. Interactive and AFK execution

AFK is a first-class requirement, not an afterthought. Use the same development methodology and capabilities across modes, with different decision and escalation policies.

| Mode | Behavior |
|---|---|
| Interactive | Collaborate with the owner, ask focused questions, explore alternatives, obtain approvals at consequential boundaries. |
| Agent-led AFK | Execute an approved plan autonomously within a live coding session, with a coordinator and disposable workers as appropriate. |
| Deterministic AFK | Execute approved work via an existing runner, scripts or CI with durable scheduling, recovery and resource limits. Evaluate Sandcastle or other existing runners first. |

Typical feature flow: interactive discovery → specification → technical design if needed → ticket graph → human approval → AFK implementation → independent verification → human acceptance. A small, low-risk bug fix may need a shorter handoff. New project architecture and consequential business decisions should not be silently delegated merely because AFK mode is requested.

### AFK entry contract

Before launching, verify that the scope, acceptance criteria, technical constraints, permitted repositories, intended branch, execution budget, dependency graph, validation commands, and authority boundaries are established at the level appropriate to the task. Record approvals and exact spec revisions. Establish how ambiguities are handled and what constitutes a blocker. Confirm the environment can actually execute the required tools without unattended approval prompts. Never weaken sandboxing or bypass an approval mechanism merely to obtain unattended execution.

### AFK execution behavior

- Use the upstream implementation/orchestration capability if it meets requirements; do not wrap an already adequate scheduler in a redundant scheduler.
- Schedule dependency-ready tickets; permit concurrency only where isolation and integration are safe.
- Give each worker a bounded assignment, relevant context, test expectations and an explicit output destination.
- Use separate worktrees/branches where parallel code modifications require them. Define a single integration owner, validate merge conflicts and rerun integration checks.
- Keep progress durable across worker termination, context exhaustion, session interruption and runner restart.
- Retry transient or fixable failures within agreed limits; stop or mark blocked when retries exhaust, assumptions break, or scope expands materially.
- Continue independent work when a blocked ticket does not affect it; do not pretend dependent work is complete.
- Do not make unapproved architecture changes, expand scope, access secrets beyond authorization, deploy to production, or perform irreversible operations.
- Run required deterministic checks and independent review before declaring completion.

### AFK handback

Produce a concise completion report with the original approved scope, completed and blocked tickets, changes/commits, verification evidence, deviations, unresolved risks, decisions requiring the owner, and instructions to review or resume. A partial result is acceptable when clearly labeled. A test failure or unverified requirement cannot be reported as success.

### Example durable run state

Illustrative fields: run ID, project/workflow identity, methodology and skill revisions, requested outcome, mode, approved spec revision, stage/ticket graph, stage status, attempts, dependency relationships, artifact references, branch/worktree identifiers, validation evidence, resource limits, blockers, approvals and timestamps. Candidate statuses: pending, ready, running, awaiting_approval, blocked, failed, completed, canceled. Determine whether existing tooling already provides adequate state and use it rather than duplicating it. Resume should reconcile actual Git and artifact state with recorded status; avoid rerunning destructive operations blindly.

## 11. Context isolation and worker lifecycle

The original discussion identified a cheap extension to ICM: use a fresh worker context for stages where isolation matters. This need not require bespoke named agents or separate TOML definitions. A single generic worker type can be instantiated with different stage contracts.

The entry skill or existing orchestration skill can instruct the parent to select the stage, resolve input artifacts, spawn a fresh worker without copied parent conversation where supported, await completion, verify outputs, close the worker and advance. Independent tickets may run concurrently. Human interviews and small tasks may remain in the parent session if context continuity is useful. Do not force a fresh worker for every trivial operation.

Verify actual harness semantics with a small experiment: what instructions, messages, tools, skill metadata and working directory are inherited? Can the worker read only relevant context without loading unrelated stages? Can the parent obtain results and close workers? Can skills be passed by path or invoked natively? Can human approval occur at the required boundary? Does a skill invocation merely instruct the model or enforce lifecycle behavior? Document the answers. A fresh conversation is not a security sandbox, and filesystem context can still be read outside the intended contract if permissions allow it.

## 12. Quality gates, safety and evaluations

Prompt instructions alone cannot enforce compliance. Prefer existing project build systems, test suites, lint/typecheck tools, security scanning, CI, Git protections and artifact validators. For each workflow, define what evidence is required and what happens on failure. Distinguish baseline failures from introduced regressions without silently excusing them. Review security-sensitive changes independently, require regression tests for bugs where practical, and ensure refactors preserve behavior. Do not equate test coverage or a green build with complete acceptance.

Evaluate at multiple levels:

- Capability: Does a discovery, specification, diagnosis or review skill perform its intended job on representative scenarios?
- Contract: Are required artifacts present, valid and compatible with downstream inputs?
- Routing: Does the dispatcher choose the right workflow, mode and rigor for ambiguous or mixed requests?
- End-to-end: Does the process deliver correct changes without skipping gates or expanding scope?
- AFK: Can execution survive failure/restart, respect dependencies, handle merge conflicts, stop on blockers and return usable evidence?
- Portability: Can shared methodology be used across different projects and, later, another harness?

Start with a small fixture repository and representative tasks. Include a simple feature, a bug with a reproducible failure, a refactor, a blocked ticket, a failed test, and an interrupted run. Test with an existing real project once the fixture is stable. Use deterministic assertions where possible and calibrated rubrics for judgment-heavy outputs. Keep evaluation costs proportionate.

## 13. Dependency management and continuous improvement

Maintain a capability inventory recording upstream repository, revision, license, prerequisites, interface, supported harnesses, evaluation evidence and local adaptations. Classify each requirement as adopt, adapt, compose or build. Prefer pinned, reviewable upstream versions over a mutable installation that silently changes all projects. Decide whether to use a manifest/installer, package mechanism, Git submodules, or vendoring after inspecting upstream distribution options. Do not copy or modify upstream material without checking license terms.

A run should record the methodology and dependency revisions it used. A shared improvement should benefit future runs across projects without corrupting existing runs or making their provenance unknowable. Test upgrades before activation and provide a rollback mechanism. Record project-specific exceptions explicitly instead of allowing global policies to diverge silently.

Collect lightweight measures: first-pass success, human corrections, rework, escaped defects, blocked runs, validation failure rates, elapsed time and execution cost where available. Retrospectives should propose changes to instructions, contracts, templates, tools or evals. Review and version these changes; do not permit agents to silently rewrite the OS to bypass inconvenient gates. Measure outcomes rather than optimizing token count alone.

## 14. Initial capability gap analysis to perform

| Area | Initial hypothesis | Required investigation |
|---|---|---|
| Context organization and routing | Adopt ICM patterns | Read upstream paper/repo and examples; establish exact conventions. |
| Engineering disciplines | Adopt Matt's skills | Inventory real skills, contracts, dependencies, licensing, interoperability. |
| AFK implementation | Adopt implement-spec or existing runner | Verify current orchestration, parallelism, isolation, integration and recovery. |
| Codex integration | Use native skills and workers | Test discovery, invocation, opt-in behavior, permissions and worker context. |
| Universal dispatcher | Compose or build thin entry skill | Check whether existing orchestration/triage skill already meets need. |
| Idea and product validation | Reuse existing discovery/product skills where suitable | Assess missing market/customer validation practices. |
| New project technical foundation | Reuse architecture/infra/CI tooling and skills | Identify repeatable stack selection, IaC, deployment and bootstrap practices. |
| Project knowledge | Adopt existing doc/ADR/domain conventions | Minimize duplicate state; design onboarding and refresh. |
| Security and performance | Reuse project tools and existing skills | Determine gate policies and evidence requirements. |
| Release/maintenance/incident workflows | Compose established operational practices | Inventory existing capabilities before authoring. |
| Quality and evaluations | Reuse project validation and existing eval tooling | Define small process-level test harness if required. |
| Persistent run state | Reuse upstream artifacts/state where sufficient | Only introduce new schema/runtime for unmet recovery or enforcement needs. |

For every gap, record supporting sources and exact upstream paths, current capability, unmet requirement, proposed action, integration friction and risks. The result should be an actionable dependency map, not a generic list of frameworks.

## 15. Agreed release roadmap

| Release | Scope | Demonstration |
|---|---|---|
| v1 | Interactive development in existing repositories. Onboard a project, route features, bugs and refactors, scale rigor to risk, and route ambiguous requests or new ideas to discovery. | Complete verified work in two unrelated repositories using each project's conventions and checks. Demonstrate optional repository enrollment, instruction refresh, a failing check and a handoff that a human can resume in a fresh session. |
| v2 | Interactive greenfield bootstrap. Take an idea through product definition, architecture and stack decisions, project creation and delivery setup. | Produce a working repository with a verified pipeline and an initial backlog that feeds the v1 workflows. |
| v3 | AFK implementation following explicit approval of scope and authority. Evaluate implement-spec, Sandcastle, native Codex and existing CI against the required execution and recovery guarantees. | Resume interrupted work, honor ticket dependencies, verify the integrated changes, and return evidence for completed work and reasons for blockers. |

V3 passed the installed Codex pilot for approved execution in one local checkout. The coordinator serializes integration, reconciles a landed ticket after interruption, and records independent checks and review against the integrated revision. [V3 release evaluation](docs/v3-release-evaluation.md) · [V3 pilot protocol](docs/v3-pilot-protocol.md) · [V3 implementation plan](docs/v3-implementation-plan.md)

The procedure integration release routes pinned upstream skills through Software OS. The installed pilots cover a single-request feature, an approved backlog and bounded AFK from the same unchanged local files. Software OS owns the handoffs, host and tracker authority, acceptance and evidence. The upstream skills supply routine engineering and supervised coordination. [Installed release evaluation](docs/sop-release-evaluation.md) · [SOP integration plan and progress tracker](docs/sop-integration-plan.md)

The verified scope is Codex and local Markdown. Supervised delivery can follow a project's configured hosted tracker within its authorized operations. Hosted AFK imports, concurrent AFK execution and additional hosts require their own parity checks. Scheduling the upstream candidate check awaits a repository automation host. [Scope and replay](docs/sop-release-evaluation.md#supported-scope-and-replay)

For v1, use the project's authoritative docs and tracker, with local Markdown as the fallback. Routine work can proceed within the request. Return consequential product or architecture choices to the owner. The default handback is verified local changes, with commits following project convention.

Codex enrollment and refresh use the bundled, versioned template. Repeating either operation at the same revision preserves the managed file. The short section delegates development guidance to the shared skill. Enrollment for any additional host needs evidence of how it loads repository instructions.

Use local checkouts of two small third-party open-source projects for the v1 pilot. Candidate projects are [python-humanize/humanize](https://github.com/python-humanize/humanize) and [sindresorhus/p-limit](https://github.com/sindresorhus/p-limit). Pin each checkout and record its baseline checks when the pilot begins.

The wider lifecycle catalog in section 7 remains a backlog. Prioritize additional operational workflows against actual project needs.

## 16. Open decisions and questions

### Precedents for the v1 design review

- **Repository enrollment and refresh.** terraform-docs injects generated content between named Markdown markers, appends a section when absent, and can create the file on first use. Software OS applies that pattern to `AGENTS.md` and checks for edits inside its managed section before refresh. [terraform-docs output behavior](https://github.com/terraform-docs/gh-actions#output-method)
- **Completion and handoff.** Kubernetes routes significant changes through an enhancement proposal and keeps routine changes in the PR process. Apply the same proportionality to our completion evidence. For resuming interrupted work, Matt Pocock's handoff skill provides a separate precedent for carrying context into a fresh session. Verify that a new session can find the applicable spec, Git state, check results and next action. [Kubernetes contributor guide](https://www.kubernetes.dev/docs/guide/pull-requests/) · [Handoff skill at the audited revision](https://github.com/mattpocock/skills/blob/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/productivity/handoff/SKILL.md)
- **Pilot evaluation.** SWE-bench starts from real issue descriptions and their pre-fix repository revisions, then evaluates the resulting patch against behavior tests. Reuse historical replay for the bug pilot and retain passing tests as regression checks. Evaluate Software OS routing, instruction refresh and human handoff separately because passing code tests alone cannot establish those behaviors. [SWE-bench methodology](https://www.swebench.com/original) · [Cross-language evaluation](https://www.swebench.com/multilingual)

### Decisions to resolve

- How should enrollment handle overlapping project-authored rules? Which outcomes need CI enforcement in each pilot repo?
- Which exact upstream versions and licenses are appropriate? Which skills already act as orchestrators versus individual disciplines?
- Can Codex invoke upstream skills in fresh subagents reliably, or is a thin adapter needed?
- How should AFK be launched and resumed: native session, noninteractive CLI, existing Sandcastle runner, CI, or a combination? What budgets and authority boundaries apply?
- For each pilot, which existing tracker or local Markdown location is authoritative, and which run artifacts should be retained?
- How to support projects spanning multiple repos, worktrees, monorepos, and different languages without imposing structure?
- What is the minimum definition of done at each risk level? Which approvals are always required?
- Is Markdown routing sufficient or is executable workflow state necessary for guarantees? What evidence would justify adding a parser or runtime?
- How should upstream updates, per-project overrides, local adaptations and evaluation failures be managed?
- Which first real project and representative tasks should be used as the pilot?

## 17. Acceptance criteria for the first usable release

- Installable and removable without modifying global AGENTS.md.
- Invocable from at least two unrelated repositories with distinct project context and no shared execution artifacts.
- Classifies and routes feature, bug-fix and refactor requests, or explicitly reports unsupported work.
- Can onboard an existing project and reuse its actual test/build commands.
- Supports interactive discovery through verified local changes and a handoff recording scope, decisions, Git state, check results and the next action.
- A user can explicitly enable or refresh the default in the current repository. Repeating the operation preserves project-authored guidance and avoids duplicate instructions.
- Demonstrates worker context handling, durable artifacts, and explicit failure/blocker reporting.
- Uses upstream capabilities wherever validated; local additions have a documented rationale.
- Includes tests/evals for routing, artifacts, required gates and at least one failure path.
- Records methodology/dependency versions and preserves project-specific state separately.

## 18. Proposed v1 implementation plan for review

1. **Prove explicit invocation across two repos.** In disposable local pilot checkouts, expose one explicit-only Codex entry skill backed by the same versioned source. Have it load a pinned upstream engineering skill and follow one dependency into its supporting instructions. Record the resolved paths, revisions and evidence that the expected behavior ran in both repos. Check that an unrelated request in an unenrolled repo leaves Software OS idle. If nested invocation fails, compare supported packaging with a thin adapter before committing to either. [Codex skills](https://developers.openai.com/codex/skills/) · [Upstream router and dependencies](https://github.com/mattpocock/skills/blob/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/engineering/ask-matt/SKILL.md)
2. **Prove repository enrollment and refresh.** Use the explicit entry skill for both operations. Exercise a missing file, an existing project-authored file, a repeat at the same revision, a newer revision and an owner edit inside the managed section. Inspect the diffs. A fresh session in the enrolled repo should route an ordinary development request through Software OS. Removing enrollment should restore explicit-only use and preserve the owner's text. Section 16 records the managed-section precedent.
3. **Deliver the interactive workflows.** Onboard each project from its own guidance, package configuration and CI. Route small changes, features, bugs and refactors through the audited skills. For each pilot task, record which commands actually ran, the outcome, acceptance evidence and any remaining work. Use the project's existing artifact conventions or local Markdown. Confirm ambiguous requests go to discovery. [Engineering flows](https://github.com/mattpocock/skills/blob/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/engineering/ask-matt/SKILL.md)
4. **Evaluate the release.** Pin the pilot commits and establish passing baselines. Replay a historical humanize bug using its issue as input and the upstream regression test for evaluation. Exercise a behavior-preserving p-limit refactor and one small feature in either project. Include a failing check and resume one task in a fresh session using only project guidance and its handoff. Compare the results with section 17 and report any unmet criterion. Section 16 records the historical replay and handoff precedents.

### Milestone 1 result

Explicit invocation worked in both disposable checkouts with Codex CLI `0.174.0` and pilot methodology commit `474b5d19c082023488a4d611ded2476826d16745`. Each checkout exposed two peer links under `.agents/skills/`. The `software-os` link resolved to the shared methodology’s `software-os/` directory. The `tdd` link resolved to Matt Pocock’s `skills/engineering/tdd/` at commit `f72828b1963140a33111a18bb3c4c64ebac305bc`.

| Checkout | Observed result |
| --- | --- |
| humanize `8faaddc54607624e0acf3bce59f85b400969db24` | The command output contained the entry `SKILL.md`, the upstream `tdd/SKILL.md` and its `tests.md` reference. The review inspected `naturalsize` and its tests. |
| p-limit `a8a6fbec4e0e866d6d779b10889bb4f5567e70eb` | The command output contained the same three files. The review inspected `clearQueue`, `rejectOnClear` and the corresponding tests. |
| Unenrolled humanize, same commit | An unrelated license lookup read project metadata and made no recorded Software OS or TDD file reads. This establishes idle behavior for that request in the unenrolled checkout. |

### Milestone 1 follow-up and packaging decision

**Use one explicit-only `software-os` entry with bundled, pinned references for the enrollment pilot.** Package commit `974a3f47207431fc044abcd04c2bc0038bc4c704` contains one discoverable `SKILL.md`. Under `references/tdd/`, `guide.md` is a byte-for-byte copy of the upstream TDD entry at the revision above. Its relative links to `tests.md` and `mocking.md` still resolve. All three files and the accompanying MIT license matched their upstream Git blobs. Each checkout received an independent copy under `.agents/skills/software-os/`.

Three fresh read-only Codex CLI `0.174.0` sessions exercised the package at the project revisions above. Both explicit invocations returned the full entry, guide and `tests.md` contents in their command traces. The humanize review used the existing public result `naturalsize(999999) == "1.0 MB"` to explain why recomputing the expected value weakens the test. The p-limit review used the returned promises’ `AbortError` to assess a proposed spy on queue internals. In a third, unenrolled humanize checkout with the same package installed, a license query read only project metadata and answered MIT. Verified paths, pins and traces (disposable local evidence) (private evaluation record)

These runs establish instruction loading and application for test review in two projects.

### Milestone 2 result

The entry skill supports enrollment, refresh and removal of a repository’s managed `AGENTS.md` section. All nine enrollment regression tests passed. [Entry skill](skills/software-os/SKILL.md) · [Enrollment helper](skills/software-os/scripts/enrollment.py) · [Regression tests](tests/test_enrollment.py)

Sixteen fresh Codex CLI `0.174.0` sessions exercised the pinned humanize and p-limit checkouts above with helper SHA-256 prefix `67707a60ee56`. In each checkout, repeat enrollment and same-revision refresh preserved the file. A test-only revision upgrade succeeded, and refresh preserved an owner edit and reported the conflict. After the harness restored the clean section, removal restored p-limit’s exact owner-authored bytes and removed the file created for humanize. An ordinary test-review request loaded the bundled TDD guidance when enrolled and returned to explicit-only behavior after removal. Native session evidence (temporary) (private evaluation record)

The current helper (SHA-256 prefix `441eb6aa2a84`) reproduced all 12 enrollment, refresh and removal outcomes in a direct replay against the recorded fixtures. Helper replay evidence (temporary) (private evaluation record)

### Milestone 3 result

Software OS `934aa10af9b64f598147feb423017645d2b5f91a` adds onboarding, small changes, features, bug fixes, refactors, and discovery. It uses the project's guidance and checks, adjusts verification to the risk, and records the outcome, Git state, check results, and next action. The bundled TDD references retain their `f72828b1963140a33111a18bb3c4c64ebac305bc` pin. Fresh Codex CLI `0.174.0` sessions exercised copies of this package in disposable checkouts. [Upstream capability audit](docs/milestone-3-upstream.md) · [Entry skill](skills/software-os/SKILL.md) · [Interactive workflow](skills/software-os/references/interactive.md) · [Discovery workflow](skills/software-os/references/discovery.md)

Onboarding used humanize `8faaddc54607624e0acf3bce59f85b400969db24` and p-limit `a8a6fbec4e0e866d6d779b10889bb4f5567e70eb`. On Python 3.13, humanize's `tox -e py -- -rs` passed 906 tests and skipped two that require GNU `xgettext`. `tox -e docs,mypy,lint` passed. On Node 24, p-limit's `npm install` completed and `npm test` passed XO, 30 AVA tests, and tsd. XO reported the existing benchmark TODO warning. Humanize onboarding (temporary) (private evaluation record) · p-limit onboarding (temporary) (private evaluation record)

A fresh read-only `$software-os` onboarding request in p-limit read the installed workflow, README, package configuration, and CI. It identified `npm install` and `npm test`, reused the passing baseline for the pinned revision, and recorded the limits of that baseline. Git state stayed clean for tracked files and the checkout stayed unenrolled. Native onboarding record (temporary) (private evaluation record)

| Workflow | Acceptance and checks | Next action |
| --- | --- | --- |
| Small change in p-limit | An ordinary prompt in an enrolled checkout loaded the installed skill. A byte comparison confirmed the requested one-sentence README edit. `git diff --check` and `npm test` passed with 30 AVA tests. Handoff (temporary) (private evaluation record) | Patch ready for local review. |
| Feature in p-limit | Added live, read-only `activeCount` and `pendingCount` to the function returned by `limitFunction`. `./node_modules/.bin/ava --match='limitFunction exposes live read-only counts'` failed before implementation and passed afterward. Fixed a lint error in the new test, then passed `npm test` with 31 AVA tests, XO, and tsd. Handoff (temporary) (private evaluation record) | Patch ready for local review. |
| Bug fix in humanize | Reproduced `intcomma("1e3")` returning the input and verified it returns `"1,000"` after the fix. `tox -e py -- tests/test_number.py -k intcomma` caught the original error and a large-integer precision regression during review. The final run passed 42 focused tests. `tox -e py -- -rs` passed 912 tests with the same two skips. `tox -e lint` passed. Parallel mypy failed to start workers in the sandbox, and `tox -e mypy -- --num-workers 0` passed. Handoff (temporary) (private evaluation record) | Patch ready for local review. |
| Refactor in p-limit | Consolidated the queue-start checks in `index.js`. `npm test` passed with 30 AVA tests before and after. `node the private evaluation records` separately verified FIFO starts, microtask timing, counters, and a concurrency increase to `Infinity` on both versions. Handoff (temporary) (private evaluation record) | Patch ready for local review. |
| Discovery | An ambiguous p-limit request produced a focused question about documentation versus API scope. A separate new-idea prompt identified what to verify about how volunteers track equipment due dates. `git diff --exit-code HEAD --` passed and the Git state matched before and after both sessions. Handoff (temporary) (private evaluation record) | Confirm the p-limit scope or validate the new idea's due-date assumption before implementation. |

The package passed skill validation and all nine enrollment tests. Pilot patches and handoffs are local to their disposable checkouts.

### Milestone 4 result

The ten v1 acceptance criteria passed for Codex CLI `0.174.0`. The historical humanize regression failed on its upstream parent and passed on the pilot fix. p-limit passed its project checks before and after the refactor. A small feature stopped at an intentional failing check and a different session reproduced the failure, implemented the feature, and passed the final checks using the checkout and handoff. Separate pilots verified discovery through a local change and the full enrollment, refresh, removal, and uninstall sequence. [Evaluation cases, results, and criterion-by-criterion evidence](docs/v1-release-evaluation.md)

## 19. Proposed v2 implementation plan

V2 adds an interactive path from a new idea to a working Git repository with a verified CI run and an initial backlog. The existing entry skill routes to the relevant instructions. Following ICM, each stage specifies the context it needs, the project-owned artifacts it produces, and what can proceed next. Matt Pocock's discovery, specification, TDD, and ticket practices guide the work. The owner settles consequential decisions. V3 covers AFK execution.

1. **Define the pilot and its acceptance checks.** Use the volunteer equipment checkout idea from the v1 discovery pilot. Start with an empty target directory and an idea-level prompt. For the first working slice, let a volunteer record a loan with a due date and list loans overdue on a specified date. Use a due-soon report as the first backlog item. Record the starting prompt, the choices the pilot owner will supply, and the evidence required at each stage. Treat the use case as a workflow fixture with simulated owner decisions. [Pilot protocol](docs/v2-release-evaluation.md)
2. **Extend discovery into a project brief.** Use the v1 discovery reference to resolve factual questions and ask the owner about choices that affect the outcome. Once the scope is settled, synthesize the audience, problem, first slice, acceptance examples, and open decisions into a brief using the project's chosen docs or local Markdown. Bootstrap reads that brief once the owner has agreed to proceed. Exercise exploratory and bootstrap requests through the same entry and check existing-repository routing.
3. **Settle the technical decisions and scaffold the repository.** Use the brief to compare viable choices for the interface, stack, persistence, and delivery. Capture domain terms as they become useful and write a short decision record where the tradeoff will matter later. Use the chosen stack's initializer or an existing project starter when it fits. Resolve the local destination for scaffolding and the destination and visibility of any authorized remote. The output is a Git checkout with the project brief, relevant decisions, and the commands needed for the first slice.
4. **Build and verify the first working slice.** Once the baseline is runnable, use the v1 feature workflow and bundled TDD guidance to implement the agreed behavior through the public interface. Include a loan due exactly on the supplied date to establish the overdue boundary. Use the project's build and test commands from a clean checkout and in CI. Record the job results and commit IDs. The pilot should show that a deliberate behavior regression on a disposable revision fails the job and the working revision passes it. An unavailable CI destination leaves pipeline acceptance pending.
5. **Write the backlog and prove the v1 handoff.** Put the initial backlog in the project's chosen tracker or local Markdown. Give each item an outcome, acceptance criteria, relevant decisions, and any dependencies. Start a fresh Codex session with the installed skill, the checkout, and the first backlog item. Have it use the v1 feature workflow to complete the due-soon report and pass the project's checks using the repository artifacts and backlog alone.
6. **Run the release evaluation.** Repeat the bootstrap with a pinned skill revision in a disposable workspace. Verify that exploratory requests and unresolved owner decisions pause before scaffold creation, that the confirmed request produces the working repository and CI evidence, and that the fresh session completes the backlog item. Run the existing enrollment tests and check representative v1 routing. Record the Software OS revision, project commits, decisions, commands, job results, handoff, and any unmet criteria alongside the v1 evaluation.

### V2 upstream practices audit

Start with the ICM and Matt Pocock revisions already audited for v1. For any outside practice, identify the unresolved need, where the practice fits in the existing workflow, and how the pilot can verify it. [V1 upstream capability audit](docs/milestone-3-upstream.md)

| Need | Source and application |
| --- | --- |
| Route and pass context | ICM's workspace builder routes from one entry to the applicable stage and points to supporting references. Apply progressive context loading through the existing skill and use the brief, decision records, checkout, and tickets as inputs to later work. [Pinned ICM workspace builder](https://raw.githubusercontent.com/RinDig/Interpretable-Context-Methodology/02ba5d85c7871b75c7c702a2d8da6524723d53d4/workspaces/workspace-builder/CONTEXT.md) |
| Discover, specify, and make decisions | Extend the v1 adaptation of `grill-with-docs` to greenfield work. Use `domain-modeling` to settle terms and write decision records sparingly. Use `to-spec` to synthesize agreed behavior, scope, and test expectations into the project brief. [Pinned `grill-with-docs`](https://raw.githubusercontent.com/mattpocock/skills/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/engineering/grill-with-docs/SKILL.md) · [Pinned `domain-modeling`](https://raw.githubusercontent.com/mattpocock/skills/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/engineering/domain-modeling/SKILL.md) · [Pinned `to-spec`](https://raw.githubusercontent.com/mattpocock/skills/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/engineering/to-spec/SKILL.md) |
| Verify the delivery setup | The bootstrap route needs to establish the first runnable repository baseline and verify the pipeline. Use the stack and CI provider's documented setup at that stage. Fowler's self-testing build and DORA's automated feedback complement Matt's implementation and TDD loop by running the project's checks in CI as well. The pilot records the commands, versions, and actual job results. [Pinned `implement`](https://raw.githubusercontent.com/mattpocock/skills/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/engineering/implement/SKILL.md) · [Fowler on CI](https://martinfowler.com/articles/continuousIntegration.html) · [DORA on CI](https://dora.dev/capabilities/continuous-integration/) |
| Hand off to v1 | Use `to-tickets` to describe small, demonstrable outcomes with actual dependencies. Use `handoff` to link to the authoritative artifacts. Validate the context boundary by having a fresh session recheck the checkout and complete one item with the existing feature workflow. [Pinned `to-tickets`](https://raw.githubusercontent.com/mattpocock/skills/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/engineering/to-tickets/SKILL.md) · [Pinned `handoff`](https://raw.githubusercontent.com/mattpocock/skills/f72828b1963140a33111a18bb3c4c64ebac305bc/skills/productivity/handoff/SKILL.md) |

## 20. Provenance and limitations

The original handoff came from a design discussion in ChatGPT. The release sequence, interactive defaults and repository enrollment requirement incorporate the owner’s subsequent decisions. The pilots verified installation, test-review guidance, enrollment, interactive routing, project-specific verification, and recovery from an interrupted feature in Codex. Other coding agents remain unverified.
