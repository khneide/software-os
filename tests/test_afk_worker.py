import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/software-os/scripts"))
from afk_worker import CodexAdapter, SCRATCH, WorkerError, local_git, run_process


class WorkerTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.checkout = self.root / "project"
        subprocess.run(["git", "init", "-q", "-b", "main", self.checkout], check=True)
        (self.checkout / "project.txt").write_text("base\n", encoding="utf-8")
        local_git(self.checkout, "add", "project.txt")
        local_git(self.checkout, "-c", "user.name=Fixture", "-c", "user.email=fixture@example.invalid",
                  "-c", "commit.gpgsign=false", "commit", "-m", "Base")
        self.base = local_git(self.checkout, "rev-parse", "HEAD")
        self.definition = {
            "checkout": str(self.checkout), "base_ref": "refs/heads/main", "base_sha": self.base,
            "spec": {"path": "spec.md", "sha256": "fixture spec digest", "markdown": "Public requirements"},
            "tickets": [
                {"id": "selected", "path": "selected.md", "sha256": "fixture ticket digest",
                 "markdown": "Selected assignment", "depends_on": []},
                {"id": "other", "path": "other.md", "sha256": "other digest",
                 "markdown": "Private unrelated ticket", "depends_on": []},
            ],
            "checks": [["/bin/sh", "check.sh"]],
            "limits": {"attempts_per_ticket": 2, "runtime_seconds": 50},
            "artifact_dir": str(self.root / "run/artifacts"),
            "worktree_root": str(self.root / "run/worktrees"),
        }
        with patch("afk_worker.shutil.which", return_value="/usr/bin/codex"):
            self.adapter = CodexAdapter()

    def execute(self, event_output=None):
        events = [{"type": "thread.started", "thread_id": "test-thread"}]
        if event_output is not None:
            events.append({"type": "item.completed", "item": {"type": "command_execution", "exit_code": 1,
                                                             "aggregated_output": event_output}})
        events.append({"type": "turn.completed"})
        python = (
            "from pathlib import Path\n"
            "Path('new.bin').write_bytes(b'\\0\\xff')\n"
            f"Path('{SCRATCH}/private.log').write_text('scratch')\n"
            f"print({chr(10).join(json.dumps(event) for event in events)!r})\n"
        )
        with patch.object(self.adapter, "probe", return_value=True), patch.object(
            self.adapter, "worker_argv", return_value=[sys.executable, "-c", python],
        ):
            return self.adapter.run_ticket(self.definition, "selected", 1, self.base, time.monotonic() + 15)

    def test_records_scoped_assignment_and_captures_binary_candidate_without_updating_refs(self):
        receipt = self.execute()
        self.assertEqual(receipt["status"], "candidate")
        self.assertEqual(receipt["thread_id"], "test-thread")
        self.assertEqual(receipt["exit_code"], 0)
        prompt = Path(receipt["assignment"]).read_text(encoding="utf-8")
        self.assertIn("Selected assignment", prompt)
        self.assertIn("Public requirements", prompt)
        self.assertNotIn("Private unrelated ticket", prompt)
        candidate = Path(receipt["candidate_patch"]).read_text(encoding="utf-8")
        self.assertIn("GIT binary patch", candidate)
        self.assertNotIn("private.log", candidate)
        self.assertEqual(local_git(self.checkout, "for-each-ref", "--format=%(refname)"), "refs/heads/main")
        self.assertEqual(local_git(self.checkout, "rev-parse", "HEAD"), self.base)
        self.assertFalse((self.checkout / "new.bin").exists())

    def test_versioned_worker_gets_approved_spec_sections_and_retained_tdd(self):
        self.definition.update(schema_version=2, run_dir=str(self.root / "run"))
        spec = "# Public requirements\n\n## Testing Decisions\n\nUse the public API.\n"
        self.definition["spec"]["markdown"] = spec
        receipt = self.execute()
        self.assertEqual(receipt["status"], "candidate")
        instructions, payload = Path(receipt["assignment"]).read_text(encoding="utf-8").split("\n\n", 1)
        inputs = json.loads(payload)
        self.assertIn("read the pinned TDD skill", instructions)
        self.assertEqual(inputs["tdd"], str(self.root / "run/execution/upstream/tdd/SKILL.md"))
        self.assertEqual(inputs["spec"]["markdown"], spec)
        self.assertEqual(Path(inputs["spec"]["snapshot"]).read_bytes(), spec.encode("utf-8"))
        self.assertEqual(inputs["spec"]["sections"], [
            {"heading": "Public requirements", "line": 1}, {"heading": "Testing Decisions", "line": 3},
        ])

    def test_worker_sets_zsh_temp_prefix_inside_its_scratch_directory(self):
        scratch = self.checkout / SCRATCH
        argv = self.adapter.worker_argv(self.checkout, scratch)
        shell_environment = next(arg for arg in argv if arg.startswith("shell_environment_policy.set="))
        self.assertIn(f"TMPPREFIX={json.dumps(str(scratch / 'zsh'))}", shell_environment)

    def test_denial_keeps_candidate_unstaged_and_records_the_denied_command(self):
        receipt = self.execute("fatal: could not lock ref: Operation not permitted")
        self.assertEqual(receipt["status"], "permission_denied")
        self.assertNotIn("candidate_patch", receipt)
        self.assertEqual(local_git(receipt["worktree"], "diff", "--cached"), "")
        self.assertIn("Operation not permitted", Path(receipt["trace"]).read_text(encoding="utf-8"))

    def test_unavailable_sandbox_does_not_dispatch(self):
        with patch.object(self.adapter, "probe", return_value=False), patch.object(
            self.adapter, "worker_argv",
        ) as worker:
            receipt = self.adapter.run_ticket(self.definition, "selected", 1, self.base, time.monotonic() + 15)
        worker.assert_not_called()
        self.assertEqual(receipt["status"], "permission_denied")

    def test_checks_require_the_exact_clean_revision(self):
        with self.assertRaisesRegex(WorkerError, "clean worktree"):
            self.adapter.run_checks(self.checkout, self.definition["checks"], self.root / "receipts",
                                    time.monotonic() + 15, "0" * 40)
        (self.checkout / "project.txt").write_text("changed\n", encoding="utf-8")
        with self.assertRaisesRegex(WorkerError, "clean worktree"):
            self.adapter.run_checks(self.checkout, self.definition["checks"], self.root / "receipts",
                                    time.monotonic() + 15, self.base)
        self.assertFalse((self.root / "receipts").exists())

    def test_completed_leader_does_not_leave_its_process_group_running(self):
        sentinel = self.root / "late-output"
        child = f"import time; from pathlib import Path; time.sleep(.3); Path({str(sentinel)!r}).touch()"
        leader = f"import subprocess, sys; subprocess.Popen([sys.executable, '-c', {child!r}])"
        result = run_process([sys.executable, "-c", leader], self.root, self.root / "out", self.root / "err",
                             time.monotonic() + 5)
        self.assertEqual(result["exit_code"], 0)
        time.sleep(.45)
        self.assertFalse(sentinel.exists())
