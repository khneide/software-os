"""Reconcile an approved Software OS run with its durable Git state."""

import json
import math
import os
from pathlib import Path
import time
from uuid import uuid4

from afk import COMMIT_ID, RETAINED_SCHEMAS, PreflightError, exact_check, resume_record, revalidate_definition, unique_fields
from afk_bundle import require_running_release, verify
from afk_coordinator import Coordinator, CoordinationError, direct_ref_tip, run_lock, sync_directory, update_ref
from afk_worker import (
    MODEL_STOP, CodexAdapter, WorkerError, dispatch_reason, local_git, model_selection_failed, read_trace,
    requested_settings, write_receipt,
)


def read_record(path):
    if path.resolve() != path or not path.is_file():
        raise CoordinationError(f"Expected a run record at {path}.")
    record = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    if not isinstance(record, dict):
        raise CoordinationError(f"Invalid run record at {path}.")
    return record


def require_commit(sha):
    if not isinstance(sha, str) or not COMMIT_ID.fullmatch(sha):
        raise CoordinationError("The journal does not identify an exact Git commit.")
    return sha


def last_attempt(state):
    active = []
    for ticket in state["tickets"].values():
        if ticket["status"] in ("running", "awaiting_review"):
            if not ticket["attempts"]:
                raise CoordinationError("The journal has an active ticket without an attempt.")
            active.append(ticket["attempts"][-1])
    if len(active) > 1:
        raise CoordinationError("The journal has more than one active integration attempt.")
    return active[0] if active else None


def validate_state(state, definition, approval):
    if state.get("definition") != definition or state.get("approval_sha256") != approval:
        raise CoordinationError("The journal does not match the approved inputs. Review the run with its owner.")
    if state.get("schema_version") != 1 or not isinstance(state.get("run_id"), str) or not state["run_id"]:
        raise CoordinationError("The journal lacks a supported run identity.")
    if state.get("status") not in ("initializing", "running", "paused", "partial", "tickets_verified"):
        raise CoordinationError("The journal has an unsupported scheduling state.")
    started = state.get("started_at")
    if (type(started) not in (int, float) or not math.isfinite(started)
            or state.get("deadline_at") != started + definition["limits"]["runtime_seconds"]):
        raise CoordinationError("The journal deadline does not match the approved runtime.")
    tickets = state.get("tickets")
    if not isinstance(tickets, dict) or tickets.keys() != {ticket["id"] for ticket in definition["tickets"]}:
        raise CoordinationError("The journal does not contain the approved tickets.")
    for ticket_id, ticket in tickets.items():
        attempts = ticket.get("attempts") if isinstance(ticket, dict) else None
        if not isinstance(attempts, list) or len(attempts) > definition["limits"]["attempts_per_ticket"]:
            raise CoordinationError(f"Invalid attempt history for {ticket_id}.")
        if ticket.get("status") not in ("pending", "running", "awaiting_review", "blocked", "verified"):
            raise CoordinationError(f"Invalid ticket state for {ticket_id}.")
        for number, attempt in enumerate(attempts, 1):
            fields = ("run_id", "approval_sha256", "ticket", "number")
            if not isinstance(attempt, dict) or tuple(attempt.get(field) for field in fields) != (
                    state["run_id"], approval, ticket_id, number):
                raise CoordinationError(f"Invalid identity for {ticket_id} attempt {number}.")
            if not isinstance(attempt.get("phase"), str):
                raise CoordinationError(f"Missing phase for {ticket_id} attempt {number}.")
            require_commit(attempt.get("expected_integration_sha"))


def validate_verified_history(coordinator):
    """Only release dependents from the verified point of this run's Git history."""
    tip = require_commit(coordinator.state.get("integration_sha"))
    base = coordinator.definition["base_sha"]
    accepted = {}
    for ticket in coordinator.state["tickets"].values():
        if ticket["status"] != "verified":
            continue
        if not ticket["attempts"]:
            raise CoordinationError("The journal has no attempt for a verified ticket.")
        attempt = ticket["attempts"][-1]
        commit = require_commit(ticket.get("accepted_commit"))
        if (attempt.get("phase") != "verified" or attempt.get("candidate_sha") != commit
                or attempt.get("resulting_sha") != commit or commit in accepted
                or not exact_check(attempt.get("integrated_checks"), commit, coordinator.definition["checks"])):
            raise CoordinationError("The journal lacks exact verification for an accepted ticket.")
        accepted[commit] = attempt["expected_integration_sha"]
    history = local_git(coordinator.checkout, "rev-list", "--reverse", "--parents", f"{base}..{tip}").splitlines()
    previous = base
    for entry in history:
        commit, *parents = entry.split()
        if parents != [previous] or accepted.get(commit) != previous:
            raise CoordinationError("The verified journal does not match its recorded Git history.")
        previous = commit
    if len(history) != len(accepted) or previous != tip:
        raise CoordinationError("The verified journal does not match its recorded Git history.")


def child_may_be_running(pid):
    """Observe a recorded worker group without signalling or trusting its PID for termination."""
    if type(pid) is not int or pid <= 1:
        return True
    try:
        os.killpg(pid, 0)
    except ProcessLookupError:
        return False
    except PermissionError:
        pass
    return True


class Recovery:
    def __init__(self, coordinator):
        self.coordinator = coordinator
        self.state = coordinator.state
        self.definition = coordinator.definition
        self.suffix = f"-resume-{uuid4().hex}"

    def require_runtime(self):
        if self.coordinator.runtime_expired():
            raise CoordinationError("The approved runtime expired before reconciliation could finish.")

    def run(self):
        coord = self.coordinator
        attempt = last_attempt(self.state)
        if self.state["integration_sha"] is None:
            if attempt is not None:
                raise CoordinationError("The journal has an attempt without an initialized integration ref.")
            self.recover_initialization()
        else:
            validate_verified_history(coord)
            if attempt is None:
                coord.require_integration_tip(self.state["integration_sha"])
                if self.state["status"] in ("running", "paused") and not coord.runtime_expired():
                    self.prove_authority()
                    self.state.update(status="running", reason=None)
                    coord.save()
            elif attempt["phase"] != "integration_conflict":
                self.recover_attempt(attempt)
        return coord.schedule()

    def prove_authority(self):
        if self.coordinator.adapter is None:
            self.coordinator.adapter = CodexAdapter()
        self.coordinator.prove_worker_boundary(f"resume-authority{self.suffix}")

    def recover_initialization(self):
        coord = self.coordinator
        base = self.definition["base_sha"]
        observed = direct_ref_tip(coord.checkout, coord.integration_ref)
        if observed is not None:
            coord.require_integration_tip(base)
            latest = local_git(coord.checkout, "reflog", "show", "-1", "--format=%H%x00%gs", coord.integration_ref)
            if latest != f"{base}\0{coord.initialization_message()}":
                raise CoordinationError("The initial integration ref has no matching run receipt. Its tip was preserved.")
        self.require_runtime()
        # The launcher may have stopped after the rename but before its parent sync.
        sync_directory(Path(self.definition["run_dir"]).parent)
        self.prove_authority()
        if observed is None:
            coord.initialize_integration()
        else:
            coord.require_integration_tip(base)
            coord.finish_initialization()

    def recover_attempt(self, attempt):
        coord = self.coordinator
        phase = attempt["phase"]
        old = self.state["integration_sha"]
        if attempt["expected_integration_sha"] != old:
            raise CoordinationError("The interrupted attempt has a different verified base than the journal.")
        if phase == MODEL_STOP:
            coord.require_integration_tip(old)
            if self.state["status"] != "paused":
                raise CoordinationError("A stopped model selection requires a paused run.")
            return
        if phase == "dispatching":
            coord.require_integration_tip(old)
            self.recover_worker(attempt)
            return
        if phase not in ("candidate_recorded", "pending_integration", "integrated_checks", "integrated_check_failed"):
            raise CoordinationError(f"No automatic reconciliation is available for {phase}.")

        candidate, candidate_ref = self.require_candidate(attempt)
        tip = direct_ref_tip(coord.checkout, coord.integration_ref)
        if phase == "candidate_recorded":
            coord.require_integration_tip(old)
        elif phase == "pending_integration" and tip == old:
            coord.require_integration_tip(old)
        else:
            coord.require_integration_tip(candidate)
        self.require_runtime()
        self.prove_authority()
        self.mark_running(attempt)
        if tip == old:
            if direct_ref_tip(coord.checkout, candidate_ref) is None:
                update_ref(coord.checkout, candidate_ref, candidate, "0" * len(candidate))
            self.verify_candidate(attempt)
        else:
            self.verify_integration(attempt, candidate)

    def require_candidate(self, attempt):
        coord = self.coordinator
        candidate = require_commit(attempt.get("candidate_sha"))
        expected_tree = require_commit(attempt.get("worker", {}).get("candidate_tree"))
        revision = local_git(coord.checkout, "show", "-s", "--format=%H %P %T", candidate)
        if revision.split() != [candidate, attempt["expected_integration_sha"], expected_tree]:
            raise CoordinationError("The pending candidate does not match its recorded integration base and tree.")
        candidate_ref = f"{self.definition['ticket_ref_prefix']}/{attempt['ticket']}/{attempt['number']}"
        actual = direct_ref_tip(coord.checkout, candidate_ref)
        if (candidate_ref != attempt.get("candidate_ref")
                or (actual is None and attempt["phase"] != "candidate_recorded")
                or (actual is not None and actual != candidate)):
            raise CoordinationError("The pending candidate ref diverged. Its tip was preserved.")
        return candidate, candidate_ref

    def mark_running(self, attempt):
        self.state.update(status="running", reason=None)
        self.state["tickets"][attempt["ticket"]].update(status="running", reason=None)
        self.coordinator.save()

    def recover_worker(self, attempt):
        coord = self.coordinator
        ticket, number = attempt["ticket"], attempt["number"]
        artifacts = coord.artifacts / f"{ticket}-{number}"
        path = artifacts / "worker.json"
        launch_logs_exist = any((artifacts / filename).is_file() for filename in ("worker.jsonl", "worker.stderr"))
        worker = attempt.get("worker")
        if worker is None and (path.exists() or path.is_symlink()):
            worker = read_record(path)
            if worker.get("approval_sha256") != self.state["approval_sha256"]:
                raise CoordinationError("The worker receipt does not match the approved inputs.")
        if launch_logs_exist and (worker is None or worker.get("status") == "preparing"):
            raise CoordinationError(
                "The interrupted worker has launch logs without a process identity. "
                "Review its worktree and process before approving another run."
            )
        if worker is not None:
            if (worker.get("ticket"), worker.get("attempt"), worker.get("base")) != (
                    ticket, number, attempt["expected_integration_sha"]):
                raise CoordinationError("The worker receipt does not match the interrupted attempt.")
            if worker.get("status") == "running" and child_may_be_running(worker.get("pid")):
                raise CoordinationError("The interrupted worker may still be running. Resume after it has exited.")
            if worker.get("status") not in ("preparing", "running", "candidate", "failed", "blocked", "permission_denied"):
                raise CoordinationError("The interrupted worker has an unrecognized receipt.")
            attempt["worker"] = worker
            if worker["status"] == "running":
                self.recover_model_trace(worker, artifacts / "worker.jsonl", path)
            if model_selection_failed(worker):
                coord.stop_for_model(attempt)
                return
        self.require_runtime()
        self.prove_authority()
        self.mark_running(attempt)
        if worker is not None and worker.get("status") == "candidate":
            coord.record_candidate(attempt)
            self.verify_candidate(attempt)
        elif worker is not None and worker.get("status") in ("failed", "blocked", "permission_denied"):
            coord.fail_attempt(attempt, "worker_failed", worker.get("reason", "The worker provided no usable candidate."),
                               retryable=worker["status"] == "failed")
        else:
            coord.fail_attempt(attempt, "worker_interrupted", "Interrupted worker worktree and evidence were preserved.",
                               retryable=True)

    def recover_model_trace(self, worker, trace, receipt):
        requested = requested_settings(self.definition)
        if not requested or any(worker.get(key) != value for key, value in requested.items()):
            return
        if trace.resolve() != trace or not trace.is_file():
            return
        evidence = read_trace(trace, requested["requested_model"])
        if model_selection_failed(evidence):
            worker.update(evidence, status="blocked")
            worker["reason"] = dispatch_reason(worker)
            write_receipt(receipt, worker)

    def verify_candidate(self, attempt):
        coord = self.coordinator
        candidate = attempt["candidate_sha"]
        if not exact_check(attempt.get("candidate_checks"), candidate, self.definition["checks"]):
            checks = coord.verify_revision(attempt, "candidate", suffix=self.suffix)
            attempt["candidate_checks"] = checks
            if not checks["passed"]:
                coord.fail_attempt(attempt, "candidate_checks_failed", "Checks failed on the candidate SHA.",
                                   retryable=bool(checks["checks"]))
                return
        self.require_runtime()
        coord.integrate(attempt)

    def verify_integration(self, attempt, candidate):
        checks = attempt.pop("integrated_checks", None)
        if checks is not None:
            attempt.setdefault("prior_integrated_checks", []).append(checks)
        if attempt["phase"] == "pending_integration":
            attempt["reconciled_at"] = time.time()
        attempt.update(phase="integrated_checks", resulting_sha=candidate)
        self.coordinator.save()
        self.coordinator.complete_integration(attempt, suffix=self.suffix)


def resume(checkout, plan_file, approval, adapter=None, *, finalize=None):
    """Reconcile and continue a previously approved run without issuing a new run ID."""
    state = resume_record(checkout, plan_file, approval)
    definition = state["definition"]
    directory = Path(definition["run_dir"])
    for name in ("artifact_dir", "worktree_root"):
        path = Path(definition[name])
        if path.resolve() != path or not path.is_dir():
            raise CoordinationError(f"Missing approved run directory: {path}.")

    with run_lock(directory):
        state = resume_record(checkout, plan_file, approval)
        approved = state["definition"]
        if approved["schema_version"] in RETAINED_SCHEMAS:
            verify(approved)
            require_running_release(approved)
        definition = revalidate_definition(checkout, plan_file, approved, approval)
        validate_state(state, definition, approval)
        coord = Coordinator(state, adapter, plan_file)
        try:
            Recovery(coord).run()
        except (CoordinationError, PreflightError, WorkerError, OSError) as error:
            attempt = last_attempt(state)
            if state["status"] != "paused" or state.get("reason") != str(error):
                coord.pause(str(error), attempt, attempt["phase"] if attempt is not None else None)
        if finalize is not None:
            finalize(coord)
        return state
