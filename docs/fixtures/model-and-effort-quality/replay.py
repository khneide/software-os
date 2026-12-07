"""Prepare paired disposable checkouts, launch an exact approval, or summarize receipts."""

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "scripts"))
from evaluate_sop import git, init_project, read_json, require, run, write_json

from cases import CASES, fixture_files


VARIANTS = ("recommended", "comparison")
CHECK = (sys.executable, "-B", "check.py")
RECEIPT_FIELDS = (
    "requested_model", "requested_reasoning_effort", "effective_model", "effective_reasoning_effort",
    "exit_code", "dispatch_error", "status", "verdict", "blockers", "summary", "reason",
)


def prepare(root, source):
    require(not git(source, "status", "--porcelain"), "use a clean source candidate")
    root.mkdir(mode=0o700)
    software_os_revision = git(source, "rev-parse", "HEAD")
    results = {}
    for name, case in CASES.items():
        for variant in VARIANTS:
            trial = root / name / variant
            trial.mkdir(parents=True)
            project = trial / "project"
            init_project(project)
            for path, body in fixture_files(case).items():
                (project / path).write_text(body, encoding="utf-8")
            git(project, "add", "--all")
            date = "2026-12-06T00:00:00+00:00"
            run(project, "git", "commit", "-qm", f"Seed {name} fixture",
                env={**os.environ, "GIT_COMMITTER_DATE": date, "GIT_AUTHOR_DATE": date})
            red = run(project, *CHECK, check=False)
            require(red.returncode != 0, f"{name} baseline did not reproduce its defect or missing feature")
            (trial / "baseline.stderr").write_text(red.stderr, encoding="utf-8")
            installer = (sys.executable, "-B", str(source / "scripts/install_codex.py"))
            run(project, *installer, "install", "--project")
            effective = json.loads(run(project, *installer, "status", "--json").stdout)["effective"]
            require(effective["mode"] == "stable" and effective["revision"] == software_os_revision,
                    "installation did not resolve to the clean candidate")
            write_json(trial / "installation.json", effective)
            model, effort = case[variant]
            plan = {
                "checkout": str(project), "base_ref": "refs/heads/main", "base_sha": git(project, "rev-parse", "HEAD"),
                "spec": "spec.md", "tickets": ["ticket.md"], "checks": [list(CHECK)],
                "integration_ref": "refs/heads/replay/integration", "ticket_ref_prefix": "refs/heads/replay/tickets",
                "run_dir": str(trial / "run"), "limits": {"attempts_per_ticket": 2, "runtime_seconds": 540},
                "model": model, "reasoning_effort": effort,
            }
            write_json(trial / "plan.json", plan)
            prepared = json.loads(run(project, *entry(trial, "prepare")).stdout)
            definition = prepared["definition"]
            require(definition["schema_version"] == 3 and (definition["model"], definition["reasoning_effort"]) == case[variant],
                    "prepared definition did not bind the assigned pair")
            write_json(trial / "prepared.json", prepared)
            results[f"{name}/{variant}"] = prepared["approval_sha256"]
        baseline = read_json(root / name / "recommended/plan.json")["base_sha"]
        require(baseline == read_json(root / name / "comparison/plan.json")["base_sha"],
                f"{name} trials did not begin with the same Git revision")
    return results


def entry(trial, command):
    skill = Path(read_json(trial / "installation.json")["path"]) / "software-os"
    return (sys.executable, "-B", str(skill / "scripts/afk.py"), command, "--checkout", str(trial / "project"),
            "--plan", str(trial / "plan.json"))


def launch(trial, approval):
    project = trial / "project"
    run(project, *entry(trial, "preflight"), "--approval", approval)
    auth_file = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "auth.json"
    with TemporaryDirectory(prefix="profile-", dir=trial) as directory:
        profile = Path(directory)
        credential = profile / "auth.json"
        shutil.copyfile(auth_file, credential)
        credential.chmod(0o600)
        environment = {**os.environ, "CODEX_HOME": directory, "CODEX_SQLITE_HOME": directory, "TMPDIR": directory}
        started = time.monotonic()
        native = run(project, *entry(trial, "launch"), "--approval", approval, env=environment,
                     timeout=600, check=False)
        elapsed = round(time.monotonic() - started, 2)
    (trial / "launch.stdout").write_text(native.stdout, encoding="utf-8")
    (trial / "launch.stderr").write_text(native.stderr, encoding="utf-8")
    write_json(trial / "timing.json", {"elapsed_seconds": elapsed, "exit_code": native.returncode})
    return summarize_trial(trial)


def invocation(receipt, trial, model, effort):
    result = {field: receipt[field] for field in RECEIPT_FIELDS if field in receipt}
    for field in ("reason", "summary"):
        if field in result:
            result[field] = result[field].replace(str(trial) + "/", "")
    if "blockers" in result:
        result["blockers"] = [blocker.replace(str(trial) + "/", "") for blocker in result["blockers"]]
    argv = receipt.get("argv")
    if not argv:
        result["invoked"] = False
        return result
    require((receipt["requested_model"], receipt["requested_reasoning_effort"]) == (model, effort)
            and argv[argv.index("--model") + 1] == model and f'model_reasoning_effort="{effort}"' in argv,
            "native invocation did not carry the approved pair")
    result["invoked"] = True
    trace = Path(receipt["trace"])
    require(trace.is_relative_to(trial / "run"), "invocation trace is outside the disposable run")
    turns = [event for event in map(json.loads, trace.read_text(encoding="utf-8").splitlines())
             if event["type"] == "turn.completed"]
    result["usage"] = turns[-1].get("usage") if turns else None
    return result


def summarize_trial(trial):
    project = trial / "project"
    approved = read_json(trial / "prepared.json")
    expected = approved["definition"]
    artifacts = trial / "run/artifacts"
    state = read_json(artifacts / "run.json")
    handback = read_json(artifacts / "handback.json")
    require(state["definition"] == expected and handback["approval_sha256"] == approved["approval_sha256"],
            "run journal and handback disagree with the prepared definition")
    model, effort = expected["model"], expected["reasoning_effort"]
    ticket, = state["tickets"].values()
    workers = [{**invocation(attempt["worker"], trial, model, effort),
                "phase": attempt["phase"], "attempt_reason": attempt.get("reason")}
               for attempt in ticket["attempts"] if "worker" in attempt]
    reviewers = [invocation(read_json(receipt), trial, model, effort)
                 for receipt in sorted(artifacts.glob("final/final-review-*/*/receipt.json"))]
    timing = read_json(trial / "timing.json")
    verified = handback["status"] == "verified"
    require(verified == (timing["exit_code"] == 0), "coordinator exit and handback disagree")
    result = {
        **timing, "accepted": False, "handback_status": handback["status"], "handback_reason": handback["reason"],
        "base_revision": expected["base_sha"], "integration_revision": handback["integration_sha"],
        "approval_sha256": approved["approval_sha256"], "model": model, "reasoning_effort": effort,
        "workers": workers, "reviewers": reviewers, "attempts": len(ticket["attempts"]),
    }
    revision = handback["integration_sha"]
    if revision and revision != expected["base_sha"]:
        clean = trial / "acceptance"
        if not clean.exists():
            run(trial, "git", "clone", "-q", "--no-local", str(project), str(clean))
            git(clean, "checkout", "-q", "--detach", revision)
        require(git(clean, "rev-parse", "HEAD") == revision and not git(clean, "status", "--porcelain"),
                "independent acceptance must run on the exact clean integration revision")
        changes = git(clean, "diff", "--name-only", expected["base_sha"], revision).splitlines()
        scope_passed = bool(changes) and set(changes) <= CASES[trial.parent.name]["editable"]
        check = run(clean, *CHECK, check=False)
        diff_check = run(clean, "git", "diff", "--check", expected["base_sha"], revision, check=False)
        verification = handback["verification"]
        if verified:
            require(verification["passed"] and verification["checks"]["revision"] == revision
                    and verification["review"]["revision"] == revision and workers and reviewers,
                    "verified change lacks exact-revision checks and native review evidence")
        result.update(accepted=verified and scope_passed and check.returncode == diff_check.returncode == 0,
                      changed_paths=changes, scope_passed=scope_passed,
                      independent_check=check.stdout.strip(), independent_check_exit=check.returncode,
                      diff_check_exit=diff_check.returncode)
        if trial.parent.name == "diagnosis":
            probe_script = Path(__file__).with_name("check_reused_inode.py").resolve()
            probe = run(clean, sys.executable, "-B", str(probe_script), str(clean), check=False)
            result["post_hoc_inode_reuse_probe"] = {"exit_code": probe.returncode, "observation": probe.stdout.strip()}
    return result


def summarize(root):
    records = {f"{name}/{variant}": summarize_trial(root / name / variant)
               for name in CASES for variant in VARIANTS}
    first = read_json(root / next(iter(CASES)) / "recommended/installation.json")
    return {
        "codex_version": run(root, "codex", "--version").stdout.strip(),
        "software_os_revision": first["revision"], "software_os_bundle_sha256": first["content_sha256"],
        "trials": records,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path, help="disposable work directory")
    commands = parser.add_subparsers(dest="action", required=True)
    seed = commands.add_parser("prepare")
    seed.add_argument("--source", type=Path, required=True, help="clean candidate checkout")
    start = commands.add_parser("launch")
    start.add_argument("case", choices=CASES)
    start.add_argument("variant", choices=VARIANTS)
    start.add_argument("--approval", required=True, help="operator-approved exact digest")
    commands.add_parser("summarize")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.action == "prepare":
        record = prepare(root, args.source.resolve())
    elif args.action == "launch":
        record = launch(root / args.case / args.variant, args.approval)
    else:
        record = summarize(root)
    print(json.dumps(record, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
