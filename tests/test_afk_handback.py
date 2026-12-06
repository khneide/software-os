import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from test_afk_coordinator import REPO_CHECK, ScriptedAdapter

import afk
import afk_coordinator as coordinator
from afk_github_snapshot import publish
from afk_handback import CodexReviewer, write_handback
from afk_recovery import resume
from afk_worker import local_git, write_receipt


class RecordingReviewer:
    def __init__(self):
        self.calls = []

    def review(self, coord, worktree, artifacts, revision):
        self.calls.append((revision, local_git(worktree, "rev-parse", "HEAD")))
        self.changed_files = local_git(worktree, "diff", "--name-only", coord.definition["base_sha"], revision)
        artifacts.mkdir()
        receipt = {"revision": revision, "passed": True, "thread_id": "independent-review"}
        write_receipt(artifacts / "review.json", receipt)
        return receipt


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

    def test_github_standalone_handback_links_issue_once_and_restores_missing_markdown(self):
        issues = self.github_backlog()
        state = self.launch()
        result = self.report(state)
        path = Path(state["handback"]["handback_markdown"])
        markdown = path.read_text()
        self.assertEqual(result["status"], "verified")
        self.assertEqual(result["handback_markdown"], str(path))
        self.assertEqual(markdown.count(f"({issues}/57)"), 1)
        self.assertIn(f"[Agent Brief]({issues}/57#issuecomment-70)", markdown)
        self.assertIn(f"**verified** at `{result['integration_sha']}`", markdown)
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
        markdown = Path(result["handback_markdown"]).read_text()
        self.assertIn(f"[GitHub spec #42]({issues}/42)", markdown)
        self.assertIn(
            f"**blocked**. [GitHub issue #44]({issues}/44) · [Agent Brief]({issues}/44#issuecomment-70)", markdown,
        )
        self.assertIn(f"**verified** at `{result['integration_sha']}`. [GitHub issue #45]({issues}/45)", markdown)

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
