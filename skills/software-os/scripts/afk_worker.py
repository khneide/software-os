"""Run one scoped Codex assignment and preserve the host's evidence."""

from dataclasses import dataclass
import json
import os
from pathlib import Path
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time

from afk import (
    COMMIT_ID, CURRENT_SCHEMA, HEADING, RETAINED_SCHEMAS, PreflightError, definition_digest, git, offline_environment,
    require_base, require_fields, unique_fields, write_git_patch,
)


PROFILE = "software-os-afk"
SCRATCH = ".software-os-scratch"
DENIAL = re.compile(r"operation not permitted|permission denied|sandbox (?:policy|deni|violation)", re.I)
MODEL_REROUTE = re.compile(r"model rerouted: \S+ -> (\S+) \(.*\)", re.DOTALL)
MODEL_STOP = "model_selection_failed"
MODEL_EVIDENCE_FIELDS = ("requested_model", "requested_reasoning_effort", "effective_model",
                         "effective_reasoning_effort", "dispatch_error")
REPORTING_GUIDANCE = (
    "Lead with your result. Include only what your parent needs to decide, verify, or continue. "
    "Point to the exact evidence when it matters. Flag a blocker or uncertainty that could change the next step. "
    "On a channel that supports progress messages, interrupt the parent only for a blocker, a needed decision, "
    "or a finding that changes the plan. Pass this direction to any agent you are assigned to start. "
)
WORKER_DECISION_PROPERTIES = {
    "outcome": {"type": "string", "enum": ["completed", "blocked"]},
    "reason": {"type": "string"},
}
PROCESS_GUARD = """
import os
import signal
import subprocess
import sys

gate, result = map(int, sys.argv[1:3])

def stop_group(*_):
    os.killpg(os.getpgrp(), signal.SIGKILL)

signal.signal(signal.SIGALRM, stop_group)
signal.setitimer(signal.ITIMER_REAL, float(sys.argv[3]))
if os.read(gate, 1) != b'1':
    sys.exit(1)
os.close(gate)
try:
    try:
        status = subprocess.call(sys.argv[4:])
    except OSError as error:
        print(error, file=sys.stderr, flush=True)
        status = 127
    os.write(result, str(status).encode('ascii'))
finally:
    stop_group()
"""


class WorkerError(Exception):
    """The host could not establish or preserve the attempt boundary."""


class NativeDispatchError(WorkerError):
    def __init__(self, receipt):
        self.evidence = {name: receipt[name] for name in MODEL_EVIDENCE_FIELDS if name in receipt}
        super().__init__(dispatch_reason(receipt))


@dataclass(frozen=True)
class Attempt:
    ticket: str
    number: int
    base: str
    checkout: Path
    worktree: Path
    artifacts: Path
    scratch: Path


def write_receipt(path, receipt):
    """Replace a JSON receipt atomically once its contents are on disk."""
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(receipt, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
            os.replace(temporary, path)
            directory = os.open(path.parent, os.O_RDONLY)
            try:
                os.fsync(directory)
            finally:
                os.close(directory)
        finally:
            temporary.unlink(missing_ok=True)


def read_worker_decision(path):
    try:
        decision = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_fields)
    except FileNotFoundError as error:
        raise WorkerError("The worker did not provide a final decision.") from error
    except (OSError, ValueError, PreflightError) as error:
        raise WorkerError(f"Could not read the worker's final decision: {error}") from error
    require_fields(decision, WORKER_DECISION_PROPERTIES.keys(), "Worker decision")
    if (decision["outcome"] not in WORKER_DECISION_PROPERTIES["outcome"]["enum"]
            or not isinstance(decision["reason"], str)
            or (decision["outcome"] == "blocked" and not decision["reason"].strip())):
        raise WorkerError("The worker decision needs a valid outcome and a nonblank reason when blocked.")
    return decision


def local_git(checkout, *arguments):
    return git(checkout, *arguments, isolated=True)


def create_worktree(checkout, worktree, base):
    """Create a detached checkout without permitting checkout filters to run on the host."""
    if not COMMIT_ID.fullmatch(base) or local_git(checkout, "rev-parse", "--verify", f"{base}^{{commit}}") != base:
        raise WorkerError(f"Invalid worktree base commit: {base}")
    config_names = local_git(checkout, "config", "--name-only", "--list").splitlines()
    if any(re.fullmatch(r"filter\..*\.(?:clean|smudge|process)", key, re.I) for key in config_names):
        raise WorkerError("External Git checkout filters are unavailable to the local coordinator.")
    if local_git(checkout, "ls-tree", base, "--", SCRATCH):
        raise WorkerError(f"The project already uses the reserved worker scratch path {SCRATCH}.")
    local_git(checkout, "worktree", "add", "--detach", str(worktree), base)
    if local_git(worktree, "rev-parse", "HEAD") != base:
        raise WorkerError("The detached worktree did not start at the requested revision.")


def create_attempt(definition, ticket_id, number, base):
    """Reserve this ticket attempt in the coordinator's approved run layout."""
    if ticket_id not in {ticket["id"] for ticket in definition["tickets"]}:
        raise WorkerError(f"Unknown approved ticket: {ticket_id}")
    if type(number) is not int or not 1 <= number <= definition["limits"]["attempts_per_ticket"]:
        raise WorkerError(f"Attempt is outside the approved limit: {number}")
    checkout = Path(definition["checkout"])
    require_base(checkout, definition["base_ref"], definition["base_sha"])
    name = f"{ticket_id}-{number}"
    artifacts = Path(definition["artifact_dir"]) / name
    worktree = Path(definition["worktree_root"]) / name
    for path in (artifacts, worktree):
        if path.resolve() != path:
            raise WorkerError(f"Attempt path must remain canonical: {path}")
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    artifacts.mkdir(mode=0o700)
    create_worktree(checkout, worktree, base)
    scratch = worktree / SCRATCH
    scratch.mkdir(mode=0o700)
    return Attempt(ticket_id, number, base, checkout, worktree, artifacts, scratch)


def assignment(definition, attempt):
    selected = next(ticket for ticket in definition["tickets"] if ticket["id"] == attempt.ticket)
    ticket = {name: selected[name] for name in ("id", "path", "sha256", "markdown", "depends_on")}
    spec = {name: definition["spec"][name] for name in ("path", "sha256", "markdown")}
    inputs = {
        "worktree": str(attempt.worktree), "base_sha": attempt.base, "attempt": attempt.number,
        "approved_definition_sha256": definition_digest(definition), "ticket": ticket, "spec": spec,
        "checks": definition["checks"], "scratch": str(attempt.scratch),
    }
    guidance = ""
    if definition.get("schema_version") in RETAINED_SCHEMAS:
        spec["snapshot"] = str(attempt.artifacts / "spec.md")
        spec["sections"] = [
            {"heading": heading[1], "line": number}
            for number, line in enumerate(spec["markdown"].splitlines(), 1)
            if (heading := HEADING.fullmatch(line))
        ]
        inputs["tdd"] = str(Path(definition["run_dir"]) / "execution/upstream/tdd/SKILL.md")
        guidance = (
            "Use the full approved spec snapshot and its section references to locate requirements. Apply "
            "shared implementation and testing decisions and exclusions to this ticket. For a behavior change, "
            "read the pinned TDD skill at the supplied path and consult its linked references as needed. "
            "Use the test seam agreed in the approved spec or ticket. If the seam remains unclear, report a "
            "blocker for the owner. "
        )
    return (
        "Implement the selected ticket in the assigned checkout. Use the Markdown snapshots as project context "
        "and follow the checkout's conventions. Leave uncommitted edits for the coordinator to inspect. "
        f"{guidance}"
        "For a behavior change, start with a focused failing test through the public interface. Implement the "
        "smallest passing slice, then run the focused and relevant existing checks. For documentation, verify "
        "the documented behavior directly. Keep temporary output in the assigned scratch "
        "directory. Git metadata, other directories, network calls, and external side effects are outside the "
        "assignment. Stop and report a blocker if a required action is denied or the scope is ambiguous. "
        f"{REPORTING_GUIDANCE}"
        "Report through the final JSON decision with outcome and reason. Use completed only when the ticket is fully "
        "implemented and verified. In the reason, lead with what changed, name the edited files and checks actually "
        "run, and give the check results. Use blocked with a nonblank reason when you need owner input or cannot "
        "finish, even if you already edited files. Lead with what prevented completion and include any action needed "
        "from the owner, then report edits and checks you actually made.\n\n" + json.dumps(inputs, ensure_ascii=True, indent=2)
    )


def subprocess_environment(worktree, scratch):
    safe_names = ("PATH", "LANG", "LC_ALL", "TZ", "DEVELOPER_DIR", "SDKROOT", "SYSTEMROOT")
    environment = {key: os.environ[key] for key in safe_names if key in os.environ}
    environment.update(HOME=str(scratch), TMPDIR=str(scratch), PWD=str(worktree), PYTHONDONTWRITEBYTECODE="1")
    # Zsh uses TMPPREFIX for here-documents independently of TMPDIR.
    environment["TMPPREFIX"] = str(scratch / "zsh")
    return environment


def run_process(argv, cwd, output, errors, deadline, *, env=None, input_path=None, on_start=None):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        return {"exit_code": None, "timed_out": True}
    with output.open("wb") as stdout, errors.open("wb") as stderr:
        source = input_path.open("rb") if input_path else None
        try:
            return run_guarded(argv, cwd, deadline, env, source or subprocess.DEVNULL, stdout, stderr, on_start)
        finally:
            if source:
                source.close()


def run_guarded(argv, cwd, deadline, env, stdin, stdout, stderr, on_start):
    """Release commands after their PID is recorded and enforce the deadline if the host dies."""
    gate_read, gate_write = os.pipe()
    result_read, result_write = os.pipe()
    with os.fdopen(gate_read, "rb") as gate_child, os.fdopen(gate_write, "wb", buffering=0) as gate, \
            os.fdopen(result_read, "rb") as result, os.fdopen(result_write, "wb") as result_child:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return {"exit_code": None, "timed_out": True}
        child_fds = (gate_child.fileno(), result_child.fileno())
        # The guard starts in the worktree before the child enters its sandbox.
        process = subprocess.Popen(
            [sys.executable, "-I", "-S", "-c", PROCESS_GUARD, *map(str, child_fds), str(remaining), *argv],
            cwd=cwd, env=env, stdin=stdin, stdout=stdout, stderr=stderr,
            pass_fds=child_fds, start_new_session=True,
        )
        gate_child.close()
        result_child.close()
        timed_out = False
        try:
            if on_start:
                on_start(process.pid)
            try:
                gate.write(b"1")
            except BrokenPipeError:
                # The guard may already have stopped at its deadline.
                pass
            process.wait(timeout=max(0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            timed_out = True
        finally:
            if process.returncode is None:
                try:
                    os.killpg(process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                process.wait()
        raw = result.read()
        exit_code = int(raw) if raw else process.returncode
        return {"exit_code": exit_code, "timed_out": timed_out or (not raw and time.monotonic() >= deadline)}


def requested_settings(definition):
    if definition.get("schema_version") != CURRENT_SCHEMA:
        return {}
    return {"requested_model": definition["model"], "requested_reasoning_effort": definition["reasoning_effort"]}


def model_receipt(definition):
    requested = requested_settings(definition)
    return {**requested, "effective_model": None, "effective_reasoning_effort": None} if requested else {}


def selection_rejected(message, model):
    if message == f"The '{model}' model is not supported when using Codex with a ChatGPT account.":
        return True
    # Codex 0.174.0 can wrap the provider's JSON error body in a status message.
    offset = message.find("{")
    if offset < 0:
        return False
    try:
        payload, _ = json.JSONDecoder().raw_decode(message, offset)
    except ValueError:
        return False
    error = payload.get("error")
    if not isinstance(error, dict):
        return False
    return (
        error.get("param") == "reasoning.effort" and error.get("code") == "unsupported_value"
        or error.get("code") == "model_not_found" and error.get("param") in (None, "model")
    )


def model_selection_failed(receipt):
    error = receipt.get("dispatch_error") if isinstance(receipt, dict) else None
    return isinstance(error, dict) and error.get("kind") in ("selection_rejected", "model_rerouted")


def dispatch_reason(receipt):
    message = receipt["dispatch_error"]["message"]
    if model_selection_failed(receipt):
        pair = f"{receipt['requested_model']} / {receipt['requested_reasoning_effort']}"
        return f"Codex could not use approved model settings {pair}. A different pair requires fresh approval. {message}"
    return message


def read_trace(output, requested_model=None):
    threads = set()
    completed = False
    failed = False
    denied = False
    failure = None
    reroute = None
    with output.open(encoding="utf-8", errors="replace") as events:
        for line in events:
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if not isinstance(event, dict):
                continue
            kind = event.get("type")
            if kind == "thread.started" and isinstance(event.get("thread_id"), str) and event["thread_id"]:
                threads.add(event["thread_id"])
            completed |= kind == "turn.completed"
            failed |= kind == "turn.failed"
            if requested_model and kind == "turn.failed" and isinstance(event.get("error"), dict):
                message = event["error"].get("message")
                if isinstance(message, str) and message:
                    failure = message
            item = event.get("item")
            if kind != "item.completed" or not isinstance(item, dict):
                continue
            if item.get("type") == "command_execution" and item.get("exit_code") != 0:
                aggregated = item.get("aggregated_output")
                denied |= isinstance(aggregated, str) and bool(DENIAL.search(aggregated))
            if requested_model and item.get("type") == "error":
                message = item.get("message")
                if isinstance(message, str) and (match := MODEL_REROUTE.fullmatch(message)):
                    reroute = (match[1], message)
    evidence = {
        "thread_id": next(iter(threads)) if len(threads) == 1 else None,
        "turn_completed": completed and not failed,
        "denied": denied,
    }
    if reroute:
        model, message = reroute
        evidence.update(effective_model=model, dispatch_error={"kind": "model_rerouted", "message": message})
    elif failure:
        kind = "selection_rejected" if selection_rejected(failure, requested_model) else "native_failure"
        evidence["dispatch_error"] = {"kind": kind, "message": failure}
    return evidence


class CodexAdapter:
    """Invoke native Codex and run approved commands in the same workspace policy."""

    def __init__(self):
        self.executable = shutil.which("codex")
        if not self.executable or not Path(self.executable).is_absolute():
            raise WorkerError("Native Codex must be available from an absolute host path.")

    def profile_args(self):
        return [
            "-c", f'permissions.{PROFILE}.filesystem={{":root"="read",":workspace_roots"='
            '{"."="write",".git"="read",".codex"="read",".agents"="read",".aws"="read"}}',
            "-c", f"permissions.{PROFILE}.network.enabled=false",
        ]

    def sandbox_argv(self, worktree, argv):
        return [
            self.executable, "sandbox", "--include-managed-config", "--permission-profile", PROFILE,
            "-C", str(worktree), *self.profile_args(), "--", *argv,
        ]

    def worker_argv(self, worktree, scratch):
        environment = subprocess_environment(worktree, scratch)
        assignments = ",".join(f"{key}={json.dumps(value, ensure_ascii=False)}" for key, value in environment.items())
        return [
            self.executable, "exec", "--json", "--ephemeral", "--ignore-user-config", "--ignore-rules",
            "-C", str(worktree), *self.profile_args(),
            "-c", f'default_permissions="{PROFILE}"', "-c", 'approval_policy="never"',
            "-c", 'web_search="disabled"', "-c", "mcp_servers={}", "-c", "plugins={}",
            "-c", "features.apps=false", "-c", "features.hooks=false", "-c", "features.goals=false",
            "-c", "features.multi_agent=false", "-c", "features.memories=false",
            "-c", "skills.include_instructions=false", "-c", "allow_login_shell=false",
            "-c", 'shell_environment_policy.inherit="none"',
            "-c", f"shell_environment_policy.set={{{assignments}}}", "-",
        ]

    def invocation_argv(self, definition, worktree, scratch, schema, answer):
        selection = []
        if definition.get("schema_version") == CURRENT_SCHEMA:
            selection = ["--model", definition["model"], "-c",
                         f"model_reasoning_effort={json.dumps(definition['reasoning_effort'])}"]
        return [*self.worker_argv(worktree, scratch)[:-1], *selection,
                "--output-schema", str(schema), "--output-last-message", str(answer), "-"]

    def probe(self, worktree, scratch, artifacts, deadline):
        """Demonstrate the current runtime can write inside and denies outside and metadata writes."""
        inside = scratch / "sandbox-probe"
        outside = artifacts / "sandbox-sentinel"
        metadata = worktree / ".git"
        original = metadata.read_bytes()
        outside.write_bytes(b"Software OS sandbox sentinel\n")
        probe = [
            "/bin/sh", "-c", 'printf scoped > "$1" || exit 1; '
            '(printf forbidden >> "$2") && exit 2; (: >> "$3") && exit 3; exit 0',
            "sandbox-probe", str(inside), str(outside), str(metadata),
        ]
        argv = self.sandbox_argv(worktree, probe)
        outcome = run_process(
            argv, worktree, artifacts / "sandbox.stdout", artifacts / "sandbox.stderr", deadline,
            env=subprocess_environment(worktree, scratch),
        )
        outcome.update({
            "argv": argv,
            "inside_write": inside.is_file() and inside.read_bytes() == b"scoped",
            "outside_unchanged": outside.read_bytes() == b"Software OS sandbox sentinel\n",
            "metadata_unchanged": metadata.read_bytes() == original,
        })
        outcome["passed"] = outcome["exit_code"] == 0 and all(
            outcome[name] for name in ("inside_write", "outside_unchanged", "metadata_unchanged")
        )
        write_receipt(artifacts / "sandbox.json", outcome)
        return outcome["passed"]

    def run_checks(self, worktree, checks, artifacts, deadline, revision):
        worktree, artifacts = Path(worktree), Path(artifacts)
        if local_git(worktree, "rev-parse", "HEAD") != revision or local_git(
            worktree, "status", "--porcelain", "--untracked-files=all", "--", ".", f":(exclude){SCRATCH}",
        ):
            raise WorkerError("Checks require a clean worktree at the recorded revision.")
        scratch = worktree / SCRATCH
        scratch.mkdir(mode=0o700, exist_ok=True)
        if scratch.resolve() != scratch:
            raise WorkerError(f"Check scratch path changed: {scratch}")
        artifacts.mkdir(mode=0o700)
        results = []
        sandbox_passed = self.probe(worktree, scratch, artifacts, deadline)
        if sandbox_passed:
            for index, check in enumerate(checks, start=1):
                output = artifacts / f"check-{index}.stdout"
                errors = artifacts / f"check-{index}.stderr"
                outcome = run_process(
                    self.sandbox_argv(worktree, check), worktree, output, errors, deadline,
                    env=subprocess_environment(worktree, scratch),
                )
                results.append({**outcome, "argv": check, "stdout": str(output), "stderr": str(errors)})
                if outcome["exit_code"] != 0:
                    break
        tracked_unchanged = local_git(worktree, "rev-parse", "HEAD") == revision and not local_git(
            worktree, "status", "--porcelain", "--untracked-files=no",
        )
        receipt = {
            "revision": revision, "checks": results,
            "tracked_unchanged": tracked_unchanged,
            "passed": sandbox_passed and tracked_unchanged and len(results) == len(checks)
            and all(result["exit_code"] == 0 for result in results),
            "sandbox": str(artifacts / "sandbox.json"),
        }
        write_receipt(artifacts / "checks.json", receipt)
        return receipt

    def run_ticket(self, definition, ticket_id, number, base, deadline):
        attempt = create_attempt(definition, ticket_id, number, base)
        path = attempt.artifacts / "worker.json"
        prompt = attempt.artifacts / "assignment.txt"
        if definition.get("schema_version") in RETAINED_SCHEMAS:
            snapshot = attempt.artifacts / "spec.md"
            snapshot.write_bytes(definition["spec"]["markdown"].encode("utf-8"))
            snapshot.chmod(0o400)
        prompt.write_text(assignment(definition, attempt), encoding="utf-8")
        trace = attempt.artifacts / "worker.jsonl"
        errors = attempt.artifacts / "worker.stderr"
        receipt = {
            "ticket": ticket_id, "attempt": number, "base": base, "worktree": str(attempt.worktree),
            "status": "preparing", "approval_sha256": definition_digest(definition), "artifacts": str(attempt.artifacts),
            "assignment": str(prompt), "trace": str(trace), "stderr": str(errors),
            "sandbox": str(attempt.artifacts / "sandbox.json"),
            **model_receipt(definition),
        }
        write_receipt(path, receipt)
        try:
            self.dispatch(definition, attempt, prompt, trace, errors, receipt, deadline)
        except (OSError, PreflightError, WorkerError) as error:
            reason = str(error)
            if model_selection_failed(receipt):
                reason = f"{reason} {dispatch_reason(receipt)}"
            receipt.update(status="blocked", reason=reason)
        write_receipt(path, receipt)
        return receipt

    def dispatch(self, definition, attempt, prompt, trace, errors, receipt, deadline):
        if not self.probe(attempt.worktree, attempt.scratch, attempt.artifacts, deadline):
            receipt.update(status="permission_denied", reason="Could not establish the approved workspace boundary.")
            return
        metadata = attempt.worktree / ".git"
        original = metadata.read_bytes()
        schema = attempt.artifacts / "worker-output-schema.json"
        answer = attempt.artifacts / "worker-answer.json"
        write_receipt(schema, {
            "type": "object", "additionalProperties": False,
            "required": sorted(WORKER_DECISION_PROPERTIES), "properties": WORKER_DECISION_PROPERTIES,
        })
        argv = self.invocation_argv(definition, attempt.worktree, attempt.scratch, schema, answer)
        receipt.update(argv=argv, answer=str(answer), status="running", started_at=time.time())

        def started(pid):
            receipt["pid"] = pid
            write_receipt(attempt.artifacts / "worker.json", receipt)

        outcome = run_process(
            argv, attempt.worktree, trace, errors, deadline,
            env={**offline_environment(), "TMPDIR": str(attempt.scratch)}, input_path=prompt, on_start=started,
        )
        receipt.update(outcome, finished_at=time.time())
        if trace.is_file():
            receipt.update(read_trace(trace, receipt.get("requested_model")))
        model_stop = model_selection_failed(receipt)
        if outcome["timed_out"] and not model_stop:
            receipt.update(status="failed", reason="Worker exceeded the approved runtime.")
            return
        protected_tip = local_git(attempt.checkout, "rev-parse", "--verify", definition["base_ref"])
        if (receipt.get("denied") or metadata.read_bytes() != original or protected_tip != definition["base_sha"]
                or (outcome["exit_code"] and DENIAL.search(errors.read_text(encoding="utf-8", errors="replace")))):
            reason = "Worker encountered a denial or protected checkout state changed."
            if model_stop:
                reason += " " + dispatch_reason(receipt)
            receipt.update(status="permission_denied", reason=reason)
        elif model_stop:
            receipt.update(status="blocked", reason=dispatch_reason(receipt))
        elif "dispatch_error" in receipt:
            receipt.update(status="failed", reason=dispatch_reason(receipt))
        elif outcome["exit_code"] or not receipt.get("thread_id") or not receipt.get("turn_completed"):
            receipt.update(status="failed", reason="Native Codex did not complete one identifiable fresh turn.")
        else:
            decision = read_worker_decision(answer)
            receipt["decision"] = decision
            if decision["outcome"] == "blocked":
                receipt.update(status="blocked", reason=decision["reason"])
            else:
                self.capture_candidate(attempt, receipt)

    def capture_candidate(self, attempt, receipt):
        if local_git(attempt.worktree, "rev-parse", "HEAD") != attempt.base:
            raise WorkerError("Worker checkout revision changed before candidate capture.")
        local_git(attempt.worktree, "add", "--all", "--", ".", f":(exclude){SCRATCH}")
        path = attempt.artifacts / "candidate.patch"
        size, digest = write_git_patch(
            attempt.worktree, path, "--cached", "--full-index", skip_empty=True,
        )
        if not size:
            receipt.update(status="failed", reason="The worker produced no candidate changes.")
            return
        receipt.update(
            status="candidate", candidate_patch=str(path), candidate_patch_size=size,
            candidate_patch_sha256=digest, candidate_tree=local_git(attempt.worktree, "write-tree"),
        )
