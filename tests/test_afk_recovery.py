import hashlib
import inspect
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time
import unittest

import test_afk_coordinator as integration_tests
from afk_worker import create_worktree, local_git, run_process
from installation_fixtures import project_installation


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
from afk_worker import dispatch_reason, model_receipt, write_receipt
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
        if mode in ('model-receipt', 'model-trace') and ticket == 'a':
            worker.update(approval_sha256=approval, **model_receipt(definition))
            artifacts = Path(worker['artifacts'])
            message = 'model rerouted: gpt-6.2-sol -> gpt-6.2-astra (fixture)'
            if mode == 'model-receipt':
                worker.update(status='blocked', effective_model='gpt-6.2-astra', dispatch_error={
                    'kind': 'model_rerouted', 'message': message,
                })
                worker['reason'] = dispatch_reason(worker)
            else:
                process = subprocess.Popen([sys.executable, '-c', 'pass'], start_new_session=True)
                process.wait()
                worker.update(status='running', pid=process.pid)
                (artifacts / 'worker.jsonl').write_text(json.dumps({
                    'type': 'item.completed', 'item': {'type': 'error', 'message': message},
                }) + '\\n')
            write_receipt(artifacts / 'worker.json', worker)
            stop()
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


real_publish = coordinator.publish_directory
def wait_for_publication_test(marker, release):
    (root / marker).touch()
    deadline = time.monotonic() + 10
    while not (root / release).is_file():
        if time.monotonic() >= deadline:
            raise RuntimeError('Test did not release the staged run.')
        time.sleep(.02)


def publish_with_break(staging, destination):
    if mode == 'before-publication':
        stop()
    if mode == 'stage-race':
        wait_for_publication_test(f'staged-{os.getpid()}', 'publish-staged')
    real_publish(staging, destination)
    if mode == 'after-publication':
        wait_for_publication_test('run-published', 'stop-after-publication')
        stop()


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
coordinator.publish_directory = publish_with_break
coordinator.update_ref = update_with_break
if mode == 'resume-expired':
    current_time = time.time()
    time.time = lambda: current_time + 61
if mode == 'resume-final':
    from functools import partial
    from afk_handback import write_handback
    from test_afk_handback import RecordingReviewer

    finalize = partial(write_handback, plan_file=plan, reviewer=RecordingReviewer())
    state = resume(checkout, plan, approval, Adapter(), finalize=finalize)
elif mode.startswith('resume'):
    state = resume(checkout, plan, approval, Adapter())
else:
    state = coordinator.launch(checkout, plan, approval, Adapter())
print(json.dumps(state))
"""


class RecoveryTests(unittest.TestCase):
    setUp = integration_tests.CoordinatorTests.setUp
    fail_checks = integration_tests.CoordinatorTests.fail_checks
    read_state = integration_tests.CoordinatorTests.read_state

    def start(self, mode, approval=None, *, scripts=None):
        test_dir = str(Path(__file__).resolve().parent)
        path = scripts if scripts is not None else integration_tests.SCRIPTS
        environment = {**os.environ, "PYTHONPATH": os.pathsep.join((str(path), test_dir))}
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

    def invoke(self, mode, status=0, approval=None, *, scripts=None):
        proc = self.start(mode, approval, scripts=scripts)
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

    def staged_runs(self):
        return list(self.root.glob(".software-os-run-*"))

    def assert_initial_record(self, state):
        self.assertEqual(state["status"], "initializing")
        self.assertEqual(state["approval_sha256"], self.approval)
        definition = state["definition"]
        self.assertEqual(definition["run_dir"], str(self.run_dir))
        self.assertEqual(definition["artifact_dir"], str(self.run_dir / "artifacts"))
        self.assertEqual(definition["worktree_root"], str(self.run_dir / "worktrees"))
        self.assertNotIn(".software-os-run-", json.dumps(state))
        self.assertIsNone(state["integration_sha"])
        self.assertEqual(local_git(self.checkout, "for-each-ref", self.integration_ref), "")
        self.assertFalse((self.root / "dispatches.jsonl").exists())

    def initialization_messages(self):
        return [
            line for line in local_git(self.checkout, "reflog", "show", "--format=%gs", self.integration_ref).splitlines()
            if line.startswith("Initialize Software OS run ")
        ]

    def test_kill_before_run_publication_allows_same_approval_to_launch(self):
        self.invoke("before-publication", -signal.SIGKILL)
        self.assertFalse(self.run_dir.exists())
        staging, = self.staged_runs()
        interrupted = json.loads((staging / "artifacts/run.json").read_text())
        self.assert_initial_record(interrupted)

        done = self.invoke("launch")
        self.assertEqual(done["status"], "tickets_verified")
        self.assertNotEqual(done["run_id"], interrupted["run_id"])
        self.assertEqual(self.staged_runs(), [staging])
        self.assertEqual(self.initialization_messages(), [f"Initialize Software OS run {done['run_id']}"])

    def test_kill_after_run_publication_resumes_initial_journal(self):
        process = self.start("after-publication")
        self.wait_for((self.root / "run-published").is_file, "The launch did not publish the staged run.")
        interrupted = self.read_state()
        self.assert_initial_record(interrupted)
        self.assertEqual(self.staged_runs(), [])
        self.assertTrue((self.run_dir / "execution/software-os/scripts/afk.py").is_file())
        self.assertTrue((self.run_dir / "worktrees").is_dir())
        self.assertIn("holds this run's lock", self.invoke("resume", 1))
        self.assertEqual(self.read_state(), interrupted)
        (self.root / "stop-after-publication").touch()
        _, stderr = process.communicate(timeout=15)
        self.assertEqual(process.returncode, -signal.SIGKILL, stderr)

        done = self.invoke("resume-final")
        self.assertEqual(done["status"], "tickets_verified")
        self.assertEqual(done["run_id"], interrupted["run_id"])
        self.assertEqual(done["deadline_at"], interrupted["deadline_at"])
        self.assertEqual(self.initialization_messages(), [f"Initialize Software OS run {done['run_id']}"])
        report = json.loads(Path(done["handback"]["handback"]).read_text())
        self.assertEqual(report["journal"], str(self.run_dir / "artifacts/run.json"))
        self.assertIn(self.approval, report["resume_command"])
        self.assertIn(str(self.plan_file), report["resume_command"])
        self.assertNotIn(".software-os-run-", json.dumps(report["resume_command"]))

    def test_competing_launches_publish_one_identity_and_initialize_once(self):
        first, second = self.start("stage-race"), self.start("stage-race")
        self.wait_for(lambda: len(list(self.root.glob("staged-*"))) == 2, "Both launches did not stage a run.")
        self.assertFalse(self.run_dir.exists())
        self.assertEqual(len(self.staged_runs()), 2)
        (self.root / "publish-staged").touch()
        processes = {process: process.communicate(timeout=15) for process in (first, second)}
        self.assertCountEqual([process.returncode for process in processes], [0, 1], processes)
        for process, (stdout, stderr) in processes.items():
            if process.returncode == 0:
                self.assertEqual(json.loads(stdout), self.read_state())
            else:
                self.assertIn("Use a fresh run directory", stderr)
        state = self.read_state()
        self.assertEqual(state["status"], "tickets_verified")
        self.assertEqual(self.initialization_messages(), [f"Initialize Software OS run {state['run_id']}"])
        self.assertEqual(self.staged_runs(), [])

    def test_publication_keeps_empty_and_nonempty_destinations_created_after_preflight(self):
        for occupied in (False, True):
            with self.subTest(occupied=occupied):
                self.setUp()
                process = self.start("stage-race")
                self.wait_for(lambda: any(self.root.glob("staged-*")), "The launch did not stage a run.")
                self.run_dir.mkdir()
                unrelated = self.run_dir / "unrelated"
                if occupied:
                    unrelated.write_text("Keep this directory.")
                before = self.run_dir.stat()
                (self.root / "publish-staged").touch()
                _, stderr = process.communicate(timeout=15)
                self.assertEqual(process.returncode, 1, stderr)
                self.assertIn("Use a fresh run directory", stderr)
                self.assertTrue(os.path.samestat(before, self.run_dir.stat()))
                self.assertEqual(list(self.run_dir.iterdir()), [unrelated] if occupied else [])
                self.assertEqual(self.staged_runs(), [])
                self.assertEqual(local_git(self.checkout, "for-each-ref", self.integration_ref), "")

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

    def test_installed_upgrade_resumes_frozen_release_and_authenticates_it_before_dispatch(self):
        source = integration_tests.SCRIPTS.parents[2]
        home = self.root / "home"
        home.mkdir()
        env = {**os.environ, "HOME": str(home), "CODEX_HOME": str(home / ".codex")}
        subprocess.run(
            [sys.executable, source / "scripts/install_codex.py"], cwd=self.checkout,
            env=env, check=True, capture_output=True,
        )
        installation = project_installation(self.checkout)
        scripts = installation.skill_dir / "scripts"
        current = installation.current_skill_dir / "scripts/afk.py"

        def cli(action, *args, plan=None):
            return subprocess.run(
                [sys.executable, current, action, "--checkout", self.checkout,
                 "--plan", self.plan_file if plan is None else plan, *args],
                capture_output=True, text=True,
            )

        # Only the model and reviewer are substituted. The installed scheduler, archive
        # selection, Git operations, and checks are the same as the public CLI.
        worker = scripts / "afk_worker.py"
        worker_source = worker.read_text()
        worker.write_text(worker_source + "\n" + inspect.getsource(integration_tests.ScriptedAdapter) + """

class ReleaseA(ScriptedAdapter):
    def probe(self, worktree, scratch, artifacts, deadline):
        write_receipt(artifacts / "sandbox.json", {"passed": True, "release": "A"})
        return True

CodexAdapter = ReleaseA
""")
        handback = scripts / "afk_handback.py"
        handback.write_text(handback.read_text() + """

class FixtureReviewer(CodexReviewer):
    def __init__(self):
        pass

    def prove_read_only(self, worktree, scratch, artifacts, patch, deadline):
        pass

    def review_turn(self, coord, worktree, scratch, artifacts, guidance, inputs, binding, used_threads):
        artifacts.mkdir()
        receipt = {
            **binding, "thread_id": f"release-A-review-{artifacts.name}", "verdict": "passed",
            "blockers": [], "summary": "The frozen release received the exact patch.",
            "exit_code": 0, "timed_out": False, "turn_completed": True, "denied": False,
            **model_receipt(coord.definition),
        }
        write_receipt(artifacts / "receipt.json", receipt)
        return receipt

CodexReviewer = FixtureReviewer
""")
        prepared = cli("prepare")
        self.assertEqual(prepared.returncode, 0, prepared.stderr)
        a = json.loads(prepared.stdout)
        self.approval = a["approval_sha256"]
        self.invoke("after-integration", -signal.SIGKILL, scripts=scripts)
        interrupted = self.read_state()
        a_commit, = self.moves()
        self.assertEqual(interrupted["definition"], a["definition"])
        self.assertEqual(interrupted["tickets"]["a"]["attempts"][0]["phase"], "pending_integration")

        release_b = self.root / "release-b"
        for name in ("scripts", "skills", "vendor"):
            shutil.copytree(source / name, release_b / name, ignore=shutil.ignore_patterns("__pycache__"))
        worker_b = release_b / "skills/software-os/scripts/afk_worker.py"
        worker_b.write_text(worker_source + """

class ReleaseB:
    def probe(self, worktree, scratch, artifacts, deadline):
        write_receipt(artifacts / "sandbox.json", {"passed": False, "release": "B"})
        return False

CodexAdapter = ReleaseB
""")
        lock_path = release_b / "vendor/mattpocock-skills.lock.json"
        lock = json.loads(lock_path.read_text())
        tdd = release_b / "vendor/mattpocock-skills" / lock["skills"]["tdd"]["path"]
        notes = tdd / "tests.md"
        notes.write_text(notes.read_text() + "\nRelease B fixture guidance.\n")
        checksums = {path.relative_to(tdd).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
                     for path in tdd.rglob("*") if path.is_file()}
        lock["skills"]["tdd"]["sha256"] = hashlib.sha256(
            json.dumps(checksums, sort_keys=True).encode()
        ).hexdigest()
        lock["revision"] = "b" * 40
        lock_path.write_text(json.dumps(lock))
        upgraded = subprocess.run(
            [sys.executable, release_b / "scripts/install_codex.py", "upgrade", "--project"],
            cwd=self.checkout, env=env, capture_output=True, text=True,
        )
        self.assertEqual(upgraded.returncode, 0, upgraded.stderr)
        shutil.rmtree(installation.root)

        new_plan = json.loads(self.plan_file.read_text())
        new_plan.update(run_dir=str(self.root / "new-run"), integration_ref="refs/heads/new/integration",
                        ticket_ref_prefix="refs/heads/new/tickets")
        new_plan_file = self.root / "new-plan.json"
        new_plan_file.write_text(json.dumps(new_plan))
        prepared = cli("prepare", plan=new_plan_file)
        self.assertEqual(prepared.returncode, 0, prepared.stderr)
        b = json.loads(prepared.stdout)
        self.assertNotEqual(a["definition"]["execution"], b["definition"]["execution"])
        self.assertEqual(b["definition"]["execution"]["upstream_revision"], "b" * 40)
        b_approval = ("--approval", b["approval_sha256"])
        self.assertEqual(cli("preflight", *b_approval, plan=new_plan_file).returncode, 0)
        launched = cli("launch", *b_approval, plan=new_plan_file)
        self.assertEqual(launched.returncode, 1, launched.stderr)
        self.assertEqual(json.loads(launched.stdout)["status"], "paused")
        b_run = json.loads((self.root / "new-run/artifacts/run.json").read_text())
        self.assertEqual(b_run["definition"], b["definition"])
        self.assertEqual(b_run["approval_sha256"], b["approval_sha256"])
        self.assertEqual(json.loads(Path(b_run["launch_authority"]["receipt"]).read_text())["release"], "B")

        approval = ("--approval", self.approval)
        directory = self.run_dir / "execution"
        copy = self.root / "temporarily-unavailable"
        directory.rename(copy)
        refused = cli("resume", *approval)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("Cannot read the approved execution bundle", refused.stderr)
        copy.rename(directory)

        entry = directory / "software-os/scripts/afk.py"
        entry_bytes = entry.read_bytes()
        entry.chmod(0o600)
        executed = self.root / "executed-tampered-entry"
        entry.write_text(f"from pathlib import Path\nPath({str(executed)!r}).touch()\n" + entry_bytes.decode())
        refused = cli("resume", *approval)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("approved execution bundle changed", refused.stderr)
        self.assertFalse(executed.exists())
        entry.write_bytes(entry_bytes)
        entry.chmod(0o400)

        spec = self.checkout / "spec.md"
        original = spec.read_bytes()
        spec.write_bytes(original + b"Changed after approval.\n")
        refused = cli("resume", *approval)
        self.assertNotEqual(refused.returncode, 0)
        self.assertIn("Stale or mismatched approval", refused.stderr)
        spec.write_bytes(original)
        self.assertEqual(self.read_state(), interrupted)
        self.assertEqual(self.moves(), [a_commit])
        self.assertEqual(self.starts(), [["a", 1, self.base]])

        self.model_config.unlink()
        accepted = cli("resume", *approval)
        self.assertEqual(accepted.returncode, 0, accepted.stderr)
        handback = json.loads(accepted.stdout)
        done = self.read_state()
        self.assertEqual(handback["status"], "verified")
        self.assertEqual(done["definition"], a["definition"])
        self.assertNotIn(b"Release B fixture guidance.", (directory / "upstream/tdd/tests.md").read_bytes())
        self.assertEqual(done["approval_sha256"], self.approval)
        self.assertEqual(done["run_id"], interrupted["run_id"])
        self.assertEqual(done["tickets"]["a"]["accepted_commit"], a_commit)
        self.assertEqual(done["tickets"]["a"]["attempts"][0]["integrated_checks"]["revision"], a_commit)
        self.assertEqual([len(ticket["attempts"]) for ticket in done["tickets"].values()], [1, 1, 1])
        probe = Path(done["resume_authority"][0]["receipt"])
        self.assertEqual(json.loads(probe.read_text())["release"], "A")
        report = json.loads(Path(handback["handback"]).read_text())
        self.assertEqual(report["requested_model"], a["definition"]["model"])
        self.assertEqual(report["requested_reasoning_effort"], a["definition"]["reasoning_effort"])
        review = report["verification"]["review"]
        self.assertEqual(review["requested_model"], report["requested_model"])
        self.assertEqual(review["requested_reasoning_effort"], report["requested_reasoning_effort"])
        self.assertEqual(report["resume_command"][1], str(current))
        self.assertFalse(any(directory.rglob("__pycache__")))
        refs = self.moves()
        repeated = cli("resume", *approval)
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertEqual(json.loads(repeated.stdout), handback)
        self.assertEqual(self.read_state(), done)
        self.assertEqual(self.moves(), refs)
        removed = subprocess.run(
            [sys.executable, release_b / "scripts/install_codex.py", "uninstall", "--project"],
            cwd=self.checkout, env=env, capture_output=True, text=True,
        )
        self.assertEqual(removed.returncode, 0, removed.stderr)
        self.assertFalse(current.exists())
        self.assertEqual(entry.read_bytes(), entry_bytes)
        self.assertEqual(self.read_state(), done)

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

    def test_interrupted_native_model_stop_preserves_evidence_and_never_dispatches_again(self):
        for mode in ("model-receipt", "model-trace"):
            with self.subTest(mode=mode):
                self.setUp()
                self.invoke(mode, -signal.SIGKILL)
                state = self.invoke("resume-final")
                self.assertEqual(state["status"], "paused")
                self.assertEqual(state["handback"]["status"], "paused")
                self.assertIn("gpt-6.2-sol / medium", state["reason"])
                attempt, = state["tickets"]["a"]["attempts"]
                self.assertEqual(attempt["phase"], "model_selection_failed")
                self.assertEqual(attempt["worker"]["dispatch_error"]["kind"], "model_rerouted")
                self.assertEqual(attempt["worker"]["effective_model"], "gpt-6.2-astra")
                self.assertEqual(self.starts(), [["a", 1, self.base]])
                self.assertEqual(self.moves(), [])
                self.assertEqual(self.invoke("resume-final"), state)
                self.assertEqual(self.starts(), [["a", 1, self.base]])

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
