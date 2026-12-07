"""Schedule and integrate tickets for one approved Software OS run."""

from contextlib import contextmanager
import ctypes
import errno
import fcntl
import os
from pathlib import Path
import shutil
import sys
from tempfile import mkdtemp
import time
from uuid import uuid4

from afk import (
    COMMIT_ID,
    PreflightError,
    RETAINED_SCHEMAS,
    exact_check,
    planned_location,
    require_base,
    require_fresh_destination,
    resolve_definition,
    resume_record,
    revalidate_definition,
    verify_approval,
)
from afk_bundle import capture, require_running_release, retain, verify
from afk_worker import (
    MODEL_STOP, SCRATCH, CodexAdapter, WorkerError, create_worktree, local_git, model_selection_failed, write_receipt,
)


class CoordinationError(Exception):
    """A run cannot safely continue from its observed Git or journal state."""


@contextmanager
def run_lock(run_dir):
    """Serialize state reads, worker dispatch, and ref updates for this run."""
    fd = os.open(Path(run_dir) / "run.lock", os.O_RDWR | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    try:
        try:
            fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError as error:
            raise CoordinationError("Another coordinator holds this run's lock.") from error
        yield
    finally:
        os.close(fd)


def sync_directory(directory):
    fd = os.open(directory, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def sync_staged_directories(directory):
    for entry in directory.iterdir():
        if entry.is_dir():
            sync_staged_directories(entry)
    sync_directory(directory)


def publish_directory(staging, destination):
    """Atomically publish a directory while keeping any occupied destination intact."""
    library = ctypes.CDLL(None, use_errno=True)
    source = os.fsencode(staging)
    target = os.fsencode(destination)
    unsupported = "This host or filesystem does not support exclusive run directory publication."
    try:
        if sys.platform == "darwin":
            rename = library.renamex_np
            rename.argtypes = [ctypes.c_char_p, ctypes.c_char_p, ctypes.c_uint]
            rename.restype = ctypes.c_int
            result = rename(source, target, 0x4)  # RENAME_EXCL
        elif sys.platform == "linux":
            rename = library.renameat2
            rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
            rename.restype = ctypes.c_int
            result = rename(-100, source, -100, target, 1)  # AT_FDCWD, RENAME_NOREPLACE
        else:
            raise CoordinationError(unsupported)
    except AttributeError as error:
        raise CoordinationError(unsupported) from error
    if result == 0:
        return
    error = ctypes.get_errno()
    if error in (errno.EEXIST, errno.ENOTEMPTY):
        raise CoordinationError(f"Use a fresh run directory: {destination}")
    if error in (errno.ENOSYS, errno.ENOTSUP, errno.EINVAL):
        raise CoordinationError(unsupported)
    raise OSError(error, os.strerror(error), str(destination))


def new_state(definition, approval):
    started_at = time.time()
    return {
        "schema_version": 1,
        "run_id": uuid4().hex,
        "approval_sha256": approval,
        "definition": definition,
        "started_at": started_at,
        "deadline_at": started_at + definition["limits"]["runtime_seconds"],
        "integration_sha": None,
        "status": "initializing",
        "tickets": {
            ticket["id"]: {"status": "pending", "attempts": []}
            for ticket in definition["tickets"]
        },
    }


def ready_tickets(state):
    """Only verification of a prerequisite can release a dependent ticket."""
    tickets = state["tickets"]
    return [
        ticket["id"] for ticket in state["definition"]["tickets"]
        if tickets[ticket["id"]]["status"] == "pending"
        and all(tickets[parent]["status"] == "verified" for parent in ticket["depends_on"])
    ]


def direct_ref_tip(checkout, ref):
    refs = local_git(checkout, "for-each-ref", "--format=%(refname)%00%(objectname)%00%(symref)", ref)
    for line in refs.splitlines():
        name, oid, symbolic_target = line.split("\0")
        if name == ref:
            if symbolic_target:
                raise CoordinationError(f"Expected a direct ref at {ref}, found a symbolic ref.")
            return oid
    return None


def require_integration_unchecked(checkout, ref):
    worktrees = local_git(checkout, "worktree", "list", "--porcelain", "-z")
    if f"branch {ref}" in worktrees.split("\0"):
        raise CoordinationError(f"The integration branch is checked out in another worktree: {ref}")


def update_ref(checkout, ref, sha, expected):
    local_git(checkout, "update-ref", "--no-deref", ref, sha, expected)


class Coordinator:
    def __init__(self, state, adapter, plan_file):
        self.state = state
        self.definition = state["definition"]
        self.adapter = adapter
        self.plan_file = plan_file
        self.checkout = Path(self.definition["checkout"])
        self.artifacts = Path(self.definition["artifact_dir"])
        self.worktrees = Path(self.definition["worktree_root"])
        self.journal = self.artifacts / "run.json"
        self.integration_ref = self.definition["integration_ref"]
        self.deadline = time.monotonic() + max(0, state["deadline_at"] - time.time())

    def save(self):
        write_receipt(self.journal, self.state)

    def require_base(self):
        require_base(self.checkout, self.definition["base_ref"], self.definition["base_sha"])

    def prove_worker_boundary(self, name="launch-authority"):
        """Check write confinement before creating source refs or worktrees."""
        worktree = self.worktrees / name
        artifacts = self.artifacts / name
        scratch = worktree / SCRATCH
        worktree.mkdir(mode=0o700)
        artifacts.mkdir(mode=0o700)
        scratch.mkdir(mode=0o700)
        (worktree / ".git").write_bytes(b"Software OS launch authority probe\n")
        passed = self.adapter.probe(worktree, scratch, artifacts, self.deadline)
        evidence = {"passed": passed, "receipt": str(artifacts / "sandbox.json")}
        if name == "launch-authority":
            self.state["launch_authority"] = evidence
        else:
            self.state.setdefault("resume_authority", []).append(evidence)
        self.save()
        if not passed:
            raise CoordinationError("The adapter could not prove the approved worker boundary.")

    def initialize_integration(self):
        if self.runtime_expired():
            raise CoordinationError("The approved runtime is exhausted.")
        self.require_base()
        require_integration_unchecked(self.checkout, self.integration_ref)
        base = self.definition["base_sha"]
        local_git(
            self.checkout, "-c", "user.name=Software OS", "-c", "user.email=software-os@localhost",
            "update-ref", "--no-deref", "--create-reflog", "-m", self.initialization_message(),
            self.integration_ref, base, "0" * len(base),
        )
        self.finish_initialization()

    def initialization_message(self):
        return f"Initialize Software OS run {self.state['run_id']}"

    def finish_initialization(self):
        self.state.update(status="running", reason=None, integration_sha=self.definition["base_sha"])
        self.save()

    def require_integration_tip(self, expected):
        self.require_base()
        require_integration_unchecked(self.checkout, self.integration_ref)
        observed = direct_ref_tip(self.checkout, self.integration_ref)
        if observed != expected:
            raise CoordinationError(
                f"Integration ref moved from {expected} to {observed or 'missing'}. "
                "The coordinator preserved the observed ref."
            )

    def runtime_expired(self):
        return time.monotonic() >= self.deadline

    def schedule(self):
        """Run ready tickets in the approved order using one integration owner."""
        while self.state["status"] == "running":
            try:
                self.require_integration_tip(self.state["integration_sha"])
                ready = ready_tickets(self.state)
                if not ready or self.runtime_expired():
                    self.finish_scheduling()
                else:
                    self.run_ticket(ready[0])
            except (CoordinationError, PreflightError, WorkerError, OSError) as error:
                self.pause(str(error))
        return self.state

    def finish_scheduling(self):
        tickets = self.state["tickets"]
        for spec in self.definition["tickets"]:
            ticket = tickets[spec["id"]]
            if ticket["status"] != "pending":
                continue
            dependencies = [name for name in spec["depends_on"] if tickets[name]["status"] != "verified"]
            reason = "The approved runtime is exhausted."
            if dependencies:
                reason = f"Waiting for verified prerequisites: {', '.join(dependencies)}."
            ticket.update(status="blocked", reason=reason, blocked_by=dependencies)
        status = "tickets_verified" if all(t["status"] == "verified" for t in tickets.values()) else "partial"
        self.state.update(status=status, scheduling_finished_at=time.time())
        self.save()

    def run_ticket(self, ticket_id):
        if self.definition["schema_version"] in RETAINED_SCHEMAS:
            verify(self.definition)
            revalidate_definition(self.checkout, self.plan_file, self.definition, self.state["approval_sha256"])
        ticket = self.state["tickets"][ticket_id]
        number = len(ticket["attempts"]) + 1
        if number > self.definition["limits"]["attempts_per_ticket"]:
            raise CoordinationError(f"Attempt allowance exhausted for {ticket_id}.")
        attempt = {
            "run_id": self.state["run_id"],
            "approval_sha256": self.state["approval_sha256"],
            "ticket": ticket_id,
            "number": number,
            "expected_integration_sha": self.state["integration_sha"],
            "phase": "dispatching",
            "started_at": time.time(),
        }
        ticket["attempts"].append(attempt)
        ticket.update(status="running", reason=None)
        self.save()
        base = attempt["expected_integration_sha"]
        worker = self.adapter.run_ticket(self.definition, ticket_id, number, base, self.deadline)
        if (worker.get("ticket"), worker.get("attempt"), worker.get("base")) != (ticket_id, number, base):
            raise CoordinationError(f"Worker receipt did not match the assignment for {ticket_id}.")
        attempt["worker"] = worker
        self.save()
        if model_selection_failed(worker):
            self.stop_for_model(attempt)
            return
        if worker["status"] != "candidate":
            self.fail_attempt(
                attempt, "worker_failed", worker.get("reason", "The worker provided no usable candidate."),
                retryable=worker["status"] == "failed",
            )
            return

        if self.runtime_expired():
            self.fail_attempt(attempt, "runtime_exhausted", "The approved runtime is exhausted.", retryable=False)
            return
        self.record_candidate(attempt)
        checks = self.verify_revision(attempt, "candidate")
        attempt["candidate_checks"] = checks
        if not checks["passed"]:
            ran_checks = bool(checks["checks"])
            reason = "Checks failed on the candidate SHA." if ran_checks else "Could not run checks in the approved sandbox."
            self.fail_attempt(
                attempt, "candidate_checks_failed", reason, retryable=ran_checks,
            )
            return
        if self.runtime_expired():
            self.fail_attempt(attempt, "runtime_exhausted", "The approved runtime is exhausted.", retryable=False)
            return
        self.integrate(attempt)

    def record_candidate(self, attempt):
        worker = attempt["worker"]
        tree = worker.get("candidate_tree")
        if not isinstance(tree, str) or not COMMIT_ID.fullmatch(tree):
            raise CoordinationError("The worker did not return an exact candidate tree ID.")
        if local_git(self.checkout, "cat-file", "-t", tree) != "tree":
            raise CoordinationError(f"Candidate {tree} is not a Git tree.")
        ticket_id, number = attempt["ticket"], attempt["number"]
        base = attempt["expected_integration_sha"]
        commit = local_git(
            self.checkout, "-c", "commit.gpgsign=false", "-c", "user.name=Software OS",
            "-c", "user.email=software-os@localhost", "commit-tree", tree, "-p", base,
            "-m", f"Implement {ticket_id}",
            "-m", f"Software OS run {self.state['run_id']}, attempt {number}.",
        )
        changed = local_git(self.checkout, "diff-tree", "--no-commit-id", "--name-status", "--no-ext-diff", "-r", base, commit)
        if not changed:
            raise CoordinationError(f"Candidate for {ticket_id} has no changes relative to {base}.")
        candidate_ref = f"{self.definition['ticket_ref_prefix']}/{ticket_id}/{number}"
        attempt.update(
            phase="candidate_recorded", candidate_sha=commit, candidate_ref=candidate_ref, changed_paths=changed.splitlines(),
        )
        self.save()
        update_ref(self.checkout, candidate_ref, commit, "0" * len(base))

    def verify_revision(self, attempt, stage, *, suffix=""):
        name = f"{attempt['ticket']}-{attempt['number']}-{stage}-checks{suffix}"
        worktree = self.worktrees / name
        artifacts = self.artifacts / name
        commit = attempt["candidate_sha"]
        for path in (worktree, artifacts):
            if path.resolve() != path:
                raise CoordinationError(f"Verification destination must remain canonical: {path}")
        create_worktree(self.checkout, worktree, commit)
        commands = self.definition["checks"]
        checks = self.adapter.run_checks(worktree, commands, artifacts, self.deadline, commit)
        if (not isinstance(checks, dict) or checks.get("revision") != commit
                or local_git(worktree, "rev-parse", "HEAD") != commit):
            raise CoordinationError("Verification receipt did not match the checked out candidate.")
        if type(checks.get("passed")) is not bool or not isinstance(checks.get("checks"), list):
            raise CoordinationError("Verification receipt did not contain a check outcome.")
        if checks["passed"] and not exact_check(checks, commit, commands):
            raise CoordinationError("Verification receipt did not verify the approved commands.")
        if local_git(worktree, "status", "--porcelain", "--untracked-files=no"):
            checks = {**checks, "passed": False, "reason": "Verification modified tracked files."}
        return {**checks, "artifacts": str(artifacts), "worktree": str(worktree)}

    def integrate(self, attempt):
        expected = attempt["expected_integration_sha"]
        commit = attempt["candidate_sha"]
        attempt["phase"] = "pending_integration"
        self.save()
        try:
            self.require_integration_tip(expected)
            update_ref(self.checkout, self.integration_ref, commit, expected)
        except (CoordinationError, PreflightError) as error:
            self.pause(f"Integration could not advance. {error}", attempt, "integration_conflict")
            return
        attempt.update(phase="integrated_checks", resulting_sha=commit, integrated_at=time.time())
        self.save()
        self.complete_integration(attempt)

    def complete_integration(self, attempt, *, suffix=""):
        commit = attempt["candidate_sha"]
        self.require_integration_tip(commit)
        checks = self.verify_revision(attempt, "integrated", suffix=suffix)
        attempt["integrated_checks"] = checks
        if not checks["passed"]:
            self.pause(
                "Checks failed at the integrated SHA. The integration ref is preserved for review.",
                attempt, "integrated_check_failed",
            )
            return
        self.require_integration_tip(commit)
        attempt.update(phase="verified", finished_at=time.time())
        self.state["tickets"][attempt["ticket"]].update(status="verified", accepted_commit=commit, reason=None)
        self.state["integration_sha"] = commit
        self.save()

    def fail_attempt(self, attempt, phase, reason, *, retryable):
        attempt.update(phase=phase, reason=reason, finished_at=time.time())
        exhausted = attempt["number"] >= self.definition["limits"]["attempts_per_ticket"]
        status = "pending" if retryable and not exhausted else "blocked"
        self.state["tickets"][attempt["ticket"]].update(status=status, reason=reason)
        self.save()

    def pause(self, reason, attempt=None, phase=None):
        self.state.update(status="paused", reason=reason)
        if attempt is not None:
            attempt.update(phase=phase, reason=reason)
            self.state["tickets"][attempt["ticket"]].update(status="awaiting_review", reason=reason)
        self.save()

    def stop_for_model(self, attempt):
        attempt["finished_at"] = time.time()
        self.pause(attempt["worker"]["reason"], attempt, MODEL_STOP)


def stage_launch(checkout, plan_file, approval):
    """Publish the approved execution snapshot and an initial journal before dispatch."""
    definition = resolve_definition(checkout, plan_file)
    verify_approval(definition, approval)
    require_fresh_destination(definition)
    execution, files = capture(definition["checkout"])
    if definition["execution"] != execution:
        raise PreflightError("The execution bundle changed after approval. Prepare the run again.")
    directory = Path(definition["run_dir"])
    staging = Path(mkdtemp(prefix=".software-os-run-", dir=directory.parent))
    try:
        # The held lock moves with the directory, so a concurrent resume cannot
        # start scheduling before the published name is durable.
        with run_lock(staging):
            retain(staging, files)
            entry = verify(definition, staging_root=staging).relative_to(staging)
            artifacts = staging / Path(definition["artifact_dir"]).name
            worktrees = staging / Path(definition["worktree_root"]).name
            artifacts.mkdir(mode=0o700)
            worktrees.mkdir(mode=0o700)
            write_receipt(artifacts / "run.json", new_state(definition, approval))
            sync_staged_directories(staging)
            publish_directory(staging, directory)
            sync_directory(directory.parent)
    except BaseException:
        if staging.exists():
            shutil.rmtree(staging)
        raise
    return directory / entry


def launch(checkout, plan_file, approval, adapter=None, *, finalize=None, staged=False):
    """Launch approved scheduling and hand back the result under the same run lock."""
    if not staged:
        stage_launch(checkout, plan_file, approval)
    _, directory = planned_location(checkout, plan_file)
    with run_lock(directory):
        state = resume_record(checkout, plan_file, approval)
        definition = state["definition"]
        if (definition["schema_version"] not in RETAINED_SCHEMAS or state.get("status") != "initializing"
                or "launch_authority" in state):
            raise CoordinationError("The run already started. Use resume with its approval.")
        verify(definition)
        require_running_release(definition)
        revalidate_definition(checkout, plan_file, definition, approval)
        coordinator = Coordinator(state, adapter, plan_file)
        try:
            if coordinator.adapter is None:
                coordinator.adapter = CodexAdapter()
            coordinator.prove_worker_boundary()
            coordinator.initialize_integration()
        except (CoordinationError, PreflightError, WorkerError, OSError) as error:
            coordinator.pause(str(error))
        else:
            coordinator.schedule()
        if finalize is not None:
            finalize(coordinator)
        return coordinator.state
