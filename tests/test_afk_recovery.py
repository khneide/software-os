import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time
import unittest

import test_afk_coordinator as integration_tests
from afk_worker import create_worktree, local_git, run_process


CHILD = """
import json
import os
from pathlib import Path
import signal
import subprocess
import sys
import time

import afk_coordinator as coordinator
from afk_recovery import resume
from afk_worker import write_receipt
from test_afk_coordinator import ScriptedAdapter

mode, checkout, plan, approval = sys.argv[1:]
root = Path(plan).parent
definition = json.loads(Path(plan).read_text())
integration_ref = definition['integration_ref']
base_sha = definition['base_sha']


def stop():
    os.kill(os.getpid(), signal.SIGKILL)


class Adapter(ScriptedAdapter):
    def probe(self, worktree, scratch, artifacts, deadline):
        if mode == 'resume-hold':
            (root / 'resume-active').touch()
            while not (root / 'release-resume').is_file() and time.monotonic() < deadline:
                time.sleep(.02)
        return super().probe(worktree, scratch, artifacts, deadline)

    def run_ticket(self, definition, ticket, number, base, deadline):
        with (root / 'dispatches.jsonl').open('a') as dispatches:
            dispatches.write(json.dumps([ticket, number, base]) + '\\n')
        worker = super().run_ticket(definition, ticket, number, base, deadline)
        if mode in ('preparing-worker', 'live-worker', 'ambiguous-worker') and ticket == 'a':
            worker['approval_sha256'] = approval
            artifacts = Path(worker['artifacts'])
            (Path(worker['worktree']) / 'unfinished.txt').write_text('Keep unfinished work.\\n')
            worker['status'] = 'preparing'
            if mode == 'ambiguous-worker':
                (artifacts / 'worker.jsonl').touch()
            if mode == 'live-worker':
                process = subprocess.Popen(
                    [sys.executable, '-c', 'import time; time.sleep(30)'],
                    start_new_session=True, stdin=subprocess.DEVNULL,
                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                )
                worker.update(status='running', pid=process.pid)
            write_receipt(artifacts / 'worker.json', worker)
            stop()
        return worker

    def run_checks(self, worktree, checks, artifacts, deadline, revision):
        if mode == 'resume-bad-check' and worktree.name.startswith('a-1-integrated-checks'):
            (root / 'evaluator.json').write_text(json.dumps({'failed_checkouts': [worktree.name]}))
        return super().run_checks(worktree, checks, artifacts, deadline, revision)


real_git = coordinator.local_git
def git_with_initialization_break(checkout, *args):
    initial = 'update-ref' in args and '--create-reflog' in args
    if initial and mode == 'before-init':
        stop()
    result = real_git(checkout, *args)
    if initial and mode == 'after-init':
        stop()
    return result


real_update = coordinator.update_ref
def update_with_break(checkout, ref, sha, expected):
    a_candidate = ref == definition['ticket_ref_prefix'] + '/a/1'
    a_integration = ref == integration_ref and expected == base_sha
    if (mode == 'before-candidate' and a_candidate) or (mode == 'before-integration' and a_integration):
        stop()
    real_update(checkout, ref, sha, expected)
    if mode == 'after-integration' and a_integration:
        stop()


coordinator.local_git = git_with_initialization_break
coordinator.update_ref = update_with_break
if mode == 'resume-expired':
    current_time = time.time()
    time.time = lambda: current_time + 61
if mode.startswith('resume'):
    state = resume(checkout, plan, approval, Adapter())
else:
    state = coordinator.launch(checkout, plan, approval, Adapter())
print(json.dumps(state))
"""


class RecoveryTests(unittest.TestCase):
    setUp = integration_tests.CoordinatorTests.setUp
    fail_checks = integration_tests.CoordinatorTests.fail_checks
    read_state = integration_tests.CoordinatorTests.read_state

    def start(self, mode, approval=None):
        test_dir = str(Path(__file__).resolve().parent)
        environment = {**os.environ, "PYTHONPATH": os.pathsep.join((str(integration_tests.SCRIPTS), test_dir))}
        proc = subprocess.Popen(
            [sys.executable, "-c", CHILD, mode, self.checkout, self.plan_file,
             self.approval if approval is None else approval],
            env=environment, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.addCleanup(self.finish_process, proc)
        return proc

    @staticmethod
    def finish_process(proc):
        if proc.poll() is None:
            proc.kill()
        proc.communicate(timeout=5)

    def invoke(self, mode, status=0, approval=None):
        proc = self.start(mode, approval)
        stdout, stderr = proc.communicate(timeout=15)
        self.assertEqual(proc.returncode, status, stderr)
        if status == 0:
            result = json.loads(stdout)
            self.assertEqual(self.read_state(), result)
            return result
        return stderr

    def moves(self):
        return local_git(self.checkout, "rev-list", "--reverse", f"{self.base}..{self.integration_ref}").splitlines()

    def starts(self):
        return [json.loads(line) for line in (self.root / "dispatches.jsonl").read_text().splitlines()]

    def wait_for(self, predicate, description):
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            if predicate():
                return
            time.sleep(.02)
        self.fail(description)

    def test_actual_kill_after_git_change_resumes_exact_a_then_b_and_is_idempotent(self):
        self.invoke("after-integration", -signal.SIGKILL)
        interrupted = self.read_state()
        pending = interrupted["tickets"]["a"]["attempts"][0]
        candidate = pending["candidate_sha"]
        self.assertEqual(pending["phase"], "pending_integration")
        self.assertNotIn("integrated_checks", pending)
        self.assertEqual(interrupted["integration_sha"], self.base)
        self.assertEqual(self.moves(), [candidate])
        self.assertEqual(self.starts(), [["a", 1, self.base]])

        done = self.invoke("resume")
        accepted = done["tickets"]
        self.assertEqual(done["run_id"], interrupted["run_id"])
        self.assertEqual(done["deadline_at"], interrupted["deadline_at"])
        self.assertEqual(done["status"], "tickets_verified")
        self.assertEqual(accepted["a"]["accepted_commit"], candidate)
        self.assertEqual(len(accepted["a"]["attempts"]), 1)
        proof = accepted["a"]["attempts"][0]["integrated_checks"]
        self.assertTrue(proof["passed"])
        self.assertEqual(proof["revision"], candidate)
        self.assertEqual(self.starts()[1], ["b", 1, candidate])
        commits = [accepted[ticket]["accepted_commit"] for ticket in "abc"]
        self.assertEqual(self.moves(), commits)
        self.assertEqual(self.invoke("resume"), done)
        self.assertEqual(self.moves(), commits)
        self.assertEqual(len(self.starts()), 3)
        self.assertEqual(local_git(self.checkout, "rev-parse", "refs/heads/main"), self.base)

    def test_concurrent_resume_cannot_acquire_run_lock(self):
        self.invoke("after-integration", -signal.SIGKILL)
        first = self.start("resume-hold")
        self.wait_for((self.root / "resume-active").is_file, "First resume did not acquire the lock.")
        self.assertIn("holds this run's lock", self.invoke("resume", 1))
        self.assertEqual(len(self.starts()), 1)
        (self.root / "release-resume").touch()
        stdout, stderr = first.communicate(timeout=15)
        self.assertEqual(first.returncode, 0, stderr)
        self.assertEqual(json.loads(stdout)["status"], "tickets_verified")
        self.assertEqual([entry[:2] for entry in self.starts()], [["a", 1], ["b", 1], ["c", 1]])

    def test_preparing_worker_without_launch_can_retry_without_discarding_worktree(self):
        self.invoke("preparing-worker", -signal.SIGKILL)
        original = self.run_dir / "worktrees/a-1/unfinished.txt"
        self.assertEqual(original.read_text(), "Keep unfinished work.\n")
        state = self.invoke("resume")
        self.assertEqual(state["status"], "tickets_verified")
        self.assertEqual(state["tickets"]["a"]["attempts"][0]["phase"], "worker_interrupted")
        self.assertEqual(self.starts()[:2], [["a", 1, self.base], ["a", 2, self.base]])
        self.assertEqual(original.read_text(), "Keep unfinished work.\n")

    def test_ambiguous_worker_launch_leaves_old_attempt_pending(self):
        self.invoke("ambiguous-worker", -signal.SIGKILL)
        state = self.invoke("resume")
        self.assertEqual(state["status"], "paused")
        self.assertIn("without a process identity", state["reason"])
        self.assertEqual(self.starts(), [["a", 1, self.base]])
        self.assertEqual(self.moves(), [])

    def test_live_interrupted_worker_is_preserved_until_its_group_exits(self):
        self.invoke("live-worker", -signal.SIGKILL)
        receipt = json.loads((self.run_dir / "artifacts/a-1/worker.json").read_text())
        pid = receipt["pid"]

        def stop_worker():
            try:
                os.killpg(pid, signal.SIGKILL)
            except ProcessLookupError:
                pass

        self.addCleanup(stop_worker)
        state = self.invoke("resume")
        self.assertEqual(state["status"], "paused")
        self.assertIn("still be running", state["reason"])
        os.killpg(pid, 0)
        self.assertEqual(self.starts(), [["a", 1, self.base]])

        def exited():
            try:
                os.killpg(pid, 0)
            except ProcessLookupError:
                return True
            return False

        stop_worker()
        self.wait_for(exited, "The test worker did not exit.")
        done = self.invoke("resume")
        self.assertEqual(done["status"], "tickets_verified")
        self.assertEqual(self.starts()[:2], [["a", 1, self.base], ["a", 2, self.base]])
        self.assertTrue((self.run_dir / "worktrees/a-1/unfinished.txt").is_file())

    def test_worker_command_waits_for_the_durable_identity_write(self):
        sentinel = self.root / "released"
        command = [sys.executable, "-c", f"from pathlib import Path; Path({str(sentinel)!r}).touch()"]

        def fail_to_record(_pid):
            raise OSError("Could not write the host receipt.")

        with self.assertRaisesRegex(OSError, "host receipt"):
            run_process(command, self.root, self.root / "worker.out", self.root / "worker.err",
                        time.monotonic() + 3, on_start=fail_to_record)
        self.assertFalse(sentinel.exists())

    def test_worker_runtime_deadline_outlives_killed_coordinator(self):
        environment = {**os.environ, "PYTHONPATH": str(integration_tests.SCRIPTS)}
        program = """
from pathlib import Path
import sys
import time
from afk_worker import run_process

root = Path(sys.argv[1])
worker = "from pathlib import Path; import time; Path('started').touch(); time.sleep(3); Path('overrun').touch()"
run_process([sys.executable, '-c', worker], root, root / 'out', root / 'err', time.monotonic() + 2,
            on_start=lambda pid: (root / 'pid').write_text(str(pid)))
"""
        process = subprocess.Popen([sys.executable, "-c", program, self.root], env=environment)
        self.addCleanup(self.finish_process, process)
        self.wait_for((self.root / "started").is_file, "The bounded worker never started.")
        pid = int((self.root / "pid").read_text())
        process.kill()
        self.assertEqual(process.wait(timeout=5), -signal.SIGKILL)

        def exited():
            try:
                os.killpg(pid, 0)
            except ProcessLookupError:
                return True
            return False

        self.wait_for(exited, "The worker outlived its approved deadline after coordinator death.")
        self.assertFalse((self.root / "overrun").exists())

    def test_failed_integrated_check_keeps_dependents_pending_until_same_sha_passes(self):
        self.fail_checks("a-1-integrated-checks")
        failed = self.invoke("launch")
        attempt = failed["tickets"]["a"]["attempts"][0]
        candidate = attempt["candidate_sha"]
        self.assertEqual(attempt["phase"], "integrated_check_failed")
        self.assertFalse(attempt["integrated_checks"]["passed"])
        again = self.invoke("resume-bad-check")
        self.assertEqual(again["status"], "paused")
        self.assertEqual(self.starts(), [["a", 1, self.base]])
        self.assertEqual(self.moves(), [candidate])
        self.fail_checks()
        done = self.invoke("resume")
        result = done["tickets"]["a"]["attempts"][0]
        self.assertEqual(result["integrated_checks"]["revision"], candidate)
        self.assertTrue(result["integrated_checks"]["passed"])
        self.assertEqual([check["passed"] for check in result["prior_integrated_checks"]], [False, False])
        self.assertEqual(self.starts()[1], ["b", 1, candidate])

    def test_moved_integration_ref_and_owner_worktree_are_preserved(self):
        self.invoke("after-integration", -signal.SIGKILL)
        attempt = self.read_state()["tickets"]["a"]["attempts"][0]
        candidate = attempt["candidate_sha"]
        owner = self.root / "owner"
        create_worktree(self.checkout, owner, candidate)
        (owner / "feature.txt").write_text("base\na\nowner edit\n")
        local_git(owner, "add", "feature.txt")
        local_git(owner, "-c", "user.name=Owner", "-c", "user.email=owner@example.invalid",
                  "-c", "commit.gpgsign=false", "commit", "-m", "Owner work")
        owner_commit = local_git(owner, "rev-parse", "HEAD")
        local_git(self.checkout, "update-ref", self.integration_ref, owner_commit, candidate)
        (owner / "unfinished.txt").write_text("private draft\n")

        state = self.invoke("resume")
        self.assertEqual(state["status"], "paused")
        self.assertIn("Integration ref moved", state["reason"])
        self.assertEqual(self.moves(), [candidate, owner_commit])
        self.assertEqual(self.starts(), [["a", 1, self.base]])
        self.assertEqual(local_git(self.checkout, "rev-parse", attempt["candidate_ref"]), candidate)
        self.assertEqual((owner / "unfinished.txt").read_text(), "private draft\n")

    def test_resume_revalidates_approval_before_reconciliation(self):
        self.invoke("after-integration", -signal.SIGKILL)
        before = self.read_state()
        moves = self.moves()
        self.assertIn("approval", self.invoke("resume", 1, "0" * 64))
        ticket = self.checkout / "a.md"
        ticket.write_text(ticket.read_text().replace("Record ticket a.", "Record ticket a from the approved base."))
        self.assertIn("approval", self.invoke("resume", 1))
        self.assertEqual(self.read_state(), before)
        self.assertEqual(self.moves(), moves)
        self.assertEqual(len(self.starts()), 1)

    def test_resume_keeps_original_deadline_after_git_has_advanced(self):
        self.invoke("after-integration", -signal.SIGKILL)
        interrupted = self.read_state()
        moves = self.moves()
        expired = self.invoke("resume-expired")
        self.assertIn("runtime expired", expired["reason"])
        self.assertEqual(expired["deadline_at"], interrupted["deadline_at"])
        self.assertEqual(self.moves(), moves)
        self.assertEqual(self.starts(), [["a", 1, self.base]])
        self.assertNotIn("integrated_checks", expired["tickets"]["a"]["attempts"][0])

    def test_reconcile_before_candidate_update_or_before_integration_update(self):
        for cut, phase in (("before-candidate", "candidate_recorded"), ("before-integration", "pending_integration")):
            with self.subTest(cut=cut):
                # Each cut has its own approved run and complete Git fixture.
                self.setUp()
                self.invoke(cut, -signal.SIGKILL)
                attempt = self.read_state()["tickets"]["a"]["attempts"][0]
                self.assertEqual(attempt["phase"], phase)
                self.assertEqual(self.moves(), [])
                done = self.invoke("resume")
                self.assertEqual(done["tickets"]["a"]["accepted_commit"], attempt["candidate_sha"])
                self.assertEqual([entry[:2] for entry in self.starts()], [["a", 1], ["b", 1], ["c", 1]])

    def test_resume_before_or_after_initial_ref_creation(self):
        for cut in ("before-init", "after-init"):
            with self.subTest(cut=cut):
                self.setUp()
                self.invoke(cut, -signal.SIGKILL)
                started = self.read_state()
                self.assertIsNone(started["integration_sha"])
                self.assertFalse((self.root / "dispatches.jsonl").exists())
                done = self.invoke("resume")
                self.assertEqual(done["run_id"], started["run_id"])
                self.assertEqual(done["status"], "tickets_verified")

    def test_initial_ref_without_run_reflog_is_preserved(self):
        self.invoke("before-init", -signal.SIGKILL)
        local_git(self.checkout, "update-ref", self.integration_ref, self.base)
        state = self.invoke("resume")
        self.assertEqual(state["status"], "paused")
        self.assertIn("no matching run receipt", state["reason"])
        self.assertEqual(local_git(self.checkout, "rev-parse", self.integration_ref), self.base)
        self.assertFalse((self.root / "dispatches.jsonl").exists())
