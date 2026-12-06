"""Render and publish the approved Markdown inputs for a captured GitHub import."""

import fcntl
import hashlib
import json
import os
import re
from pathlib import Path
from tempfile import TemporaryDirectory

from afk import GITHUB_TICKET_MARKER, PreflightError, markdown_snapshot, ticket_snapshots
from afk_github_tickets import TicketInterpretationError


IMPORTS_PATH = Path(".scratch/afk-imports")
ISSUE_FIELDS = ("id", "number", "url", "title")


def issue_summary(issue):
    return {field: issue[field] for field in ISSUE_FIELDS}


def acceptance_summary(ticket):
    return {key: ticket["acceptance"][key] for key in ("source", "url", "criteria")}


def select_dependencies(capture):
    selected = {ticket["number"] for ticket in capture["tickets"]}
    dependencies = {}
    completed = {}
    for ticket in capture["tickets"]:
        edges, assumptions = [], []
        for number in ticket["blocker_numbers"]:
            blocker = capture["blockers"][number]
            if number == ticket["number"]:
                raise TicketInterpretationError(f"{ticket['url']} cannot block itself (self-dependency).")
            if number in selected:
                edges.append(number)
            elif blocker["state"] == "open":
                raise TicketInterpretationError(
                    f"{ticket['url']} requires open blocker {blocker['url']}. "
                    "Select the blocker in a spec import or resolve it before importing."
                )
            elif blocker["state_reason"] != "completed":
                raise TicketInterpretationError(
                    f"{ticket['url']} requires {blocker['url']}, closed with reason "
                    f"{blocker['state_reason'] or 'unknown'!r}. Clarify whether the prerequisite is satisfied."
                )
            else:
                assumptions.append(number)
                completed[number] = blocker
        dependencies[ticket["number"]] = edges, assumptions
    return dependencies, completed


def json_text(record):
    return json.dumps(record, ensure_ascii=False, indent=2, sort_keys=True)


def fenced(body, language=""):
    # Keep the original body, including its line endings, inside one Markdown fence.
    size = max((len(match[0]) + 1 for match in re.finditer(r"~{3,}", body)), default=3)
    fence = "~" * size
    return f"{fence}{language}\n{body}\n{fence}"


def record_metadata(record):
    return {key: value for key, value in record.items()
            if key not in {"body", "comments", "acceptance", "membership", "blocker_numbers"}}


def provenance(repository, issue, *, acceptance=None, relationships=None, completed=()):
    authority_url = issue["url"] if acceptance is None else acceptance["url"]
    metadata = {
        "repository": repository,
        "issue": record_metadata(issue),
        "authority_url": authority_url,
        "comments": [record_metadata(comment) for comment in issue["comments"]],
    }
    if acceptance is not None:
        metadata["acceptance"] = acceptance
    if relationships is not None:
        metadata["relationships"] = relationships
    sections = ["## GitHub source", "### Metadata", fenced(json_text(metadata), "json")]
    for record in [issue, *issue["comments"]]:
        name = "issue body" if record is issue else f"comment #{record['id']}"
        name = f"Authoritative {name}" if record["url"] == authority_url else name.capitalize()
        sections.extend((f"### {name}", fenced(record["body"], "markdown")))
    for blocker in completed:
        sections.extend((
            f"### Completed blocker #{blocker['number']}",
            f"Assumption about the chosen base: the work in {blocker['url']} is already present.",
            fenced(json_text(record_metadata(blocker)), "json"),
            fenced(blocker["body"], "markdown"),
        ))
    return "\n\n".join(sections)


def title_line(issue):
    title = " ".join(issue["title"].splitlines()).strip().replace("<!--", "&lt;!--")
    return f"# {issue['number']}: {title}"


def render(capture):
    repository = capture["repository"]
    tickets = sorted(capture["tickets"], key=lambda issue: issue["id"])
    spec = capture["spec"]
    scope = spec if spec is not None else tickets[0]
    dependencies, completed = select_dependencies(capture)
    scope_acceptance = acceptance_summary(scope) if spec is None else None
    scope_evidence = provenance(repository, scope, acceptance=scope_acceptance)
    files = {"spec.md": f"{title_line(scope)}\n\n{scope_evidence}\n".encode()}
    identifiers = {ticket["number"]: f"{ticket['number']}-github-{ticket['id']}" for ticket in tickets}
    summaries = []
    expected = {}
    for ticket in tickets:
        number = ticket["number"]
        identifier = identifiers[number]
        edges, assumptions = dependencies[number]
        acceptance = acceptance_summary(ticket)
        controls = [
            title_line(ticket), GITHUB_TICKET_MARKER, "", "Status: ready-for-agent",
            "Blocked by: " + (", ".join(f"#{blocker}" for blocker in edges) or "None."),
        ]
        criteria = "\n".join(
            "- [ ] " + " ".join(line.strip() for line in criterion.splitlines() if line.strip())
            for criterion in acceptance["criteria"]
        )
        relationships = {
            "membership": ticket["membership"],
            "blocker_source": "text" if capture["native_blockers"] is None else "native",
            "blockers": [issue_summary(capture["blockers"][number]) for number in ticket["blocker_numbers"]],
            "selected_blockers": edges,
            "completed_blockers": assumptions,
        }
        evidence = provenance(repository, ticket, acceptance=acceptance, relationships=relationships,
                              completed=[completed[number] for number in assumptions])
        files[f"issues/{identifier}.md"] = "\n".join([*controls, "", criteria, "", evidence, ""]).encode()
        expected[identifier] = criteria, [identifiers[blocker] for blocker in edges]
        summaries.append({**issue_summary(ticket), "acceptance": acceptance,
                          "membership": ticket["membership"], "blocker_numbers": edges,
                          "completed_blockers": assumptions})
    source = {
        "repository": repository,
        "spec": issue_summary(spec) if spec is not None else None,
        "tickets": summaries,
        "completed_blockers": [
            {**issue_summary(blocker), "state": blocker["state"], "state_reason": blocker["state_reason"]}
            for blocker in sorted(completed.values(), key=lambda issue: issue["id"])
        ],
    }
    return files, expected, source


def inputs(checkout, directory, files):
    prefix = directory.relative_to(checkout).as_posix()
    return f"{prefix}/spec.md", [f"{prefix}/{name}" for name in files if name != "spec.md"]


def validate(checkout, directory, files, expected):
    spec_name, ticket_names = inputs(checkout, directory, files)
    spec = markdown_snapshot(checkout, spec_name, "Spec")
    parsed = ticket_snapshots(checkout, ticket_names, spec)
    for ticket in parsed:
        if (ticket["acceptance"], ticket["depends_on"]) != expected[ticket["id"]]:
            raise PreflightError(f"Generated acceptance criteria or blockers did not round trip in {ticket['path']}.")


def ordinary_directory(path):
    if path.is_symlink() or not path.is_dir():
        raise PreflightError(f"GitHub snapshot needs an ordinary directory at {path}.")


def verify_existing(directory, files):
    ordinary_directory(directory)
    issues = directory / "issues"
    ordinary_directory(issues)
    if ({path.name for path in directory.iterdir()} != {"spec.md", "issues"}
            or {f"issues/{path.name}" for path in issues.iterdir()} != files.keys() - {"spec.md"}):
        raise PreflightError(f"Existing GitHub snapshot has unexpected paths at {directory}.")
    for name, contents in files.items():
        path = directory / name
        if path.is_symlink() or not path.is_file() or path.read_bytes() != contents:
            raise PreflightError(f"Existing GitHub snapshot has an unexpected file or bytes at {path}.")


def publish(checkout, capture):
    files, expected, source = render(capture)
    manifest = {name: hashlib.sha256(contents).hexdigest() for name, contents in files.items()}
    digest = hashlib.sha256(json_text(manifest).encode()).hexdigest()
    root = checkout / IMPORTS_PATH
    for directory in (root.parent, root):
        directory.mkdir(exist_ok=True)
        ordinary_directory(directory)
    destination = root / digest

    # A directory lock serializes the existence check and atomic rename across imports.
    lock = os.open(root, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if destination.exists() or destination.is_symlink():
            verify_existing(destination, files)
            validate(checkout, destination, files, expected)
        else:
            with TemporaryDirectory(prefix=".import-", dir=root) as temporary:
                staged = Path(temporary)
                (staged / "issues").mkdir()
                for name, contents in files.items():
                    (staged / name).write_bytes(contents)
                validate(checkout, staged, files, expected)
                staged.rename(destination)
    finally:
        os.close(lock)

    spec, tickets = inputs(checkout, destination, files)
    return {"checkout": str(checkout), "spec": spec, "tickets": tickets, "source": source}
