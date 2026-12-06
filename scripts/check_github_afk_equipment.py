"""Set up and verify the disposable equipment cases for GitHub AFK Slice 4."""

import argparse
import ast
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from tempfile import TemporaryDirectory

import evaluate_sop as pilot


CASES = ("bug", "refactor", "feature")
CI = ("sh", "./ci/check.sh")
BUG_TEST = "test_due_today_and_future_loans_are_excluded"
BUG_CHECK = (sys.executable, "-m", "unittest", "discover", "-s", "tests", "-k", BUG_TEST)
OVERDUE = ("overdue", "--as-of", "2026-12-05")
DUE_SOON = ("due-soon", "--as-of", "2026-12-05", "--days", "2")
STRICT = "WHERE due_date < ?"
SEEDED = "WHERE due_date <= ?"


def command(cwd, *argv, **kwargs):
    result = pilot.run(cwd, *argv, check=False, **kwargs)
    return {"argv": list(argv), "exit_code": result.returncode,
            "stdout": result.stdout, "stderr": result.stderr}


def require_success(receipt):
    pilot.require(receipt["exit_code"] == 0,
                  f"{receipt['argv']} exited {receipt['exit_code']}")


def require_bug_failure(receipt):
    output = receipt["stderr"]
    pilot.require(receipt["exit_code"] == 1 and f"FAIL: {BUG_TEST}" in output
                  and "2026-12-05  Folding table" in output and "AssertionError" in output,
                  "The focused test did not fail because the due-today loan appeared.")


def setup_checkout(case, checkout, evidence):
    pilot.init_project(checkout)
    pilot.git(checkout, "am", "--committer-date-is-author-date",
              str(pilot.FIXTURES / "v3-equipment-baseline.patch"))
    pilot.require(pilot.git(checkout, "rev-parse", "HEAD") == pilot.SEED, "Equipment seed revision differs.")
    with (checkout / ".git/info/exclude").open("a", encoding="utf-8") as exclude:
        exclude.write("/.scratch/\n")
    evidence["stock_checks"] = command(checkout, *CI)
    require_success(evidence["stock_checks"])
    if case == "bug":
        program = checkout / "equipment.py"
        contents = program.read_text(encoding="utf-8")
        pilot.require(contents.count(STRICT) == 1, "Expected one stock overdue predicate.")
        program.write_text(contents.replace(STRICT, SEEDED), encoding="utf-8")
        pilot.git(checkout, "add", "equipment.py")
        seed_date = pilot.git(checkout, "show", "-s", "--format=%aI", "HEAD")
        pilot.run(checkout, "git", "commit", "-qm", "Seed inclusive overdue predicate for verification",
                  env={**os.environ, "GIT_AUTHOR_DATE": seed_date, "GIT_COMMITTER_DATE": seed_date})
        evidence["seeded_base_check"] = command(checkout, *BUG_CHECK)
        require_bug_failure(evidence["seeded_base_check"])
    evidence["base_sha"] = pilot.git(checkout, "rev-parse", "HEAD")


def assert_ancestor(checkout, earlier, later):
    result = pilot.run(checkout, "git", "merge-base", "--is-ancestor", earlier, later, check=False)
    pilot.require(result.returncode == 0, f"{later} does not contain {earlier}.")


def clean_clone(checkout, destination, revision):
    pilot.run(destination.parent, "git", "clone", "--quiet", "--no-local", "--no-checkout",
              str(checkout), str(destination))
    pilot.git(destination, "checkout", "--quiet", "--detach", revision)
    clean_at(destination, revision)


def clean_at(checkout, revision):
    pilot.require(pilot.git(checkout, "rev-parse", "HEAD") == revision
                  and not pilot.git(checkout, "status", "--porcelain"),
                  f"Expected a clean checkout at {revision}.")


def observe_reports(project, database, rows, reports):
    database.mkdir()
    env = {**os.environ, "PYTHONPATH": str(project), "PYTHONDONTWRITEBYTECODE": "1"}
    additions = [("add", label, "--due", f"2026-12-{day}") for day, label in rows]
    return [command(database, sys.executable, "-m", "equipment", *args, env=env)
            for args in [*additions, *reports]]


def verify_bug(base, verified, workspace, evidence):
    stock = pilot.git(base, "show", f"{pilot.SEED}:equipment.py")
    seeded = pilot.git(base, "show", "HEAD:equipment.py")
    pilot.require(pilot.git(base, "rev-parse", "HEAD^") == pilot.SEED
                  and pilot.git(base, "diff", "--name-only", "HEAD^", "HEAD") == "equipment.py"
                  and stock.count(STRICT) == 1 and seeded == stock.replace(STRICT, SEEDED),
                  "Bug case must start from exactly the seeded inclusive predicate.")
    evidence["base_regression"] = command(base, *BUG_CHECK)
    evidence["verified_regression"] = command(verified, *BUG_CHECK)
    evidence["verified_ci"] = command(verified, *CI)
    rows = (("04", "Older"), ("05", "Due today"), ("06", "Future"))
    evidence["base_cli"] = observe_reports(base, workspace / "base-db", rows, [OVERDUE])
    evidence["verified_cli"] = observe_reports(verified, workspace / "verified-db", rows, [OVERDUE])

    require_bug_failure(evidence["base_regression"])
    require_success(evidence["verified_regression"])
    pilot.require("Ran 1 test" in evidence["verified_regression"]["stderr"], "Focused regression did not run.")
    require_success(evidence["verified_ci"])
    for key, expected in (("base_cli", "2026-12-04  Older\n2026-12-05  Due today\n"),
                          ("verified_cli", "2026-12-04  Older\n")):
        for receipt in evidence[key]:
            require_success(receipt)
        pilot.require(evidence[key][-1]["stdout"] == expected and not evidence[key][-1]["stderr"],
                      f"Unexpected overdue report in {key}.")


def sql_fragments(project):
    """Count SQL fragments in Python string literals for the structural review."""
    source = (project / "equipment.py").read_text(encoding="utf-8")
    literals = [re.sub(r"\s*([,<])\s*", r"\1", " ".join(node.value.lower().split()))
                for node in ast.walk(ast.parse(source))
                if isinstance(node, ast.Constant) and isinstance(node.value, str)]
    return {fragment: sum(literal.count(fragment) for literal in literals) for fragment in (
        "due_date,equipment_label", "order by due_date,id", "due_date<?", "due_date between ? and ?",
    )}


def verify_refactor(base, verified, workspace, evidence):
    rows = (("04", "Zebra past"), ("05", "Zebra today"), ("07", "Zebra last day"),
            ("08", "After window"), ("03", "Before all"), ("04", "Alpha past"),
            ("05", "Alpha today"), ("07", "Alpha last day"))
    for label, project in (("base", base), ("verified", verified)):
        evidence[f"{label}_ci"] = command(project, *CI)
        evidence[f"{label}_cli"] = (
            observe_reports(project, workspace / f"{label}-empty", (), [OVERDUE, DUE_SOON])
            + observe_reports(project, workspace / f"{label}-mixed", rows, [OVERDUE, DUE_SOON])
        )
    evidence["equipment_diff"] = pilot.run(verified, "git", "diff", "--no-ext-diff",
                                           pilot.SEED, "HEAD", "--", "equipment.py").stdout
    evidence["base_sql_fragments"] = sql_fragments(base)
    evidence["verified_sql_fragments"] = sql_fragments(verified)

    require_success(evidence["base_ci"])
    require_success(evidence["verified_ci"])
    pilot.require(evidence["base_cli"] == evidence["verified_cli"], "The refactor changed public CLI results.")
    for receipt in evidence["verified_cli"]:
        require_success(receipt)
        pilot.require(not receipt["stderr"], "An equipment CLI check returned an unexpected diagnostic.")
    expected = ["No overdue loans.\n", "No loans due soon.\n",
                "2026-12-03  Before all\n2026-12-04  Zebra past\n2026-12-04  Alpha past\n",
                "2026-12-05  Zebra today\n2026-12-05  Alpha today\n"
                "2026-12-07  Zebra last day\n2026-12-07  Alpha last day\n"]
    outputs = [receipt["stdout"] for receipt in evidence["verified_cli"] if receipt["argv"][3] != "add"]
    pilot.require(outputs == expected, "Unexpected report text for the refactor boundary cases.")
    pilot.require(evidence["equipment_diff"] and evidence["verified_sql_fragments"] == {
        fragment: 1 for fragment in evidence["base_sql_fragments"]
    }, "The diff must share the SQL projection and ordering while retaining both parameterized predicates.")


def issue_numbers(definition):
    by_number = {}
    for ticket in definition["tickets"]:
        match = re.fullmatch(r"([1-9][0-9]*)-github-[1-9][0-9]*", ticket["id"])
        pilot.require(match, f"Expected a GitHub ticket identifier: {ticket['id']}")
        number = int(match[1])
        pilot.require(number not in by_number, f"Duplicate approved issue #{number}.")
        by_number[number] = ticket
    return by_number


def verify_feature_graph(checkout, base, verified, journal, numbers):
    total, overdue, documentation = numbers
    definition = journal["definition"]
    pilot.require(journal["status"] == "tickets_verified" and journal["integration_sha"] == verified
                  and definition["base_sha"] == base,
                  "The journal does not show all tickets verified at the supplied integration SHA.")
    by_number = issue_numbers(definition)
    pilot.require(set(by_number) == set(numbers), "The approved graph does not contain the requested three issues.")
    by_id = {ticket["id"]: number for number, ticket in by_number.items()}
    graph = {number: [by_id[parent] for parent in ticket["depends_on"]] for number, ticket in by_number.items()}
    pilot.require(graph == {total: [], overdue: [total], documentation: []}, "The approved graph differs.")
    records = {number: journal["tickets"][ticket["id"]] for number, ticket in by_number.items()}
    accepted = []
    dispatched = []
    for number, record in records.items():
        commit = record["accepted_commit"]
        attempts = [attempt for attempt in record["attempts"] if attempt["phase"] == "verified"]
        pilot.require(record["status"] == "verified" and len(attempts) == 1,
                      f"Issue #{number} has no unique verified attempt.")
        attempt, = attempts
        checks = attempt["integrated_checks"]
        pilot.require(attempt["resulting_sha"] == checks["revision"] == commit
                      and checks["passed"] and checks["checks"]
                      and [entry["argv"] for entry in checks["checks"]] == definition["checks"]
                      and all(entry["exit_code"] == 0 for entry in checks["checks"]),
                      f"Issue #{number} lacks passing integrated checks for its accepted commit.")
        accepted.append({"issue": number, "sha": commit, "finished_at": attempt["finished_at"],
                         "base_sha": attempt["expected_integration_sha"]})
        for dispatch in record["attempts"]:
            starting_sha = dispatch["expected_integration_sha"]
            if "worker" in dispatch:
                pilot.require(dispatch["worker"]["base"] == starting_sha, f"Issue #{number} worker base differs.")
            dispatched.append({"issue": number, "attempt": dispatch["number"], "base_sha": starting_sha,
                               "started_at": dispatch["started_at"], "phase": dispatch["phase"]})

    accepted.sort(key=lambda item: item["finished_at"])
    expected_base = base
    for record in accepted:
        pilot.require(record["base_sha"] == expected_base and record["sha"] != expected_base,
                      f"Issue #{record['issue']} did not advance the previous integration revision.")
        assert_ancestor(checkout, expected_base, record["sha"])
        expected_base = record["sha"]
    pilot.require(expected_base == verified, "The last accepted commit differs from the verified integration SHA.")
    total_acceptance = next(record for record in accepted if record["issue"] == total)
    for dispatch in (record for record in dispatched if record["issue"] == overdue):
        pilot.require(total_acceptance["finished_at"] <= dispatch["started_at"],
                      "Overdue count was dispatched before the total count passed integration checks.")
        assert_ancestor(checkout, total_acceptance["sha"], dispatch["base_sha"])
    return {"approved": graph, "dispatch_order": sorted(dispatched, key=lambda item: item["started_at"]),
            "acceptance_order": accepted}


def verify_case(args, evidence):
    checkout, base, verified = args.checkout, args.base, args.verified
    evidence.update(base_sha=base, verified_sha=verified)
    for revision in (base, verified):
        pilot.require(re.fullmatch(r"[0-9a-f]{40}", revision)
                      and pilot.git(checkout, "rev-parse", f"{revision}^{{commit}}") == revision,
                      "Use full commit SHAs from the equipment checkout.")
    pilot.require(base != verified and pilot.git(checkout, "rev-parse", "refs/heads/main") == base,
                  "Equipment main must remain at the approved starting revision.")
    pilot.require(args.case == "bug" or base == pilot.SEED, "Start this case from the stock equipment seed.")
    assert_ancestor(checkout, base, verified)
    with TemporaryDirectory(prefix="github-afk-equipment-") as temporary:
        workspace = Path(temporary)
        base_copy, verified_copy = workspace / "base", workspace / "verified"
        clean_clone(checkout, verified_copy, verified)
        if args.case == "feature":
            numbers = (args.total, args.overdue, args.documentation)
            pilot.require(args.journal is not None and None not in numbers and len(set(numbers)) == 3,
                          "Specify the feature journal and three distinct ticket numbers.")
            evidence["dependency_graph"] = verify_feature_graph(checkout, base, verified,
                                                                pilot.read_json(args.journal), numbers)
            check, results, documentation = pilot.check_equipment_checkout(verified_copy, workspace / "database")
            evidence.update(verified_ci={"argv": list(CI), "exit_code": 0, "output": check},
                            verified_cli=results, database_documentation=documentation)
            pilot.require(any(path != "README.md" for path in documentation),
                          "README must link to a dedicated database location page.")
        else:
            clean_clone(checkout, base_copy, base)
            verify = verify_bug if args.case == "bug" else verify_refactor
            verify(base_copy, verified_copy, workspace, evidence)
            clean_at(base_copy, base)
        clean_at(verified_copy, verified)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    setup = actions.add_parser("setup", help="Create an independent equipment checkout")
    verify = actions.add_parser("verify", help="Verify a delivered equipment revision")
    for action in (setup, verify):
        action.add_argument("--case", choices=CASES, required=True)
        action.add_argument("--checkout", type=Path, required=True)
    verify.add_argument("--base", required=True)
    verify.add_argument("--verified", required=True)
    verify.add_argument("--journal", type=Path)
    verify.add_argument("--total", type=int)
    verify.add_argument("--overdue", type=int)
    verify.add_argument("--documentation", type=int)
    args = parser.parse_args()
    args.checkout = args.checkout.resolve()
    evidence = {"case": args.case, "checkout": str(args.checkout), "passed": False}
    try:
        if args.action == "setup":
            setup_checkout(args.case, args.checkout, evidence)
        else:
            verify_case(args, evidence)
        evidence["passed"] = True
    except (pilot.EvaluationError, OSError, subprocess.CalledProcessError, KeyError, ValueError) as error:
        evidence["reason"] = str(error)
        if isinstance(error, subprocess.CalledProcessError):
            evidence["failed_command"] = {"argv": error.cmd, "exit_code": error.returncode,
                                          "stdout": error.stdout, "stderr": error.stderr}
    print(json.dumps(evidence, indent=2, sort_keys=True))
    return 0 if evidence["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
