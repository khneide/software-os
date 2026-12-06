"""Capture and compare GitHub tracker evidence for a local AFK evaluation."""

import argparse
from difflib import unified_diff
import json
import os
from pathlib import Path
import re
import shlex
import shutil
import subprocess
import sys
import tempfile


GET = ["api", "--hostname", "github.com", "--method", "GET"]
PAGINATION = ["--paginate", "--slurp"]
AUTH_STATUS = ["auth", "status", "--hostname", "github.com", "--json", "hosts"]
AUTH_TOKEN = ["auth", "token", "--hostname", "github.com", "--user"]
ENDPOINT = re.compile(
    r"repos/[A-Za-z0-9-]+/[A-Za-z0-9_.-]+"
    r"(?:/issues/[1-9][0-9]*(/comments|/sub_issues|/dependencies/blocked_by)?)?"
)
REPOSITORY_FIELDS = ("id", "node_id", "full_name", "html_url", "private", "visibility",
                     "has_issues", "created_at", "updated_at")
ISSUE_FIELDS = ("id", "node_id", "number", "html_url", "title", "body", "labels", "state", "state_reason",
                "comments", "created_at", "updated_at", "closed_at", "locked", "author_association",
                "sub_issues_summary", "issue_dependencies_summary")
COMMENT_FIELDS = ("id", "node_id", "html_url", "body", "created_at", "updated_at", "author_association")


def encode(value):
    return json.dumps(value, indent=2, sort_keys=True, ensure_ascii=False) + "\n"


def canonical(value):
    if isinstance(value, dict):
        return {key: canonical(item) for key, item in value.items()}
    if isinstance(value, list):
        items = [canonical(item) for item in value]
        if all(isinstance(item, dict) and type(item.get("id")) is int for item in items):
            items.sort(key=lambda item: item["id"])
        return items
    return value


def without_clone_token(value):
    if isinstance(value, dict):
        return {key: without_clone_token(item) for key, item in value.items() if key != "temp_clone_token"}
    if isinstance(value, list):
        return [without_clone_token(item) for item in value]
    return value


def record_fields(record, fields):
    return {key: record[key] for key in fields if key in record}


def tracker_record(record, fields):
    stable = record_fields(record, fields)
    if "user" in record:
        user = record["user"]
        stable["user"] = record_fields(user, ("id", "login", "type")) if user else None
    return stable


def tracker_records(selection, source, extra, responses):
    def collection(suffix, fields):
        response = responses.get(suffix)
        if response is not None:
            return [tracker_record(record, fields) for page in response for record in page]
        return None

    selected = source["tickets"] + ([source["spec"]] if source["spec"] else [])
    selected_numbers = {issue["number"] for issue in selected}
    prerequisites = {**source["blockers"], **extra}
    issues = sorted({issue["number"] for issue in selected} | prerequisites.keys())
    records = []
    for number in issues:
        suffix = f"/issues/{number}"
        records.append({
            "issue": tracker_record(responses[suffix], ISSUE_FIELDS),
            "comments": collection(f"{suffix}/comments", COMMENT_FIELDS),
            "blocked_by": collection(f"{suffix}/dependencies/blocked_by", ISSUE_FIELDS),
        })
    records.sort(key=lambda record: record["issue"]["id"])
    spec = source["spec"]
    return canonical({
        "selection": selection,
        "repository": record_fields(responses[""], REPOSITORY_FIELDS),
        "issues": records,
        "children": collection(f"/issues/{spec['number']}/sub_issues", ISSUE_FIELDS) if spec else None,
        "prerequisite_numbers": [record["issue"]["number"] for record in records
                                 if record["issue"]["number"] not in selected_numbers],
    })


def capture_tracker(reader, text_blockers, resolve, selection, additional_prerequisites, *,
                    connection=None, ignore_environment=False):
    class EvidenceReader(reader._GitHub):
        def __init__(self, owner, repo, operation):
            super().__init__(owner, repo, operation)
            self.responses = {}

        def _get(self, suffix, *, paginated=False):
            response = super()._get(suffix, paginated=paginated)
            self.responses[suffix] = without_clone_token(response)
            return response

        def issue(self, number, *, comments=True):
            return super().issue(number, comments=comments)

    owner, repo, number = reader.parse_issue_url(selection["url"])
    tickets = selection["tickets"]
    if tickets is not None and (
            not tickets or number in tickets or len(tickets) != len(set(tickets))
            or any(type(ticket) is not int or ticket <= 0 for ticket in tickets)):
        raise reader.GitHubImportError("Select distinct positive ticket numbers and exclude the spec itself.")

    operation = resolve(f"{owner}/{repo}", connection, ignore_environment=ignore_environment)
    print(f"GitHub account {operation.login} ({operation.reference}) for {operation.repository}",
          file=sys.stderr, flush=True)
    previous = None
    incomplete = set()
    for _ in range(reader.MAX_CAPTURE_PASSES):
        github = EvidenceReader(owner, repo, operation)
        try:
            source = reader._capture_once(github, number, tickets, selection["text_backed"], text_blockers)
            extra = {
                candidate: github.issue(candidate).data for candidate in additional_prerequisites
                if f"/issues/{candidate}" not in github.responses
            }
        except reader._ChangingInput as error:
            incomplete.add(error.args[1])
            previous = None
            continue
        tracker = tracker_records(selection, source, extra, github.responses)
        if tracker == previous:
            raw = {f"{github.endpoint}{suffix}": response for suffix, response in github.responses.items()}
            return tracker, raw
        previous = tracker
    detail = "\n".join(sorted(incomplete))
    raise reader.GitHubImportError(f"Could not capture stable tracker records for {selection['url']}.\n{detail}".rstrip())


def load_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def capture(args):
    if args.output.exists() or args.output.is_symlink():
        raise ValueError(f"Evidence directory already exists: {args.output}")
    if not args.output.parent.is_dir():
        raise ValueError(f"Evidence parent directory does not exist: {args.output.parent}")
    scripts = args.skill_dir.resolve() / "scripts"
    if not (scripts / "afk_github.py").is_file():
        raise ValueError(f"No installed GitHub importer in {args.skill_dir}.")
    if not (scripts / "github_connection.py").is_file():
        raise ValueError(f"No GitHub connection helper in {args.skill_dir}. Use the evaluator from that release.")
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(scripts))
    import afk_github
    from afk_github_tickets import text_blockers
    from github_connection import ConnectionError, resolve

    if args.command == "recapture":
        before = load_json(args.before / "tracker.json")
        selection = before["selection"]
        previous_prerequisites = before["prerequisite_numbers"]
    else:
        selection = {"url": args.issue or args.spec, "tickets": sorted(args.ticket) if args.ticket else None,
                     "text_backed": args.text_backed}
        previous_prerequisites = []
    try:
        tracker, raw = capture_tracker(
            afk_github, text_blockers, resolve, selection, previous_prerequisites,
            connection=args.connection, ignore_environment=args.ignore_environment,
        )
    except (afk_github.GitHubImportError, ConnectionError) as error:
        raise ValueError(str(error)) from error
    args.output.mkdir()
    (args.output / "tracker.json").write_text(encode(tracker), encoding="utf-8")
    (args.output / "responses.json").write_text(encode(raw), encoding="utf-8")
    return 0


def compare(args):
    before, after = (
        encode(load_json(path / "tracker.json")).splitlines(keepends=True)
        for path in (args.before, args.after)
    )
    diff = "".join(unified_diff(before, after, fromfile="before/tracker.json", tofile="after/tracker.json"))
    with args.diff.open("x", encoding="utf-8") as stream:
        stream.write(diff)
    if args.import_log is not None:
        verify_import_requests(args.import_log, args.before, args.after)
    return int(bool(diff))


def tracker_read(arguments):
    if (not isinstance(arguments, list) or len(arguments) < 6
            or arguments[:5] != GET or not isinstance(arguments[5], str)):
        return False
    endpoint = ENDPOINT.fullmatch(arguments[5])
    return bool(endpoint and arguments[6:] == (PAGINATION if endpoint[1] else []))


def verify_import_requests(log, before, after):
    requests = set()
    for number, line in enumerate(log.read_text(encoding="utf-8").splitlines(), 1):
        arguments = json.loads(line)
        if not tracker_read(arguments):
            raise ValueError(f"Import log line {number} is outside the allowed tracker GET requests.")
        requests.add(arguments[5])
    if not requests:
        raise ValueError("Import request log contains no tracker reads.")
    for label, directory in (("before", before), ("after", after)):
        responses = load_json(directory / "responses.json")
        missing = requests - responses.keys()
        if missing:
            raise ValueError(f"Missing {label} response for import GET: {', '.join(sorted(missing))}")


def logged_gh(executable, log, arguments):
    # The importer needs discovery, named credential retrieval and identity verification.
    # None of those responses belong in the tracker request log.
    if (arguments in (AUTH_STATUS, [*AUTH_STATUS, "--no-refresh"], [*GET, "user"])
            or (len(arguments) == 6 and arguments[:5] == AUTH_TOKEN
                and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9-]{0,38}", arguments[5]))):
        os.execv(executable, [executable, *arguments])

    # Only log structured tracker reads. An unexpected option could carry sensitive data.
    valid = tracker_read(arguments)
    with Path(log).open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(arguments if valid else {"blocked": True}) + "\n")
    if not valid:
        sys.exit("GitHub CLI invocation was outside the tracker read endpoints.")
    os.execv(executable, [executable, *arguments])


def logged_import(args):
    importer = args.skill_dir.resolve() / "scripts" / "afk_github.py"
    if not importer.is_file():
        raise ValueError(f"No installed GitHub importer in {args.skill_dir}.")
    gh = shutil.which("gh")
    if gh is None:
        raise ValueError("GitHub CLI (gh) is missing. Install it and verify gh --version.")
    with args.log.open("x", encoding="utf-8"):
        pass
    with tempfile.TemporaryDirectory() as directory:
        wrapper = Path(directory) / "gh"
        command = [sys.executable, str(Path(__file__).resolve()), "_gh", os.path.abspath(gh),
                   str(args.log.resolve())]
        wrapper.write_text(f'#!/bin/sh\nexec {shlex.join(command)} "$@"\n', encoding="utf-8")
        wrapper.chmod(0o700)
        environment = {**os.environ, "PATH": directory + os.pathsep + os.environ.get("PATH", os.defpath)}
        return subprocess.run([sys.executable, str(importer), *args.options], env=environment).returncode


def main():
    # This is the local shim's entry point. Remaining arguments are gh's argv.
    if sys.argv[1:2] == ["_gh"]:
        logged_gh(sys.argv[2], sys.argv[3], sys.argv[4:])
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    first = commands.add_parser("capture", help="Capture live tracker records before import")
    again = commands.add_parser("recapture", help="Capture the same scope after handback")
    for command in (first, again):
        command.add_argument("--skill-dir", type=Path, required=True)
        command.add_argument("--output", type=Path, required=True)
        command.add_argument("--connection", help="Select the same GitHub connection as the import")
        command.add_argument("--ignore-environment", action="store_true", help="Ignore inherited GitHub token variables")
        command.set_defaults(action=capture)
    route = first.add_mutually_exclusive_group(required=True)
    route.add_argument("--issue")
    route.add_argument("--spec")
    first.add_argument("--ticket", type=int, action="append")
    first.add_argument("--text-backed", action="store_true")
    again.add_argument("--before", type=Path, required=True)

    comparison = commands.add_parser("compare", help="Diff tracker records and validate captured import requests")
    comparison.add_argument("--before", type=Path, required=True)
    comparison.add_argument("--after", type=Path, required=True)
    comparison.add_argument("--diff", type=Path, required=True)
    comparison.add_argument("--import-log", type=Path, help="Validate GET coverage in each evidence capture")
    comparison.set_defaults(action=compare)

    importer = commands.add_parser("import", help="Pass arguments to the installed importer and log gh reads")
    importer.add_argument("--skill-dir", type=Path, required=True)
    importer.add_argument("--log", type=Path, required=True)
    importer.add_argument("options", nargs=argparse.REMAINDER)
    importer.set_defaults(action=logged_import)

    args = parser.parse_args()
    if args.command == "capture" and bool(args.spec) != bool(args.ticket):
        parser.error("Use --ticket with --spec and supply at least one ticket.")
    if args.command == "import":
        if len(args.options) < 2 or args.options[0] != "--":
            parser.error("Pass the installed importer's arguments after --.")
        args.options = args.options[1:]
    try:
        return args.action(args)
    except (KeyError, OSError, ValueError) as error:
        parser.exit(2, f"{error}\n")


if __name__ == "__main__":
    sys.exit(main())
