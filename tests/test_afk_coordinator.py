import json
from pathlib import Path
import subprocess
import sys
import tempfile
import textwrap
import unittest
from unittest.mock import Mock, patch


SCRIPTS = Path(__file__).resolve().parents[1] / "skills" / "software-os" / "scripts"
sys.path.insert(0, str(SCRIPTS))
import afk
import afk_coordinator as coordinator
from afk_handback import write_handback
from afk_recovery import resume
from afk_worker import CodexAdapter, create_worktree, local_git, write_receipt


REPO_CHECK = r"""
from pathlib import Path
import json
import sys

config = json.loads(Path(sys.argv[1]).read_text())
assert Path.cwd().name not in config["failed_checkouts"], config
assert Path("feature.txt").read_text().startswith("base\n")
"""


class ScriptedAdapter:
    """Produce controlled edits while using real Git and real project checks."""

    def __init__(self):
        self.dispatches = []
        self.after_checks = None
        self.allowed = True

    def probe(self, worktree, scratch, artifacts, deadline):
        write_receipt(artifacts / "sandbox.json", {"passed": self.allowed})
        return self.allowed

    def run_ticket(self, definition, ticket_id, attempt, base, deadline):
        artifacts = Path(definition["artifact_dir"])
        state = json.loads((artifacts / "run.json").read_text())
        self.dispatches.append((ticket_id, attempt, base, state))
        name = f"{ticket_id}-{attempt}"
        worktree = Path(definition["worktree_root"]) / name
        create_worktree(Path(definition["checkout"]), worktree, base)
        target = worktree / ("independent.md" if ticket_id == "c" else "feature.txt")
        previous = target.read_text() if target.exists() else ""
        target.write_text(previous + ticket_id + "\n")
        local_git(worktree, "add", "--", target.name)
        artifacts = artifacts / name
        artifacts.mkdir()
        candidate_patch = artifacts / "candidate.patch"
        candidate_patch.write_text(local_git(worktree, "diff", "--cached") + "\n")
        return {
            "ticket": ticket_id, "attempt": attempt, "base": base, "status": "candidate",
            "candidate_tree": local_git(worktree, "write-tree"), "candidate_patch": str(candidate_patch),
            "worktree": str(worktree), "artifacts": str(artifacts),
        }

    def run_checks(self, worktree, checks, artifacts, deadline, revision):
        artifacts.mkdir()
        results = []
        for argv in checks:
            command = subprocess.run(argv, cwd=worktree, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
            stdout = artifacts / "check.stdout"
            stderr = artifacts / "check.stderr"
            stdout.write_bytes(command.stdout)
            stderr.write_bytes(command.stderr)
            results.append({
                "argv": argv, "exit_code": command.returncode, "stdout": str(stdout), "stderr": str(stderr),
            })
        receipt = {
            "revision": revision, "passed": all(check["exit_code"] == 0 for check in results), "checks": results,
        }
        write_receipt(artifacts / "checks.json", receipt)
        if self.after_checks:
            self.after_checks(worktree)
        return receipt


class CoordinatorTests(unittest.TestCase):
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
        for ticket in "abc":
            dependencies = "[A](a.md)" if ticket == "b" else "None."
            (self.checkout / (ticket + ".md")).write_text(textwrap.dedent(f"""\
                # Ticket {ticket}

                ## Acceptance criteria

                Record ticket {ticket}.

                ## Blocked by

                {dependencies}
                """))
        self.failure_config = self.root / "evaluator.json"
        self.fail_checks()
        self.run_dir = self.root / "run"
        self.plan_file = self.root / "plan.json"
        self.integration_ref = "refs/heads/pilot/integration"
        self.model_config = self.checkout / ".software-os/config.json"
        self.model_config.parent.mkdir()
        self.model_config.write_text(json.dumps({"afk": {"model": "gpt-6.2-sol", "reasoning_effort": "medium"}}))
        self.plan_file.write_text(json.dumps({
            "checkout": str(self.checkout), "base_ref": "refs/heads/main", "base_sha": self.base,
            "spec": "spec.md", "tickets": ["a.md", "b.md", "c.md"],
            "checks": [[sys.executable, "check.py", str(self.failure_config)]],
            "integration_ref": self.integration_ref, "ticket_ref_prefix": "refs/heads/pilot/tickets",
            "run_dir": str(self.run_dir), "limits": {"attempts_per_ticket": 2, "runtime_seconds": 60},
        }))
        self.definition = afk.prepare(self.checkout, self.plan_file)
        self.approval = afk.definition_digest(self.definition)
        self.adapter = ScriptedAdapter()

    def fail_checks(self, *checkout_names):
        self.failure_config.write_text(json.dumps({"failed_checkouts": checkout_names}))

    def test_rejected_model_stops_the_whole_run_including_independent_tickets(self):
        reason = "Codex could not use approved model settings gpt-6.2-sol / medium."
        worker = {"ticket": "a", "attempt": 1, "base": self.base, "status": "blocked", "reason": reason,
                  "dispatch_error": {"kind": "selection_rejected", "message": "Fixture selection rejection."}}
        with patch.object(self.adapter, "run_ticket", return_value=worker) as dispatch:
            stopped = coordinator.launch(self.checkout, self.plan_file, self.approval, self.adapter)
            repeated = resume(self.checkout, self.plan_file, self.approval, self.adapter)
        self.assertEqual(stopped["status"], "paused")
        self.assertEqual(stopped["reason"], reason)
        self.assertEqual(stopped["tickets"]["a"]["attempts"][0]["phase"], "model_selection_failed")
        self.assertEqual(stopped["tickets"]["c"]["attempts"], [])
        self.assertEqual(local_git(self.checkout, "rev-parse", self.integration_ref), self.base)
        self.assertEqual(repeated, stopped)
        dispatch.assert_called_once()

    def launch(self):
        state = coordinator.launch(self.checkout, self.plan_file, self.approval, self.adapter)
        self.assertEqual(state, self.read_state())
        self.assertEqual(local_git(self.checkout, "rev-parse", "refs/heads/main"), self.base)
        return state

    def read_state(self):
        return json.loads((self.run_dir / "artifacts/run.json").read_text())

    def test_only_approved_runs_touch_git_or_dispatch(self):
        refs = local_git(self.checkout, "show-ref")
        for approval in (None, "0" * 64):
            with self.subTest(approval=approval), self.assertRaises(afk.PreflightError):
                coordinator.launch(self.checkout, self.plan_file, approval, self.adapter)
        self.assertEqual(local_git(self.checkout, "show-ref"), refs)
        self.assertFalse(self.run_dir.exists())
        self.assertEqual(self.adapter.dispatches, [])

    def test_prepared_schema_two_approval_requires_a_fresh_definition(self):
        prior = afk.resolve_definition(self.checkout, self.plan_file, schema_version=2)
        old_approval = afk.definition_digest(prior)
        self.assertNotEqual(self.approval, old_approval)
        refs = local_git(self.checkout, "show-ref")
        with self.assertRaisesRegex(afk.PreflightError, "Stale or mismatched approval"):
            coordinator.launch(self.checkout, self.plan_file, old_approval, self.adapter)
        self.assertEqual(local_git(self.checkout, "show-ref"), refs)
        self.assertFalse(self.run_dir.exists())
        self.assertEqual(self.adapter.dispatches, [])

    def test_staged_approval_preserves_project_pair_on_each_attempt_and_resume(self):
        coordinator.stage_launch(self.checkout, self.plan_file, self.approval)
        self.model_config.write_text(json.dumps({"afk": {"model": "gpt-6.2-astra", "reasoning_effort": "high"}}))
        self.fail_checks("a-1-candidate-checks")

        def remove_project_config(worktree):
            if worktree.name == "a-1-candidate-checks":
                self.model_config.unlink()

        self.adapter.after_checks = remove_project_config
        state = coordinator.launch(self.checkout, self.plan_file, self.approval, self.adapter, staged=True)
        self.assertEqual(state["status"], "tickets_verified")
        self.assertEqual([(ticket, attempt) for ticket, attempt, _, _ in self.adapter.dispatches],
                         [("a", 1), ("a", 2), ("b", 1), ("c", 1)])
        for _, _, _, journal in self.adapter.dispatches:
            self.assertEqual(journal["definition"], self.definition)
        self.assertEqual(resume(self.checkout, self.plan_file, self.approval, self.adapter), state)
        self.assertEqual(len(self.adapter.dispatches), 4)
        plan = json.loads(self.plan_file.read_text())
        plan.update(model=self.definition["model"], reasoning_effort=self.definition["reasoning_effort"])
        self.plan_file.write_text(json.dumps(plan))
        with self.assertRaisesRegex(afk.PreflightError, "Stale or mismatched approval"):
            resume(self.checkout, self.plan_file, self.approval, self.adapter)
        self.assertEqual(self.read_state(), state)

    def test_failed_launch_authority_probe_leaves_source_refs_and_worktrees_untouched(self):
        self.adapter.allowed = False
        refs = local_git(self.checkout, "show-ref")
        worktrees = local_git(self.checkout, "worktree", "list", "--porcelain")
        state = self.launch()
        self.assertEqual(state["status"], "paused")
        self.assertFalse(state["launch_authority"]["passed"])
        self.assertEqual(local_git(self.checkout, "show-ref"), refs)
        self.assertEqual(local_git(self.checkout, "worktree", "list", "--porcelain"), worktrees)
        self.assertEqual(self.adapter.dispatches, [])

    def test_dependencies_use_the_verified_sha_and_each_ref_update_has_a_prior_journal(self):
        update_ref = coordinator.update_ref
        moves = []

        def observe_update(checkout, ref, commit, expected):
            if ref == self.integration_ref and expected != "0" * len(expected):
                state = self.read_state()
                active = [t["attempts"][-1] for t in state["tickets"].values() if t["status"] == "running"]
                self.assertEqual(len(active), 1)
                attempt = active[0]
                self.assertEqual(attempt["phase"], "pending_integration")
                self.assertEqual(attempt["expected_integration_sha"], expected)
                self.assertEqual(attempt["candidate_sha"], commit)
                self.assertEqual(attempt["candidate_checks"]["revision"], commit)
                self.assertTrue(attempt["candidate_checks"]["passed"])
                moves.append(commit)
            update_ref(checkout, ref, commit, expected)

        initial = coordinator.new_state(self.definition, self.approval)
        self.assertEqual(coordinator.ready_tickets(initial), ["a", "c"])
        with patch.object(coordinator, "update_ref", side_effect=observe_update):
            state = self.launch()

        self.assertEqual(state["status"], "tickets_verified")
        a_commit = state["tickets"]["a"]["accepted_commit"]
        b_start = self.adapter.dispatches[1]
        self.assertEqual(b_start[:3], ("b", 1, a_commit))
        self.assertEqual(b_start[3]["tickets"]["a"]["status"], "verified")
        self.assertEqual(local_git(self.checkout, "rev-list", "--reverse", f"{self.base}..{self.integration_ref}").splitlines(), moves)
        self.assertEqual(local_git(self.checkout, "show", f"{self.integration_ref}:feature.txt"), "base\na\nb")
        self.assertEqual(local_git(self.checkout, "show", f"{self.integration_ref}:independent.md"), "c")
        for ticket in state["tickets"].values():
            check = ticket["attempts"][0]["integrated_checks"]
            self.assertTrue(check["passed"])
            self.assertEqual(check["revision"], ticket["accepted_commit"])
            self.assertEqual(local_git(check["worktree"], "rev-parse", "HEAD"), ticket["accepted_commit"])

    def test_retry_exhaustion_blocks_dependents_but_integrates_independent_work(self):
        self.fail_checks("a-1-candidate-checks", "a-2-candidate-checks")
        state = self.launch()

        self.assertEqual(state["status"], "partial")
        self.assertEqual([(entry[0], entry[1]) for entry in self.adapter.dispatches], [("a", 1), ("a", 2), ("c", 1)])
        self.assertEqual(self.adapter.dispatches[-1][3]["tickets"]["a"]["status"], "blocked")
        tickets = state["tickets"]
        self.assertEqual(tickets["a"]["status"], "blocked")
        self.assertEqual(tickets["b"]["status"], "blocked")
        self.assertEqual(tickets["b"]["blocked_by"], ["a"])
        self.assertEqual(tickets["b"]["attempts"], [])
        self.assertEqual(tickets["c"]["status"], "verified")
        self.assertEqual(state["integration_sha"], tickets["c"]["accepted_commit"])
        self.assertEqual(local_git(self.checkout, "show", f"{self.integration_ref}:feature.txt"), "base")
        for attempt in tickets["a"]["attempts"]:
            check = attempt["candidate_checks"]
            self.assertFalse(check["passed"])
            self.assertEqual(check["checks"][0]["exit_code"], 1)
            self.assertEqual(local_git(self.checkout, "rev-parse", attempt["candidate_ref"]), attempt["candidate_sha"])

    def test_worker_blocker_preserves_edits_and_allows_independent_work(self):
        self.verify_worker_blocker(interrupted=False)

    def test_resume_uses_durable_worker_blocker_before_journal_update(self):
        self.verify_worker_blocker(interrupted=True)

    def verify_worker_blocker(self, *, interrupted):
        reason = "Owner input is required to finish A."
        worker = textwrap.dedent(f"""\
            import json
            from pathlib import Path
            import sys

            name = Path.cwd().name
            if name == "a-1":
                Path("feature.txt").write_text("base\\npartial edit\\n")
                decision = {{"outcome": "blocked", "reason": {reason!r}}}
            elif name == "c-1":
                Path("independent.md").write_text("c\\n")
                decision = {{"outcome": "completed", "reason": "Added independent documentation."}}
            else:
                raise AssertionError(name)
            answer = Path(sys.argv[sys.argv.index("--output-last-message") + 1])
            answer.write_text(json.dumps(decision), encoding="utf-8")
            print(json.dumps({{"type": "thread.started", "thread_id": name}}))
            print(json.dumps({{"type": "turn.completed"}}))
            """)
        with patch("afk_worker.shutil.which", return_value="/usr/bin/codex"):
            adapter = CodexAdapter()
        run_ticket = adapter.run_ticket

        def dispatch(definition, ticket_id, attempt, base, deadline):
            receipt = run_ticket(definition, ticket_id, attempt, base, deadline)
            if interrupted and ticket_id == "a":
                raise KeyboardInterrupt
            return receipt

        def finalize(coord):
            reviewer = Mock()
            reviewer.review.return_value = {"revision": coord.state["integration_sha"], "passed": False}
            write_handback(coord, self.plan_file, reviewer)

        with patch.object(adapter, "probe", return_value=True), patch.object(
            adapter, "sandbox_argv", side_effect=lambda worktree, argv: argv,
        ), patch.object(adapter, "worker_argv", return_value=[sys.executable, "-c", worker, "-"]), patch.object(
            adapter, "run_ticket", side_effect=dispatch,
        ) as attempts:
            if interrupted:
                with self.assertRaises(KeyboardInterrupt):
                    coordinator.launch(self.checkout, self.plan_file, self.approval, adapter, finalize=finalize)
                state = self.read_state()
                self.assertNotIn("worker", state["tickets"]["a"]["attempts"][0])
                receipt_path = self.run_dir / "artifacts/a-1/worker.json"
                self.assertEqual(json.loads(receipt_path.read_text())["status"], "blocked")
                self.assertEqual(local_git(self.checkout, "rev-parse", self.integration_ref), self.base)
                state = resume(self.checkout, self.plan_file, self.approval, adapter, finalize=finalize)
            else:
                state = coordinator.launch(self.checkout, self.plan_file, self.approval, adapter, finalize=finalize)

        self.assertEqual([call.args[1:3] for call in attempts.call_args_list], [("a", 1), ("c", 1)])
        self.assertEqual(state["status"], "partial")
        tickets = state["tickets"]
        self.assertEqual(tickets["a"]["status"], "blocked")
        self.assertEqual(tickets["a"]["reason"], reason)
        self.assertEqual(len(tickets["a"]["attempts"]), 1)
        self.assertNotIn("candidate_ref", tickets["a"]["attempts"][0])
        self.assertEqual(tickets["b"]["attempts"], [])
        self.assertEqual(tickets["c"]["status"], "verified")
        self.assertEqual(local_git(self.checkout, "show", f"{self.integration_ref}:feature.txt"), "base")
        worktree = Path(tickets["a"]["attempts"][0]["worker"]["worktree"])
        self.assertEqual((worktree / "feature.txt").read_text(), "base\npartial edit\n")
        self.assertEqual(local_git(worktree, "diff", "--cached"), "")
        subprocess.run(self.definition["checks"][0], cwd=worktree, check=True)
        handback = json.loads((self.run_dir / "artifacts/handback.json").read_text())
        self.assertEqual({ticket["id"]: ticket["reason"] for ticket in handback["tickets"]}["a"], reason)

    def test_changed_approved_source_pauses_before_the_next_worker(self):
        def edit_after_first_checks(worktree):
            if worktree.name == "a-1-integrated-checks":
                (self.checkout / "spec.md").write_text("Approved input replaced.\n")

        self.adapter.after_checks = edit_after_first_checks
        state = self.launch()
        self.assertEqual(state["status"], "paused")
        self.assertIn("Stale or mismatched approval", state["reason"])
        self.assertEqual([entry[0] for entry in self.adapter.dispatches], ["a"])
        self.assertEqual(state["tickets"]["a"]["status"], "verified")
        self.assertEqual(state["tickets"]["b"]["attempts"], [])
        self.assertEqual(state["tickets"]["c"]["attempts"], [])

    def test_intervening_git_write_is_preserved_when_compare_and_swap_fails(self):
        other = self.root / "other"
        create_worktree(self.checkout, other, self.base)
        (other / "feature.txt").write_text("base\nother writer\n")
        local_git(other, "add", "feature.txt")
        tree = local_git(other, "write-tree")
        other_commit = local_git(
            self.checkout, "-c", "user.name=Evaluator", "-c", "user.email=evaluator@example.invalid",
            "commit-tree", tree, "-p", self.base, "-m", "Preserve the other writer's change",
        )
        real_update = coordinator.update_ref

        def race_update(checkout, ref, commit, expected):
            if ref == self.integration_ref and expected == self.base:
                real_update(checkout, ref, other_commit, self.base)
            real_update(checkout, ref, commit, expected)

        # The second writer moves the actual ref after the coordinator's head
        # check and before its update. Git must reject the expected old SHA.
        with patch.object(coordinator, "update_ref", side_effect=race_update):
            state = self.launch()

        a = state["tickets"]["a"]
        self.assertEqual(state["status"], "paused")
        self.assertEqual(a["status"], "awaiting_review")
        self.assertEqual(a["attempts"][0]["phase"], "integration_conflict")
        self.assertEqual(local_git(self.checkout, "rev-parse", a["attempts"][0]["candidate_ref"]), a["attempts"][0]["candidate_sha"])
        self.assertEqual(local_git(self.checkout, "rev-parse", self.integration_ref), other_commit)
        self.assertEqual(local_git(self.checkout, "show", f"{self.integration_ref}:feature.txt"), "base\nother writer")
        self.assertEqual(state["tickets"]["b"]["attempts"], [])

    def test_failed_integrated_checks_cannot_verify_a_ticket_or_release_dependents(self):
        self.fail_checks("a-1-integrated-checks")
        state = self.launch()
        a = state["tickets"]["a"]
        attempt = a["attempts"][0]

        self.assertEqual(state["status"], "paused")
        self.assertEqual(state["integration_sha"], self.base)
        self.assertEqual(a["status"], "awaiting_review")
        self.assertEqual(attempt["phase"], "integrated_check_failed")
        self.assertEqual(local_git(self.checkout, "rev-parse", self.integration_ref), attempt["candidate_sha"])
        self.assertEqual(attempt["integrated_checks"]["revision"], attempt["candidate_sha"])
        self.assertTrue(attempt["candidate_checks"]["passed"])
        self.assertFalse(attempt["integrated_checks"]["passed"])
        self.assertEqual(state["tickets"]["b"]["attempts"], [])

    def test_runtime_expiry_after_candidate_checks_leaves_integration_at_last_verified_sha(self):
        first_clock = coordinator.time.monotonic()
        expired = False

        def after_checks(worktree):
            nonlocal expired
            expired |= worktree.name == "a-1-candidate-checks"

        self.adapter.after_checks = after_checks
        with patch.object(coordinator.time, "monotonic", side_effect=lambda: first_clock + (61 if expired else 0)):
            state = self.launch()

        self.assertEqual(state["status"], "partial")
        self.assertEqual(state["tickets"]["a"]["attempts"][0]["phase"], "runtime_exhausted")
        self.assertEqual(len(self.adapter.dispatches), 1)
        self.assertEqual(local_git(self.checkout, "rev-parse", self.integration_ref), self.base)
