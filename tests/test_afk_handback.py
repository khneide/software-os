import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch

from test_afk_coordinator import REPO_CHECK, ScriptedAdapter

import afk
import afk_coordinator as coordinator
from afk_github_snapshot import publish
from afk_handback import CodexReviewer, write_handback
from afk_recovery import resume
from afk_review import PATCH_SLICE_BYTES, REVIEW_ASSIGNMENT_BYTES, patch_slices, review_coverage
from afk_worker import REPORTING_GUIDANCE, local_git, write_receipt


class RecordingReviewer(CodexReviewer):
    def __init__(self):
        self.executable = "/mock/codex"
        self.calls = []
        self.assignments = []
        self.alter_answer = None
        self.after_review = None

    def review(self, coord, worktree, artifacts, revision):
        self.calls.append((revision, local_git(worktree, "rev-parse", "HEAD")))
        self.changed_files = local_git(worktree, "diff", "--name-only", coord.definition["base_sha"], revision)
        with patch.object(self, "prove_read_only"), patch("afk_handback.run_process", side_effect=self.run_review):
            receipt = super().review(coord, worktree, artifacts, revision)
        if self.after_review:
            self.after_review(artifacts, receipt)
        return receipt

    def run_review(self, argv, worktree, trace, errors, deadline, *, input_path, env):
        raw = input_path.read_bytes()
        assert len(raw) <= REVIEW_ASSIGNMENT_BYTES
        assignment = json.loads(raw.split(b"\n\n", 1)[1])
        self.assignments.append(assignment)
        schema = Path(argv[argv.index("--output-schema") + 1])
        properties = json.loads(schema.read_text())["properties"]
        answer = {key: assignment[key] for key in properties.keys() - {"verdict", "summary", "blockers"}}
        answer.update(verdict="passed", summary="Reviewed the supplied patch bytes.", blockers=[])
        events = [
            {"type": "thread.started", "thread_id": f"independent-review-{len(self.assignments)}"},
            {"type": "turn.completed"},
        ]
        result = {"exit_code": 0, "timed_out": False}
        if self.alter_answer:
            self.alter_answer(assignment, answer, events, result)
        trace.write_text("\n".join(map(json.dumps, events)) + "\n")
        if answer:
            write_receipt(Path(argv[argv.index("--output-last-message") + 1]), answer)
        return result


def delivered_bytes(assignment):
    payload = assignment["patch_content"]
    if payload["encoding"] == "base64":
        return base64.b64decode(payload["content"], validate=True)
    return payload["content"].encode("utf-8")


class HandbackTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.checkout = self.root / "project"
        subprocess.run(["git", "init", "-q", "-b", "main", self.checkout], check=True)
        (self.checkout / "feature.txt").write_text("base\n")
        (self.checkout / "check.py").write_text(REPO_CHECK)
        local_git(self.checkout, "add", "feature.txt", "check.py")
        local_git(
            self.checkout, "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-m", "Seed project",
        )
        self.base = local_git(self.checkout, "rev-parse", "HEAD")
        (self.checkout / "spec.md").write_text("# Feature and independent documentation\n")
        for name in "abc":
            dependency = "[A](a.md)" if name == "b" else "None."
            (self.checkout / (name + ".md")).write_text(
                f"# Ticket {name}\n\n## Acceptance criteria\n\nRecord {name}.\n\n## Blocked by\n\n{dependency}\n"
            )
        self.config = self.root / "evaluator.json"
        self.fail_checks()
        self.plan_file = self.root / "plan.json"
        self.run_dir = self.root / "run"
        self.plan = {
            "checkout": str(self.checkout), "base_ref": "refs/heads/main", "base_sha": self.base,
            "spec": "spec.md", "tickets": ["a.md", "b.md", "c.md"],
            "checks": [[sys.executable, "check.py", str(self.config)]],
            "integration_ref": "refs/heads/pilot/integration", "ticket_ref_prefix": "refs/heads/pilot/tickets",
            "run_dir": str(self.run_dir), "limits": {"attempts_per_ticket": 2, "runtime_seconds": 60},
            "model": "gpt-6.2-sol", "reasoning_effort": "medium",
        }
        self.adapter = ScriptedAdapter()
        self.reviewer = RecordingReviewer()

    def fail_checks(self, *checkout_names):
        self.config.write_text(json.dumps({"failed_checkouts": checkout_names}))

    def github_backlog(self, *, feature=False):
        repo = "https://github.com/acme/equipment"

        def issue(number, *, blockers=(), brief=False):
            url = f"{repo}/issues/{number}"
            authority = f"{url}#issuecomment-70" if brief else url
            return {
                "id": 9000 + number, "number": number, "url": url, "title": f"Issue {number}",
                "body": "Deliver the approved change.", "membership": None,
                "comments": [{"id": 70, "url": authority, "body": "## Agent Brief\n- [ ] Record change."}] if brief else [],
                "acceptance": {
                    "url": authority, "source": "brief" if brief else "issue", "criteria": ["Record change."],
                },
                "blocker_numbers": blockers,
            }

        first = issue(43)
        imported = publish(self.checkout, {
            "repository": {"url": repo, "id": 701, "full_name": "acme/equipment"},
            "spec": issue(42) if feature else None,
            "tickets": (
                [first, issue(44, blockers=(43,), brief=True), issue(45)] if feature else [issue(57, brief=True)]
            ),
            "blockers": {43: first} if feature else {}, "native_blockers": {},
        })
        self.plan.update(spec=imported["spec"], tickets=imported["tickets"])
        return f"{repo}/issues"

    def finalize(self, coord):
        with self.assertRaises(coordinator.CoordinationError), coordinator.run_lock(self.run_dir):
            self.fail("Final verification must hold the coordinator lock")
        write_handback(coord, self.plan_file, self.reviewer)

    def launch(self):
        self.plan_file.write_text(json.dumps(self.plan))
        self.approval = afk.definition_digest(afk.prepare(self.checkout, self.plan_file))
        return coordinator.launch(
            self.checkout, self.plan_file, self.approval, self.adapter, finalize=self.finalize,
        )

    def resume(self):
        return resume(self.checkout, self.plan_file, self.approval, self.adapter, finalize=self.finalize)

    def report(self, state):
        return json.loads(Path(state["handback"]["handback"]).read_text())

    def test_clean_final_verification_and_handback_are_idempotent(self):
        state = self.launch()
        result = self.report(state)
        tip = local_git(self.checkout, "rev-parse", self.plan["integration_ref"])
        self.assertEqual(result["status"], "verified")
        self.assertNotIn("handback_markdown", result)
        self.assertFalse((self.run_dir / "artifacts/handback.md").exists())
        self.assertEqual(result["integration_sha"], tip)
        self.assertEqual(self.reviewer.calls, [(tip, tip)])
        self.assertIn("independent.md", self.reviewer.changed_files)
        verified = result["verification"]
        self.assertEqual(verified["checks"]["revision"], tip)
        self.assertEqual(verified["checks"]["checks"][0]["exit_code"], 0)
        self.assertEqual(verified["review"]["revision"], tip)
        self.assertTrue(Path(verified["review"]["receipt"]).is_file())
        assignment, = self.reviewer.assignments
        expected = Path(verified["review"]["patch"]).read_bytes()
        self.assertEqual(delivered_bytes(assignment), expected)
        self.assertEqual(assignment["patch_sha256"], hashlib.sha256(expected).hexdigest())
        self.assertEqual(assignment["patch_size"], len(expected))
        self.assertEqual([entry["id"] for entry in assignment["accepted_tickets"]], ["a", "b", "c"])
        self.assertIn("Record a.", assignment["accepted_tickets"][0]["markdown"])
        self.assertEqual(assignment["project_checks"]["checks"][0]["exit_code"], 0)
        self.assertEqual(len(result["tickets"]), 3)
        for ticket in result["tickets"]:
            self.assertEqual(ticket["status"], "verified")
            self.assertEqual(ticket["accepted_commit"], ticket["attempts"][0]["integrated_checks"]["revision"])
        journal = Path(result["journal"]).read_bytes()
        self.assertEqual(self.report(self.resume()), result)
        self.assertEqual(Path(result["journal"]).read_bytes(), journal)
        self.assertEqual(self.reviewer.calls, [(tip, tip)])
        self.assertEqual(len(self.adapter.dispatches), 3)
        self.assertEqual(local_git(self.checkout, "rev-parse", "refs/heads/main"), self.base)

    def test_review_receipt_records_exact_integrated_git_patch(self):
        with patch("afk_worker.shutil.which", return_value="/usr/bin/codex"):
            self.reviewer = CodexReviewer()
        with patch.object(self.reviewer, "prove_read_only"), patch(
            "afk_handback.run_process", return_value={"exit_code": 1, "timed_out": False},
        ):
            report = self.report(self.launch())
        evidence = report["verification"]["review"]
        expected = subprocess.check_output([
            "git", "-C", evidence["worktree"], "diff", "--no-ext-diff", "--no-textconv", "--binary",
            self.base, report["integration_sha"], "--",
        ])
        self.assertEqual(Path(evidence["patch"]).read_bytes(), expected)
        self.assertEqual(evidence["patch_size"], len(expected))
        self.assertEqual(evidence["patch_sha256"], hashlib.sha256(expected).hexdigest())

    def use_large_candidate(self):
        dispatch = self.adapter.run_ticket

        def run_ticket(definition, ticket, attempt, base, deadline):
            receipt = dispatch(definition, ticket, attempt, base, deadline)
            if ticket == "a":
                worktree = Path(receipt["worktree"])
                (worktree / "long.txt").write_bytes(b"\xffnote\n" + b"z" * (2 * PATCH_SLICE_BYTES))
                local_git(worktree, "add", "--", "long.txt")
                receipt["candidate_tree"] = local_git(worktree, "write-tree")
            return receipt

        self.adapter.run_ticket = run_ticket

    def test_multislice_review_supplies_every_byte_then_synthesizes_findings(self):
        self.use_large_candidate()
        report = self.report(self.launch())
        self.assertEqual(report["status"], "verified")
        evidence = report["verification"]["review"]
        *slices, synthesis = self.reviewer.assignments
        self.assertGreater(len(slices), 1)
        self.assertEqual(evidence["slice_count"], len(slices))
        self.assertEqual(b"".join(map(delivered_bytes, slices)), Path(evidence["patch"]).read_bytes())
        self.assertTrue(any(item["patch_content"]["encoding"] == "base64" for item in slices))
        self.assertTrue(any(item["length"] == PATCH_SLICE_BYTES and item["file_header"] ==
                            "diff --git a/long.txt b/long.txt" for item in slices))
        self.assertEqual([item["offset"] for item in slices],
                         [item["offset"] for item in synthesis["slice_findings"]])
        for assignment in slices:
            self.assertLessEqual(assignment["length"], PATCH_SLICE_BYTES)
            self.assertEqual(hashlib.sha256(delivered_bytes(assignment)).hexdigest(), assignment["slice_sha256"])
        directory = Path(evidence["receipt"]).parent
        paths = sorted(directory.glob("slice-*/receipt.json")) + [directory / "synthesis/receipt.json"]
        self.assertEqual(len(paths), len(slices) + 1)
        requested = {"requested_model": "gpt-6.2-sol", "requested_reasoning_effort": "medium"}
        for path in paths:
            turn = json.loads(path.read_text())
            guidance, _ = Path(turn["assignment"]).read_text().split("\n\n", 1)
            self.assertIn(REPORTING_GUIDANCE, guidance)
            self.assertIn("Use the final JSON response for the verdict, summary, blockers, and exact evidence identifiers.",
                          guidance)
            self.assertIn("Lead the summary with the finding that determines the verdict.", guidance)
            self.assertIn("state what prevents verification and what is needed to proceed", guidance)
            if path.parent.name == "synthesis":
                self.assertIn("Make an independent verdict on the entire integrated change", guidance)
            self.assertEqual({name: turn[name] for name in requested}, requested)
            self.assertIn('permissions.software-os-afk.filesystem={":root"="read"}', turn["argv"])
            index = turn["argv"].index("--model")
            self.assertEqual(turn["argv"][index:index + 4],
                             ["--model", "gpt-6.2-sol", "-c", 'model_reasoning_effort="medium"'])
            self.assertIsNone(turn["effective_model"])
            self.assertIsNone(turn["effective_reasoning_effort"])
        self.assertTrue(review_coverage(evidence, report["integration_sha"], requested=requested))
        self.assertEqual(self.report(self.resume()), report)
        self.assertEqual(len(self.reviewer.assignments), len(slices) + 1)

        # Reuse also checks the requested pair on saved individual turns.
        turn = json.loads(paths[-1].read_text())
        write_receipt(paths[-1], {**turn, "requested_reasoning_effort": "low"})
        self.assertFalse(review_coverage(evidence, report["integration_sha"], requested=requested))
        self.assertEqual(self.report(self.resume())["status"], "verified")
        self.assertEqual(len(self.reviewer.calls), 2)

    def test_review_selection_rejection_stops_future_turns_under_that_approval(self):
        self.use_large_candidate()
        error = {"error": {"code": "unsupported_value", "param": "reasoning.effort"}}
        message = f"unexpected status 400 Bad Request: {json.dumps(error)}"

        def reject(assignment, answer, events, result):
            events[-1] = {"type": "turn.failed", "error": {"message": message}}
            result["exit_code"] = 1
            answer.clear()

        self.plan["reasoning_effort"] = "minimal"
        self.reviewer.alter_answer = reject
        report = self.report(self.launch())
        self.assertEqual(report["status"], "awaiting_verification")
        self.assertIn("gpt-6.2-sol / minimal", report["reason"])
        self.assertIn(message, report["reason"])
        review = report["verification"]["review"]
        self.assertEqual(review["dispatch_error"], {"kind": "selection_rejected", "message": message})
        directory = Path(review["receipt"]).parent
        turn = json.loads((directory / "slice-000001/receipt.json").read_text())
        self.assertEqual(turn["dispatch_error"], review["dispatch_error"])
        self.assertEqual(turn["requested_reasoning_effort"], "minimal")
        self.assertIsNone(turn["effective_model"])
        self.assertEqual(len(self.reviewer.assignments), 1)
        self.assertEqual(self.report(self.resume()), report)
        self.assertEqual(len(self.reviewer.assignments), 1)

    def test_review_transient_error_can_retry_with_the_same_requested_settings(self):
        message = "workspace routing discovery failed"

        def fail(assignment, answer, events, result):
            events[-1] = {"type": "turn.failed", "error": {"message": message}}
            result["exit_code"] = 1
            answer.clear()

        self.reviewer.alter_answer = fail
        report = self.report(self.launch())
        first = report["verification"]["review"]
        self.assertEqual(report["status"], "awaiting_verification")
        self.assertEqual(first["dispatch_error"], {"kind": "native_failure", "message": message})
        self.reviewer.alter_answer = None
        report = self.report(self.resume())
        self.assertEqual(report["status"], "verified")
        second = report["verification"]["review"]
        for key in ("requested_model", "requested_reasoning_effort"):
            self.assertEqual(first[key], second[key])

    def test_slice_boundaries_preserve_all_bytes_at_the_limit(self):
        temporary = self.root / "patch"
        for size in (PATCH_SLICE_BYTES - 1, PATCH_SLICE_BYTES, PATCH_SLICE_BYTES + 1):
            with self.subTest(size=size):
                temporary.write_bytes(b"x" * size)
                slices = list(patch_slices(temporary))
                self.assertEqual([len(data) for _, _, data in slices],
                                 [size] if size <= PATCH_SLICE_BYTES else [PATCH_SLICE_BYTES, 1])
        header = b"diff --git a/next b/next\n"
        for marker in (header, b"@@ -1 +1 @@\n"):
            with self.subTest(marker=marker):
                first = b"x" * (PATCH_SLICE_BYTES - 2) + b"\n"
                temporary.write_bytes(first + marker + b"last\n")
                self.assertEqual([data for _, _, data in patch_slices(temporary)], [first, marker + b"last\n"])

    def test_initial_and_resumed_handoffs_require_intact_coverage(self):
        def remove_slice(artifacts, receipt):
            (artifacts / "slice-000001/receipt.json").unlink()

        def change_patch(artifacts, receipt):
            patch_file = Path(receipt["patch"])
            patch_file.write_bytes(b"!" + patch_file.read_bytes()[1:])

        for damage in (remove_slice, change_patch):
            self.reviewer.after_review = damage
            state = self.launch() if damage is remove_slice else self.resume()
            report = self.report(state)
            self.assertEqual(report["status"], "awaiting_verification")
            self.assertIn("complete patch delivery", report["reason"])

        self.reviewer.after_review = None
        for damage in (remove_slice, change_patch):
            verified = self.report(self.resume())
            self.assertEqual(verified["status"], "verified")
            evidence = verified["verification"]["review"]
            damage(Path(evidence["receipt"]).parent, evidence)
            self.assertFalse(review_coverage(evidence, verified["integration_sha"]))
        self.assertEqual(self.report(self.resume())["status"], "verified")
        self.assertEqual(len(self.reviewer.calls), 5)
        self.assertEqual(len(self.adapter.dispatches), 3)

    def test_reordered_or_inconsistent_slice_receipts_are_rejected(self):
        self.use_large_candidate()
        report = self.report(self.launch())
        evidence = report["verification"]["review"]
        directory = Path(evidence["receipt"]).parent
        receipt = directory / "slice-000001/receipt.json"
        original = receipt.read_bytes()
        revision = report["integration_sha"]
        receipt.write_bytes((directory / "slice-000002/receipt.json").read_bytes())
        self.assertFalse(review_coverage(evidence, revision))
        for field, value in (("offset", 1), ("slice_sha256", "0" * 64), ("reason", "This review failed.")):
            with self.subTest(field=field):
                write_receipt(receipt, {**json.loads(original), field: value})
                self.assertFalse(review_coverage(evidence, revision))
        receipt.write_bytes(original)
        self.assertTrue(review_coverage(evidence, revision))

    def test_metadata_only_review_trace_cannot_verify_patch_delivery(self):
        def metadata_only(assignment, answer, events, result):
            answer.clear()
            events.insert(1, {"type": "item.completed", "item": {
                "type": "command_execution", "command": f"ls -l {assignment['patch']}",
                "exit_code": 0, "aggregated_output": "metadata",
            }})

        self.reviewer.alter_answer = metadata_only
        self.assertEqual(self.report(self.launch())["status"], "awaiting_verification")

    def test_blocked_or_timed_out_review_remains_incomplete(self):
        self.github_backlog()
        blocker = "The proposed config removes the required `data_dir` setting. Keep it for existing installs."

        def block(assignment, answer, events, result):
            answer.update(verdict="blocked", blockers=[blocker])

        def deadlined(assignment, answer, events, result):
            result.update(timed_out=True, exit_code=None)

        self.reviewer.alter_answer = block
        blocked = self.report(self.launch())
        self.assertEqual(blocked["status"], "awaiting_verification")
        self.assertEqual(blocked["reason"], f"Independent review blocked. {blocker}")
        markdown = Path(blocked["handback_markdown"]).read_text()
        reason = r"The proposed config removes the required \`data\_dir\` setting. Keep it for existing installs."
        self.assertLess(markdown.index(reason), markdown.index(blocked["approval_sha256"]))
        turn = Path(blocked["verification"]["review"]["receipt"]).parent / "slice-000001/receipt.json"
        self.assertEqual(json.loads(turn.read_text())["blockers"], [blocker])
        self.reviewer.alter_answer = deadlined
        expired = self.report(self.resume())
        self.assertEqual(expired["status"], "awaiting_verification")
        self.assertIn("runtime expired", expired["reason"])

    def test_assignment_over_budget_stays_incomplete_without_a_review_turn(self):
        with patch("afk_handback.REVIEW_ASSIGNMENT_BYTES", 512):
            report = self.report(self.launch())
        self.assertEqual(report["status"], "awaiting_verification")
        self.assertIn("byte budget", report["reason"])
        self.assertEqual(self.reviewer.assignments, [])

    def test_deadline_bounds_git_patch_generation(self):
        path = self.root / "review.patch"
        deadline = time.monotonic() + 5
        with patch("afk.subprocess.run", side_effect=subprocess.TimeoutExpired("git diff", 1)) as run:
            with self.assertRaisesRegex(afk.PreflightError, "runtime expired while generating"):
                afk.write_git_patch(self.checkout, path, self.base, self.base, "--", deadline=deadline)
        self.assertLessEqual(run.call_args.kwargs["timeout"], 5)
        self.assertFalse(path.exists())

    def test_synthesis_must_pass_in_its_own_fresh_thread(self):
        self.use_large_candidate()

        def reuse_thread(assignment, answer, events, result):
            if "slice_findings" in assignment:
                events[0]["thread_id"] = "independent-review-1"

        self.reviewer.alter_answer = reuse_thread
        report = self.report(self.launch())
        self.assertEqual(report["status"], "awaiting_verification")
        self.assertIn("fresh thread", report["reason"])

    def test_github_standalone_handback_links_issue_once_and_restores_missing_markdown(self):
        issues = self.github_backlog()
        state = self.launch()
        result = self.report(state)
        path = Path(state["handback"]["handback_markdown"])
        markdown = path.read_text()
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["handback_markdown"], str(path))
        self.assertTrue(markdown.startswith("# AFK handback\n\nThe run passed final verification.\n\n"))
        self.assertEqual(markdown.count(f"({issues}/57)"), 1)
        self.assertIn(f"[Agent Brief]({issues}/57#issuecomment-70)", markdown)
        ticket, = result["tickets"]
        self.assertIn(f"**Verified.** Ticket `{ticket['id']}` at `{result['integration_sha']}`", markdown)
        self.assertIn(f"Approval digest `{result['approval_sha256']}`", markdown)
        self.assertIn(f"Last verified integration SHA `{result['last_verified_sha']}`", markdown)
        self.assertIn("(handback.json)", markdown)
        journal = Path(result["journal"]).read_bytes()
        path.unlink()
        self.assertEqual(self.report(self.resume()), result)
        self.assertEqual(path.read_text(), markdown)
        self.assertEqual(Path(result["journal"]).read_bytes(), journal)

    def test_github_feature_handback_matches_partial_outcomes_and_authority(self):
        issues = self.github_backlog(feature=True)
        self.fail_checks("43-github-9043-1-candidate-checks", "43-github-9043-2-candidate-checks")
        result = self.report(self.launch())
        path = Path(result["handback_markdown"])
        markdown = path.read_text()
        first, dependent, verified = result["tickets"]
        self.assertTrue(markdown.startswith("# AFK handback\n\nThe run completed part of the approved work.\n\n"))
        self.assertIn(f"[GitHub spec #42]({issues}/42)", markdown)
        self.assertIn(
            f"**Blocked.** {dependent['reason']} Ticket `{dependent['id']}`. [GitHub issue #44]({issues}/44)"
            f" · [Agent Brief]({issues}/44#issuecomment-70)", markdown,
        )
        self.assertIn(f"**Verified.** Ticket `{verified['id']}` at `{result['integration_sha']}`. "
                      f"[GitHub issue #45]({issues}/45)", markdown)
        self.assertEqual(first["reason"], "Checks failed on the candidate SHA.")
        self.assertLess(markdown.index(first["reason"]), markdown.index(f"Ticket `{first['id']}`"))
        self.assertLess(markdown.index(dependent["reason"]), markdown.index(result["run_id"]))
        self.assertEqual(self.report(self.resume()), result)
        self.assertEqual(path.read_text(), markdown)
        self.assertEqual(len(self.reviewer.calls), 1)

    def test_real_failing_final_command_precludes_success_and_can_resume(self):
        self.fail_checks("final-checks-1")
        broken = self.launch()
        pending = self.report(broken)
        self.assertEqual(pending["status"], "awaiting_verification")
        self.assertEqual(pending["verification"]["checks"]["checks"][0]["exit_code"], 1)
        self.assertTrue(Path(pending["verification"]["checks"]["checks"][0]["stderr"]).read_bytes())
        self.assertEqual(self.reviewer.calls, [])
        tip = pending["integration_sha"]
        self.fail_checks()
        fixed = self.resume()
        self.assertEqual(self.report(fixed)["status"], "verified")
        self.assertEqual(fixed["integration_sha"], tip)
        self.assertEqual(len(fixed["final_verification"]), 2)
        self.assertEqual(len(self.adapter.dispatches), 3)

    def test_partial_handback_preserves_blocking_tickets_and_verified_evidence(self):
        self.fail_checks("a-1-candidate-checks", "a-2-candidate-checks")
        result = self.report(self.launch())
        self.assertEqual(result["status"], "partial")
        a, b, c = result["tickets"]
        self.assertEqual(len(a["attempts"]), 2)
        self.assertEqual(b["blocked_by"], ["a"])
        self.assertEqual(b["attempts"], [])
        self.assertEqual(c["accepted_commit"], result["integration_sha"])
        self.assertTrue(result["verification"]["passed"])
        self.assertEqual(result["verification"]["checks"]["revision"], c["accepted_commit"])
        self.assertEqual(result["resume_command"][2], "resume")
        assignment, = self.reviewer.assignments
        self.assertEqual([ticket["id"] for ticket in assignment["accepted_tickets"]], ["c"])
        self.assertEqual(assignment["unfinished_tickets"], ["a", "b"])
        self.assertIn(b"independent.md", delivered_bytes(assignment))
        self.assertNotIn(b"feature.txt", delivered_bytes(assignment))

    def test_configured_ci_requires_an_exact_green_receipt(self):
        path = self.root / "ci.json"
        self.plan["ci"] = {"receipt": str(path), "argv": ["sh", "ci/check.sh"]}
        first = self.report(self.launch())
        self.assertEqual(first["status"], "awaiting_verification")
        self.assertIn("unavailable", first["reason"])
        tip = first["integration_sha"]
        receipt = {**self.plan["ci"], "revision": self.base, "job_id": "wrong-revision", "exit_code": 0}
        receipt.pop("receipt")
        path.write_text(json.dumps(receipt))
        self.assertEqual(self.report(self.resume())["status"], "awaiting_verification")
        receipt.update(revision=tip, job_id="exact-red", exit_code=1)
        path.write_text(json.dumps(receipt))
        self.assertEqual(self.report(self.resume())["status"], "awaiting_verification")
        receipt.update(job_id="exact-green", exit_code=0)
        path.write_text(json.dumps(receipt))
        verified = self.report(self.resume())
        self.assertEqual(verified["status"], "verified")
        verification = verified["verification"]
        self.assertEqual(verification["ci_receipts"][-1]["job_id"], "exact-green")
        self.assertEqual([receipt["passed"] for receipt in verification["ci_receipts"]], [False, False, False, True])
        self.assertEqual(self.reviewer.calls, [(tip, tip)])

    def test_external_tip_change_is_exposed_on_handback_and_preserved(self):
        state = self.launch()
        commit = local_git(self.checkout, "rev-parse", self.plan["integration_ref"])
        tree = local_git(self.checkout, "rev-parse", f"{commit}^{{tree}}")
        outside = local_git(
            self.checkout, "-c", "user.name=Evaluator", "-c", "user.email=evaluator@example.invalid",
            "commit-tree", tree, "-p", commit, "-m", "External update",
        )
        local_git(self.checkout, "update-ref", self.plan["integration_ref"], outside, commit)
        result = self.report(self.resume())
        self.assertEqual(result["status"], "paused")
        self.assertEqual(result["integration_sha"], outside)
        self.assertEqual(result["last_verified_sha"], state["integration_sha"])
        self.assertEqual(local_git(self.checkout, "rev-parse", self.plan["integration_ref"]), outside)
