"""Verify the integrated revision and report the evidence for an approved run."""

import hashlib
import json
import os
from pathlib import Path
import re
import stat
import sys
from tempfile import NamedTemporaryFile

from afk import GITHUB_TICKET_MARKER, PreflightError, offline_environment, require_fields, unique_fields
from afk_coordinator import CoordinationError, direct_ref_tip
from afk_worker import (
    PROFILE,
    SCRATCH,
    CodexAdapter,
    WorkerError,
    create_worktree,
    local_git,
    read_trace,
    run_process,
    subprocess_environment,
    write_receipt,
)


EVIDENCE_ERRORS = (CoordinationError, PreflightError, WorkerError, OSError, ValueError)
REVIEW_FIELDS = {"revision", "verdict", "summary", "blockers"}
CI_FIELDS = {"revision", "job_id", "argv", "exit_code"}
GITHUB_METADATA = re.compile(
    r"### Metadata\n\n(?P<fence>~{3,})json\n(?P<metadata>.*?)\n(?P=fence)\n", re.DOTALL,
)


class CodexReviewer(CodexAdapter):
    """Review in a fresh thread whose command tools have read-only access."""

    def profile_args(self):
        return [
            "-c", f'permissions.{PROFILE}.filesystem={{":root"="read"}}',
            "-c", f"permissions.{PROFILE}.network.enabled=false",
        ]

    def prove_read_only(self, worktree, scratch, artifacts, patch, deadline):
        sentinel = scratch / "review-sentinel"
        sentinel.write_bytes(b"unchanged\n")
        command = [
            "/bin/sh", "-c", 'test -s "$1" || exit 1; if (: >> "$2"); then exit 2; fi',
            "review-sandbox-probe", str(patch), str(sentinel),
        ]
        argv = self.sandbox_argv(worktree, command)
        receipt = run_process(
            argv, worktree, artifacts / "sandbox.stdout", artifacts / "sandbox.stderr", deadline,
            env=subprocess_environment(worktree, scratch),
        )
        receipt["passed"] = receipt["exit_code"] == 0 and sentinel.read_bytes() == b"unchanged\n"
        write_receipt(artifacts / "sandbox.json", {**receipt, "argv": argv})
        if not receipt["passed"]:
            raise WorkerError("The adapter could not prove independent review was read-only.")

    def review(self, coordinator, worktree, artifacts, revision):
        definition = coordinator.definition
        state = coordinator.state
        artifacts.mkdir(mode=0o700)
        scratch = worktree / SCRATCH
        scratch.mkdir(mode=0o700)
        assignment = artifacts / "assignment.txt"
        patch = artifacts / "integration.patch"
        patch.write_text(
            local_git(
                worktree, "diff", "--no-ext-diff", "--no-textconv", "--binary",
                definition["base_sha"], revision, "--",
            ) + "\n",
            encoding="utf-8", errors="surrogateescape",
        )
        patch_sha = hashlib.sha256(patch.read_bytes()).hexdigest()
        review_input = {
            "base_sha": definition["base_sha"],
            "revision": revision,
            "patch": str(patch),
            "patch_sha256": patch_sha,
            "spec": definition["spec"],
            "project_checks": state["final_verification"][-1]["checks"],
            "accepted_tickets": [
                {**ticket, "accepted_commit": state["tickets"][ticket["id"]]["accepted_commit"]}
                for ticket in definition["tickets"]
                if state["tickets"][ticket["id"]]["status"] == "verified"
            ],
            "unfinished_tickets": [
                ticket["id"] for ticket in definition["tickets"]
                if state["tickets"][ticket["id"]]["status"] != "verified"
            ],
        }
        assignment.write_text(
            "Independently review the entire integrated patch against the acceptance criteria of the "
            "accepted tickets, their relevant spec guidance, and project conventions. Read the exact "
            "patch file at the supplied path with your shell tool, then read relevant source and tests "
            "in this read-only checkout. Use the supplied deterministic project check results. Leave "
            "execution of tests, builds, and application commands to the deterministic check stage. "
            "Report actual blockers for the integrated change, including unrelated edits and regressions. "
            "Spec requirements assigned to unfinished tickets or outside this run's approved tickets are "
            "context only. Report blocked if the accepted work or compatibility cannot be assessed.\n\n"
            + json.dumps(review_input, indent=2, ensure_ascii=True),
            encoding="utf-8",
        )
        schema = artifacts / "output-schema.json"
        write_receipt(schema, {
            "type": "object", "additionalProperties": False, "required": sorted(REVIEW_FIELDS),
            "properties": {
                "revision": {"type": "string", "enum": [revision]},
                "verdict": {"type": "string", "enum": ["passed", "blocked"]},
                "summary": {"type": "string"},
                "blockers": {"type": "array", "items": {"type": "string"}},
            },
        })
        trace = artifacts / "review.jsonl"
        errors = artifacts / "review.stderr"
        answer = artifacts / "answer.json"
        argv = self.worker_argv(worktree, scratch)[:-1] + [
            "--output-schema", str(schema), "--output-last-message", str(answer), "-",
        ]
        self.prove_read_only(worktree, scratch, artifacts, patch, coordinator.deadline)
        result = run_process(
            argv, worktree, trace, errors, coordinator.deadline, input_path=assignment,
            env={**offline_environment(), "TMPDIR": str(scratch)},
        )
        review = {
            "revision": revision, "argv": argv, "assignment": str(assignment), "patch": str(patch),
            "patch_sha256": patch_sha, "trace": str(trace), "stderr": str(errors),
            "sandbox": str(artifacts / "sandbox.json"), "passed": False, **result,
        }
        try:
            review.update(read_trace(trace))
            review["inspection_commands"] = patch_inspection_commands(trace, patch)
            answer_fields = json.loads(answer.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
            require_fields(answer_fields, REVIEW_FIELDS, "Review result")
            if (answer_fields["revision"] != revision or answer_fields["verdict"] not in ("passed", "blocked")
                    or not isinstance(answer_fields["summary"], str) or not answer_fields["summary"].strip()
                    or not isinstance(answer_fields["blockers"], list)
                    or not all(isinstance(item, str) for item in answer_fields["blockers"])):
                raise WorkerError("The review did not report a valid verdict for this revision.")
            review.update(answer_fields)
            worker_threads = {
                attempt.get("worker", {}).get("thread_id")
                for ticket in state["tickets"].values() for attempt in ticket["attempts"]
            }
            review["passed"] = bool(
                result["exit_code"] == 0 and review["turn_completed"] and not review["denied"]
                and review["thread_id"] and review["thread_id"] not in worker_threads
                and review["inspection_commands"]
                and review["verdict"] == "passed" and not review["blockers"]
                and local_git(worktree, "rev-parse", "HEAD") == revision
                and not local_git(worktree, "status", "--porcelain", "--untracked-files=no")
            )
        except EVIDENCE_ERRORS as error:
            review["reason"] = str(error)
        write_receipt(artifacts / "review.json", review)
        return review


def patch_inspection_commands(trace, patch):
    commands = []
    with trace.open(encoding="utf-8", errors="replace") as events:
        for line in events:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            item = event.get("item", {})
            if event.get("type") == "item.completed" and item.get("type") == "command_execution":
                command = item.get("command")
                if (item.get("exit_code") == 0 and isinstance(command, str)
                        and str(patch) in command and item.get("aggregated_output")):
                    commands.append(command)
    return commands


def receive_ci(config, revision):
    """Read an owner-approved job receipt without invoking or publishing to CI."""
    path = Path(config["receipt"])
    evidence = {"receipt": str(path), "revision": revision, "argv": config["argv"], "passed": False}
    try:
        if path.resolve() != path or not path.exists():
            raise WorkerError("The approved local CI receipt is unavailable.")
        with os.fdopen(os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK), encoding="utf-8") as stream:
            if not stat.S_ISREG(os.fstat(stream.fileno()).st_mode):
                raise WorkerError("The approved local CI receipt must be an ordinary file.")
            supplied = json.load(stream, object_pairs_hook=unique_fields)
        require_fields(supplied, CI_FIELDS, "CI receipt")
        if supplied["revision"] != revision or supplied["argv"] != config["argv"]:
            raise WorkerError("The CI receipt must match the exact integrated revision and approved command.")
        if type(supplied["exit_code"]) is not int or not isinstance(supplied["job_id"], str) or not supplied["job_id"].strip():
            raise WorkerError("The CI receipt needs the job identifier and integer exit code.")
        evidence.update(supplied, passed=supplied["exit_code"] == 0)
    except EVIDENCE_ERRORS as error:
        evidence["reason"] = str(error)
    return evidence


def verification_paths(coordinator, name):
    worktree = coordinator.worktrees / "final" / name
    artifacts = coordinator.artifacts / "final" / name
    for path in (worktree, artifacts):
        if path.resolve() != path:
            raise CoordinationError(f"Final verification destination must remain canonical: {path}")
        path.parent.mkdir(mode=0o700, exist_ok=True)
    return worktree, artifacts


def final_checks(coordinator, name, revision):
    worktree, artifacts = verification_paths(coordinator, name)
    create_worktree(coordinator.checkout, worktree, revision)
    commands = coordinator.definition["checks"]
    if coordinator.adapter is None:
        coordinator.adapter = CodexAdapter()
    receipt = coordinator.adapter.run_checks(worktree, commands, artifacts, coordinator.deadline, revision)
    if (receipt["revision"] != revision or type(receipt["passed"]) is not bool
            or local_git(worktree, "rev-parse", "HEAD") != revision):
        raise CoordinationError("Final check evidence did not match the exact integrated revision.")
    if receipt["passed"] and (
        [entry["argv"] for entry in receipt["checks"]] != commands
        or any(entry["exit_code"] != 0 for entry in receipt["checks"])
        or local_git(worktree, "status", "--porcelain", "--untracked-files=no")
    ):
        raise CoordinationError("Final check evidence did not verify the approved commands on a clean revision.")
    return {**receipt, "worktree": str(worktree), "receipt": str(artifacts / "checks.json")}


def has_final_evidence(attempt, revision):
    if attempt.get("revision") != revision:
        return False
    for stage in ("checks", "review"):
        evidence = attempt.get(stage, {})
        path = evidence.get("receipt")
        if evidence.get("passed") is not True or evidence.get("revision") != revision or not path:
            return False
        if not Path(path).is_file():
            return False
    return True


def verify_final_revision(coordinator, reviewer):
    state = coordinator.state
    revision = state["integration_sha"]
    attempts = state.setdefault("final_verification", [])
    latest = attempts[-1] if attempts else {}
    if has_final_evidence(latest, revision):
        if latest.get("passed"):
            return latest
        attempt = latest
    else:
        if coordinator.runtime_expired():
            return {**latest, "passed": False, "reason": "The approved runtime is exhausted before final verification."}
        number = len(attempts) + 1
        attempt = {"number": number, "revision": revision, "passed": False}
        attempts.append(attempt)
        coordinator.save()
        try:
            attempt["checks"] = final_checks(coordinator, f"final-checks-{number}", revision)
            coordinator.save()
            if not attempt["checks"]["passed"]:
                raise CoordinationError("The independent project checks failed on the integrated revision.")
            coordinator.require_integration_tip(revision)
            if coordinator.runtime_expired():
                raise CoordinationError("The approved runtime is exhausted before independent review.")
            worktree, artifacts = verification_paths(coordinator, f"final-review-{number}")
            create_worktree(coordinator.checkout, worktree, revision)
            reviewer = reviewer if reviewer is not None else CodexReviewer()
            review = reviewer.review(coordinator, worktree, artifacts, revision)
            attempt["review"] = {**review, "worktree": str(worktree), "receipt": str(artifacts / "review.json")}
            if review["revision"] != revision or review["passed"] is not True:
                raise CoordinationError("Independent review did not verify the exact integrated revision.")
        except EVIDENCE_ERRORS as error:
            attempt["reason"] = str(error)
            coordinator.save()
            return attempt

    ci = coordinator.definition.get("ci")
    if ci:
        receipt = receive_ci(ci, revision)
        history = attempt.setdefault("ci_receipts", [])
        if not history or history[-1] != receipt:
            history.append(receipt)
        if not receipt["passed"]:
            attempt["reason"] = receipt.get("reason", f"CI reported exit {receipt.get('exit_code')} for this revision.")
            coordinator.save()
            return attempt
    attempt.update(passed=True, reason=None)
    coordinator.save()
    return attempt


def ticket_report(state, ticket):
    record = state["tickets"][ticket["id"]]
    waiting = [
        parent for parent in ticket["depends_on"] if state["tickets"][parent]["status"] != "verified"
    ]
    status = record["status"]
    reason = record.get("reason")
    if status == "pending" and waiting:
        status, reason = "blocked", f"Waiting for verified prerequisites: {', '.join(waiting)}."
    elif status in ("pending", "running"):
        reason = reason or state.get("reason", "This ticket needs coordinator reconciliation.")
    attempts = []
    for attempt in record["attempts"]:
        evidence = {
            name: attempt[name] for name in (
                "number", "phase", "reason", "expected_integration_sha", "candidate_sha",
                "candidate_ref", "resulting_sha", "candidate_checks", "integrated_checks",
            ) if name in attempt
        }
        if "worker" in attempt:
            evidence["worker"] = {
                name: attempt["worker"][name] for name in (
                    "status", "thread_id", "trace", "stderr", "candidate_patch",
                ) if name in attempt["worker"]
            }
        attempts.append(evidence)
    return {
        "id": ticket["id"], "path": ticket["path"], "sha256": ticket["sha256"],
        "depends_on": ticket["depends_on"], "blocked_by": waiting,
        "status": status, "reason": reason, "accepted_commit": record.get("accepted_commit"),
        "attempts": attempts,
    }


def github_source(snapshot):
    """Read the generated metadata from the approved Markdown held in memory."""
    _, _, provenance = snapshot["markdown"].partition("\n## GitHub source\n\n")
    block = GITHUB_METADATA.match(provenance)
    if block is None:
        return None

    from afk_github import GitHubImportError, parse_issue_url

    try:
        metadata = json.loads(block["metadata"], object_pairs_hook=unique_fields)
        issue = metadata["issue"]["url"]
        authority = metadata["authority_url"]
        _, _, number = parse_issue_url(issue)
    except (GitHubImportError, KeyError, PreflightError, TypeError, ValueError):
        return None
    comment_pattern = re.escape(issue.rstrip("/")) + r"#issuecomment-[1-9][0-9]*"
    if not isinstance(authority, str) or (
        authority != issue and not re.fullmatch(comment_pattern, authority, re.IGNORECASE)
    ):
        return None
    return issue, authority, number


def github_handback(report, definition):
    sources = {
        ticket["id"]: github_source(ticket)
        for ticket in definition["tickets"]
        if ticket["markdown"].split("\n", 2)[1:2] == [GITHUB_TICKET_MARKER]
    }
    if not any(sources.values()):
        return None

    scope = github_source(definition["spec"])
    lines = [
        "# AFK handback", "",
        f"Run `{report['run_id']}` is **{report['status']}**.", "",
        f"Approval digest `{report['approval_sha256']}`", "",
        f"Last verified integration SHA `{report['last_verified_sha']}`", "",
    ]
    ticket_urls = {source[0].rstrip("/").casefold() for source in sources.values() if source}
    if scope and scope[0].rstrip("/").casefold() not in ticket_urls:
        lines.extend([f"Scope. [GitHub spec #{scope[2]}]({scope[0]})", ""])
    lines.extend(["## Ticket outcomes", ""])
    for ticket in report["tickets"]:
        line = f"- `{ticket['id']}` is **{ticket['status']}**"
        if ticket["accepted_commit"]:
            line += f" at `{ticket['accepted_commit']}`"
        line += "."
        if source := sources.get(ticket["id"]):
            issue, authority, number = source
            line += f" [GitHub issue #{number}]({issue})"
            if authority != issue:
                line += f" · [Agent Brief]({authority})"
        lines.append(line)
    lines.extend(["", "[Complete handback with checks and review](handback.json)", ""])
    return "\n".join(lines)


def write_markdown_handback(path, markdown):
    contents = markdown.encode("utf-8")
    if not path.is_symlink() and path.is_file() and path.read_bytes() == contents:
        return
    with NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(contents)
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(temporary, path)
        finally:
            temporary.unlink(missing_ok=True)


def write_handback(coordinator, plan_file, reviewer=None, *, resume_entry=None):
    """Create a consistent handback while the scheduler or recovery holds its lock."""
    state = coordinator.state
    definition = coordinator.definition
    status = "partial" if state["status"] == "partial" else "paused"
    reason = state.get("reason")
    verified_sha = state["integration_sha"]
    observed_sha = None
    verification = None
    try:
        observed_sha = direct_ref_tip(coordinator.checkout, coordinator.integration_ref)
        if observed_sha != verified_sha:
            raise CoordinationError("The observed integration ref differs from the last verified revision.")
        verified_tickets = sum(ticket["status"] == "verified" for ticket in state["tickets"].values())
        if state["status"] == "tickets_verified" and verified_tickets != len(state["tickets"]):
            raise CoordinationError("Final verification requires a recorded outcome for every ticket.")
        if state["status"] in ("tickets_verified", "partial") and verified_tickets:
            coordinator.require_integration_tip(verified_sha)
            verification = verify_final_revision(coordinator, reviewer)
            observed_sha = direct_ref_tip(coordinator.checkout, coordinator.integration_ref)
            coordinator.require_integration_tip(verified_sha)
            if state["status"] == "tickets_verified":
                status = "verified" if verification.get("passed") else "awaiting_verification"
            reason = verification.get("reason")
    except EVIDENCE_ERRORS as error:
        status, reason = "paused", f"{reason} {error}" if reason else str(error)

    path = coordinator.artifacts / "handback.json"
    report = {
        "run_id": state["run_id"], "status": status, "reason": reason,
        "approval_sha256": state["approval_sha256"], "checkout": definition["checkout"],
        "spec": {key: definition["spec"][key] for key in ("path", "sha256")},
        "checks": definition["checks"], "limits": definition["limits"], "permissions": definition["permissions"],
        "base_ref": definition["base_ref"], "base_sha": definition["base_sha"],
        "integration_ref": coordinator.integration_ref, "integration_sha": observed_sha,
        "last_verified_sha": verified_sha,
        "tickets": [ticket_report(state, ticket) for ticket in definition["tickets"]],
        "verification": verification, "ci": definition.get("ci"),
        "journal": str(coordinator.journal), "handback": str(path),
        "review_command": [
            "git", "-C", definition["checkout"], "diff", "--no-ext-diff", "--no-textconv",
            definition["base_sha"], verified_sha, "--",
        ] if verified_sha else None,
        "resume_command": [
            sys.executable, resume_entry or str(Path(__file__).with_name("afk.py").resolve()), "resume",
            "--checkout", definition["checkout"], "--plan", str(Path(plan_file).resolve()),
            "--approval", state["approval_sha256"],
        ],
    }
    previous = state.get("handback")
    summary = {key: report[key] for key in (
        "status", "reason", "run_id", "approval_sha256", "integration_ref", "integration_sha", "last_verified_sha",
        "journal", "handback",
    )}
    if markdown := github_handback(report, definition):
        markdown_path = path.with_suffix(".md")
        write_markdown_handback(markdown_path, markdown)
        report["handback_markdown"] = summary["handback_markdown"] = str(markdown_path)
    try:
        previous_report = json.loads(path.read_text(encoding="utf-8")) if not path.is_symlink() else None
    except (OSError, ValueError):
        previous_report = None
    if previous != summary or previous_report != report:
        write_receipt(path, report)
        state["handback"] = summary
        coordinator.save()
    return summary
