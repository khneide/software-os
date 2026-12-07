from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/software-os/scripts"))
import afk
from afk_worker import (
    CodexAdapter, PROCESS_GUARD, REPORTING_GUIDANCE, SCRATCH, WorkerError, create_worktree, local_git, run_process,
)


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

    def execute(self, event_output=None, *, answer='{"outcome":"completed","reason":"Added a binary file."}',
                edits="Path('new.bin').write_bytes(b'\\0\\xff')", native_events=(), exit_code=0):
        events = [{"type": "thread.started", "thread_id": "test-thread"}]
        if event_output is not None:
            events.append({"type": "item.completed", "item": {"type": "command_execution", "exit_code": 1,
                                                             "aggregated_output": event_output}})
        events.extend(native_events)
        if exit_code == 0:
            events.append({"type": "turn.completed"})
        python = (
            "from pathlib import Path\n"
            "import sys\n"
            f"{edits}\n"
            f"Path('{SCRATCH}/private.log').write_text('scratch')\n"
            f"print({chr(10).join(json.dumps(event) for event in events)!r})\n"
        )
        if answer is not None:
            python += f"Path(sys.argv[sys.argv.index('--output-last-message') + 1]).write_text({answer!r})\n"
        python += f"sys.exit({exit_code})\n"
        with patch.object(self.adapter, "probe", return_value=True), patch.object(
            self.adapter, "worker_argv", return_value=[sys.executable, "-c", python, "-"],
        ):
            return self.adapter.run_ticket(self.definition, "selected", 1, self.base, time.monotonic() + 15)

    def test_records_scoped_assignment_and_captures_binary_candidate_without_updating_refs(self):
        receipt = self.execute(edits=(
            "Path('new.bin').write_bytes(b'\\0\\xff')\n"
            "Path('project.txt').write_bytes(b'changed UTF-8 \\xc3\\xa9')\n"
            "Path('legacy.txt').write_bytes(b'legacy \\xff\\n')"
        ))
        self.assertEqual(receipt["status"], "candidate")
        self.assertEqual(receipt["thread_id"], "test-thread")
        self.assertEqual(receipt["exit_code"], 0)
        self.assertEqual(receipt["decision"], {"outcome": "completed", "reason": "Added a binary file."})
        prompt = Path(receipt["assignment"]).read_text(encoding="utf-8")
        self.assertIn("Selected assignment", prompt)
        self.assertIn("Public requirements", prompt)
        self.assertNotIn("Private unrelated ticket", prompt)
        guidance, _ = prompt.split("\n\n", 1)
        entry = (ROOT / "skills/software-os/SKILL.md").read_text()
        self.assertIn(f"> {REPORTING_GUIDANCE.strip()}\n", entry)
        self.assertIn(REPORTING_GUIDANCE, guidance)
        self.assertIn("Report through the final JSON decision with outcome and reason.", guidance)
        self.assertIn("name the edited files and checks actually run, and give the check results", guidance)
        candidate = Path(receipt["candidate_patch"]).read_bytes()
        expected = subprocess.check_output([
            "git", "-C", receipt["worktree"], "diff", "--cached", "--binary", "--full-index",
            "--no-ext-diff", "--no-textconv",
        ])
        self.assertEqual(candidate, expected)
        self.assertEqual(receipt["candidate_patch_size"], len(expected))
        self.assertEqual(receipt["candidate_patch_sha256"], hashlib.sha256(expected).hexdigest())
        self.assertIn(b"GIT binary patch", candidate)
        self.assertIn(b"+changed UTF-8 \xc3\xa9\n\\ No newline at end of file\n", candidate)
        self.assertIn(b"+legacy \xff\n", candidate)
        self.assertNotIn(b"private.log", candidate)
        self.assertEqual(local_git(self.checkout, "for-each-ref", "--format=%(refname)"), "refs/heads/main")
        self.assertEqual(local_git(self.checkout, "rev-parse", "HEAD"), self.base)
        self.assertFalse((self.checkout / "new.bin").exists())
        self.assertNotIn("--model", receipt["argv"])
        self.assertIsNone(receipt.get("effective_model"))

    def approve_model(self, model="gpt-6.2-sol", effort="medium"):
        self.definition.update(schema_version=3, run_dir=str(self.root / "run"), model=model,
                               reasoning_effort=effort, model_source={"kind": "run_plan"})

    def test_invocation_uses_the_approved_pair_without_claiming_effective_settings(self):
        self.approve_model("gpt-6.2-astra", "xhigh")
        # Model-written content cannot establish a reroute or effective settings.
        alleged_reroute = {"type": "item.completed", "item": {"type": "agent_message",
            "text": "model rerouted: gpt-6.2-astra -> gpt-6.2-sol (fixture)"}}
        receipt = self.execute(native_events=[alleged_reroute])
        self.assertEqual(receipt["status"], "candidate")
        self.assertEqual(receipt["requested_model"], "gpt-6.2-astra")
        self.assertEqual(receipt["requested_reasoning_effort"], "xhigh")
        self.assertIsNone(receipt["effective_model"])
        self.assertIsNone(receipt["effective_reasoning_effort"])
        index = receipt["argv"].index("--model")
        self.assertEqual(receipt["argv"][index:index + 4],
                         ["--model", "gpt-6.2-astra", "-c", 'model_reasoning_effort="xhigh"'])
        self.assertIn("read the pinned TDD skill", Path(receipt["assignment"]).read_text())
        self.assertTrue((Path(receipt["artifacts"]) / "spec.md").is_file())

    def test_known_rejections_and_transient_errors_preserve_native_diagnostics(self):
        unsupported = {"error": {"code": "unsupported_value", "param": "reasoning.effort"}}
        cases = (
            ("fixture-invalid-model", "medium",
             "The 'fixture-invalid-model' model is not supported when using Codex with a ChatGPT account.",
             "selection_rejected", "blocked"),
            ("gpt-6.2-sol", "minimal", f"unexpected status 400 Bad Request: {json.dumps(unsupported)}",
             "selection_rejected", "blocked"),
            ("gpt-6.2-sol", "medium", "workspace routing discovery failed", "native_failure", "failed"),
        )
        for number, (model, effort, message, kind, status) in enumerate(cases):
            with self.subTest(kind=kind, model=model, effort=effort):
                self.approve_model(model, effort)
                directory = self.root / str(number)
                self.definition.update(artifact_dir=str(directory / "artifacts"),
                                       worktree_root=str(directory / "worktrees"))
                receipt = self.execute(answer=None, edits="", exit_code=1, native_events=[
                    {"type": "turn.failed", "error": {"message": message}},
                ])
                self.assertEqual(receipt["status"], status)
                self.assertEqual(receipt["dispatch_error"], {"kind": kind, "message": message})
                self.assertIn(message, receipt["reason"])
                self.assertEqual((receipt["requested_model"], receipt["requested_reasoning_effort"]), (model, effort))
                self.assertNotIn("candidate_tree", receipt)

    def test_native_reroute_rejects_even_completed_work_and_preserves_the_observed_model(self):
        self.approve_model()
        message = "model rerouted: gpt-6.2-sol -> gpt-6.2-astra (fixture)"
        receipt = self.execute(native_events=[
            {"type": "item.completed", "item": {"type": "error", "message": message}},
        ])
        self.assert_unstaged_blocker(receipt, "gpt-6.2-sol / medium")
        self.assertEqual(receipt["dispatch_error"], {"kind": "model_rerouted", "message": message})
        self.assertEqual(receipt["effective_model"], "gpt-6.2-astra")
        self.assertIsNone(receipt["effective_reasoning_effort"])

    def test_empty_candidate_does_not_publish_a_patch(self):
        receipt = self.execute(edits="")
        self.assertEqual(receipt["status"], "failed")
        self.assertIn("no candidate changes", receipt["reason"])
        self.assertNotIn("candidate_tree", receipt)
        self.assertFalse((Path(receipt["artifacts"]) / "candidate.patch").exists())

    def test_large_binary_candidate_uses_file_backed_git_output_and_bounded_hash_reads(self):
        real_run = subprocess.run
        real_temporary_file = afk.NamedTemporaryFile
        hash_reads = []
        diff_outputs = []

        @contextmanager
        def track_patch_file(*args, **kwargs):
            with real_temporary_file(*args, **kwargs) as output, patch.object(output, "read", wraps=output.read) as read:
                yield output
                hash_reads.extend(call.args[0] for call in read.call_args_list)

        def inspect_git(argv, **kwargs):
            if "diff" in argv and "--binary" in argv:
                output = kwargs["stdout"]
                self.assertTrue(stat.S_ISREG(os.fstat(output.fileno()).st_mode))
                diff_outputs.append(Path(output.name))
                self.assertIn("core.fsmonitor=false", argv)
                self.assertIn("core.hooksPath=/dev/null", argv)
                self.assertIn("core.attributesFile=/dev/null", argv)
                self.assertIn("submodule.recurse=false", argv)
                self.assertEqual(kwargs["env"]["GIT_CONFIG_NOSYSTEM"], "1")
                self.assertEqual(kwargs["env"]["GIT_CONFIG_GLOBAL"], os.devnull)
                self.assertEqual(kwargs["env"]["GIT_NO_LAZY_FETCH"], "1")
            return real_run(argv, **kwargs)

        with patch("afk.NamedTemporaryFile", side_effect=track_patch_file), patch(
            "afk.subprocess.run", side_effect=inspect_git,
        ):
            receipt = self.execute(edits="import os\nPath('large.bin').write_bytes(b'\\0' + os.urandom(1024 * 1024))")
        self.assertEqual(receipt["status"], "candidate")
        self.assertGreater(receipt["candidate_patch_size"], 1024 * 1024)
        self.assertGreater(len(hash_reads), 1)
        self.assertTrue(all(0 < size <= 64 * 1024 for size in hash_reads))
        staged, = diff_outputs
        path = Path(receipt["candidate_patch"])
        self.assertEqual(staged.parent, path.parent)
        self.assertNotEqual(staged, path)
        self.assertFalse(staged.exists())
        self.assertEqual(path.stat().st_size, receipt["candidate_patch_size"])

    def test_git_diff_failure_cleans_partial_output_and_bounds_diagnostic(self):
        real_run = subprocess.run
        partial_paths = []

        def fail_diff(argv, **kwargs):
            if "diff" not in argv or "--binary" not in argv:
                return real_run(argv, **kwargs)
            output = kwargs["stdout"]
            partial_paths.append(Path(output.name))
            output.write(b"partial patch\n")
            kwargs["stderr"].write(b"Git fixture failure\n" + b"x" * (16 * 1024))
            return subprocess.CompletedProcess(argv, 1)

        with patch("afk.subprocess.run", side_effect=fail_diff):
            receipt = self.execute()
        self.assertEqual(receipt["status"], "blocked")
        self.assertTrue(receipt["reason"].startswith("Git fixture failure\n"))
        self.assertLessEqual(len(receipt["reason"]), 4 * 1024)
        self.assertNotIn("candidate_tree", receipt)
        self.assertNotIn("candidate_patch", receipt)
        self.assertFalse((Path(receipt["artifacts"]) / "candidate.patch").exists())
        partial, = partial_paths
        self.assertFalse(partial.exists())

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
        self.assertTrue(Path(receipt["answer"]).is_file())
        self.assertNotIn("decision", receipt)
        self.assertNotIn("candidate_patch", receipt)
        self.assertEqual(local_git(receipt["worktree"], "diff", "--cached"), "")
        self.assertIn("Operation not permitted", Path(receipt["trace"]).read_text(encoding="utf-8"))

    def assert_unstaged_blocker(self, receipt, reason):
        self.assertEqual(receipt["status"], "blocked")
        self.assertIn(reason, receipt["reason"])
        self.assertNotIn("candidate_patch", receipt)
        self.assertEqual(local_git(receipt["worktree"], "diff", "--cached"), "")
        self.assertEqual((Path(receipt["worktree"]) / "new.bin").read_bytes(), b"\0\xff")
        persisted = Path(receipt["artifacts"]) / "worker.json"
        self.assertEqual(json.loads(persisted.read_text(encoding="utf-8")), receipt)
        self.assertEqual(local_git(self.checkout, "for-each-ref", "--format=%(refname)"), "refs/heads/main")

    def test_explicit_worker_blocker_is_persisted_without_staging_edits(self):
        decision = {"outcome": "blocked", "reason": "Owner input is required."}
        receipt = self.execute(answer=json.dumps(decision))
        self.assert_unstaged_blocker(receipt, decision["reason"])
        self.assertEqual(receipt["decision"], decision)
        guidance, _ = Path(receipt["assignment"]).read_text().split("\n\n", 1)
        self.assertIn("Lead with what prevented completion and include any action needed from the owner", guidance)

    def test_unusable_worker_decisions_are_persisted_as_blockers(self):
        cases = (
            (None, "did not provide a final decision"),
            ("not JSON", "Could not read"),
            ('{"outcome":"blocked","outcome":"completed","reason":"conflict"}', "Duplicate JSON field"),
            ('{"outcome":"completed"}', "missing reason"),
            ('{"outcome":"completed","reason":"","extra":true}', "unknown extra"),
            ('{"outcome":"failed","reason":""}', "valid outcome"),
            ('{"outcome":"blocked","reason":" "}', "nonblank reason"),
            ('{"outcome":"completed","reason":false}', "valid outcome"),
        )
        for index, (answer, diagnostic) in enumerate(cases):
            with self.subTest(answer=answer):
                directory = self.root / f"invalid-{index}"
                self.definition.update(artifact_dir=str(directory / "artifacts"),
                                       worktree_root=str(directory / "worktrees"))
                receipt = self.execute(answer=answer)
                self.assert_unstaged_blocker(receipt, diagnostic)
                self.assertNotIn("decision", receipt)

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

    def test_probe_and_check_use_isolated_host_guard_from_the_assigned_worktree(self):
        worktree = self.root / "check-worktree"
        create_worktree(self.checkout, worktree, self.base)
        codex = self.root / "codex"
        fixture = ROOT / "tests/fixtures/afk_github/offline_host.py"
        codex.write_text(f"#!{sys.executable}\n" + fixture.read_text(encoding="utf-8"), encoding="utf-8")
        codex.chmod(0o755)
        self.adapter.executable = str(codex)
        artifacts = self.root / "receipts"
        checks = [["/bin/pwd", "-P"]]
        guard = (
            "import json, os, sys\n"
            "print(json.dumps({'isolated': sys.flags.isolated, 'no_site': sys.flags.no_site, "
            "'site_loaded': 'site' in sys.modules, 'paths': [os.path.realpath(path) for path in sys.path]}), "
            "file=sys.stderr, flush=True)\n" + PROCESS_GUARD
        )
        with patch("afk_worker.PROCESS_GUARD", guard), patch(
            "afk_worker.subprocess.Popen", wraps=subprocess.Popen,
        ) as spawn:
            receipt = self.adapter.run_checks(worktree, checks, artifacts, time.monotonic() + 15, self.base)

        launches = [call for call in spawn.call_args_list if guard in call.args[0]]
        self.assertEqual(len(launches), 2)
        self.assertTrue(receipt["passed"])
        self.assertEqual(receipt["checks"][0]["argv"], checks[0])
        for launch, name in zip(launches, ("sandbox", "check-1")):
            with self.subTest(name=name):
                self.assertEqual(launch.args[0][:5], [sys.executable, "-I", "-S", "-c", guard])
                self.assertEqual(launch.kwargs["cwd"], worktree)
                startup = json.loads((artifacts / f"{name}.stderr").read_text(encoding="utf-8"))
                self.assertEqual(startup["isolated"], 1)
                self.assertEqual(startup["no_site"], 1)
                self.assertFalse(startup["site_loaded"])
                self.assertTrue(all(not Path(entry).is_relative_to(worktree) for entry in startup["paths"]))
        self.assertEqual((artifacts / "check-1.stdout").read_text(encoding="utf-8").strip(), str(worktree))

    def test_completed_leader_does_not_leave_its_process_group_running(self):
        sentinel = self.root / "late-output"
        child = f"import time; from pathlib import Path; time.sleep(.3); Path({str(sentinel)!r}).touch()"
        leader = f"import subprocess, sys; subprocess.Popen([sys.executable, '-c', {child!r}])"
        result = run_process([sys.executable, "-c", leader], self.root, self.root / "out", self.root / "err",
                             time.monotonic() + 5)
        self.assertEqual(result["exit_code"], 0)
        time.sleep(.45)
        self.assertFalse(sentinel.exists())
