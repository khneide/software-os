"""Prepare a stable set of GitHub issue inputs for a local AFK run."""

import argparse
import json
import re
import subprocess
import sys
from pathlib import Path
from dataclasses import dataclass
from typing import Optional


ISSUE_URL = re.compile(
    r"https://github\.com/([A-Za-z0-9-]+)/([A-Za-z0-9_.-]+)/(issues|pull)/([1-9][0-9]*)/?",
    re.IGNORECASE,
)
MAX_CAPTURE_PASSES = 4


class GitHubImportError(Exception):
    """The GitHub input could not be captured or validated."""


class _ChangingInput(Exception):
    """An issue changed while the current pass was collecting it."""


@dataclass(frozen=True)
class _IssueRead:
    data: dict
    child_count: Optional[int]
    blocker_count: Optional[int]


def parse_issue_url(value):
    match = ISSUE_URL.fullmatch(value) if isinstance(value, str) else None
    if not match or match[2] in {".", ".."}:
        raise GitHubImportError("Use a full https://github.com/OWNER/REPO/issues/NUMBER URL.")
    if match[3].lower() == "pull":
        raise GitHubImportError(f"Pull requests cannot be imported: {value}")
    try:
        return match[1], match[2], int(match[4])
    except ValueError as error:
        raise GitHubImportError("The GitHub issue number is invalid.") from error


def _positive_integer(value):
    return type(value) is int and value > 0


def _read_error(url, endpoint, stderr, paginated, operation):
    detail = stderr.lower()
    http = re.search(r"\bhttp[ /:]*(\d{3})\b", detail)
    status = http[1] if http else None
    target = f"{url} ({endpoint})"
    if status == "429" or "rate limit" in detail or "abuse detection" in detail:
        return GitHubImportError(f"GitHub rate limit reached reading {target}. Retry after the limit resets.")
    if status == "401" or any(message in detail for message in (
        "gh auth login", "bad credentials", "authentication required", "requires authentication",
    )):
        return GitHubImportError(
            f"GitHub sign-in for {operation.login} ({operation.reference}) failed reading {target}. "
            "Reconnect the chosen GitHub credential or select another connection and retry."
        )
    if status in {"403", "404", "451"}:
        return GitHubImportError(
            f"GitHub denied or could not find {target} (HTTP {status}). "
            f"Verify the issue URL and Issues read access for {operation.login} on {operation.repository}."
        )
    if "unknown flag: --slurp" in detail:
        return GitHubImportError("Upgrade GitHub CLI to a version that supports gh api --paginate --slurp.")
    operation = "could not read all pages of" if paginated else "could not read"
    reason = f" (HTTP {status})" if status else ""
    return GitHubImportError(f"GitHub {operation} {target}{reason}. Check connectivity and retry.")


class _GitHub:
    def __init__(self, owner, repo, operation):
        self.name = f"{owner}/{repo}"
        self.url = f"https://github.com/{self.name}"
        self.endpoint = f"repos/{self.name}"
        self.operation = operation

    def _get(self, suffix, *, paginated=False):
        from github_connection import ConnectionError

        endpoint = f"{self.endpoint}{suffix}"
        issue_match = re.match(r"/issues/([1-9][0-9]*)(?:/|$)", suffix)
        url = self.issue_url(issue_match[1]) if issue_match else self.url
        command = ["api", "--hostname", "github.com", "--method", "GET", endpoint]
        if paginated:
            command.extend(["--paginate", "--slurp"])
        try:
            result = self.operation.run(command)
        except ConnectionError as error:
            raise GitHubImportError(str(error)) from error
        except subprocess.TimeoutExpired as error:
            raise GitHubImportError(f"GitHub read timed out for {url} ({endpoint}). Check connectivity and retry.") from error
        except OSError as error:
            raise GitHubImportError(f"Could not run GitHub CLI: {error.strerror}.") from error
        if result.returncode:
            raise _read_error(url, endpoint, result.stderr, paginated, self.operation)
        try:
            return json.loads(result.stdout)
        except ValueError as error:
            raise GitHubImportError(f"Invalid GitHub JSON for {endpoint}. Retry the read.") from error

    def collection(self, suffix):
        pages = self._get(suffix, paginated=True)
        if not isinstance(pages, list) or not pages or any(not isinstance(page, list) for page in pages):
            raise GitHubImportError(f"Incomplete GitHub pages for {self.endpoint}{suffix}. Retry the read.")
        items = [item for page in pages for item in page]
        if any(not isinstance(item, dict) or not _positive_integer(item.get("id")) for item in items):
            raise GitHubImportError(f"Invalid GitHub records for {self.endpoint}{suffix}. Retry the read.")
        ids = {item["id"] for item in items}
        if len(ids) != len(items):
            raise GitHubImportError(f"Incomplete GitHub pages for {self.endpoint}{suffix}: repeated record IDs.")
        return sorted(items, key=lambda item: item["id"])

    def repository(self):
        repository = self._get("")
        if not isinstance(repository, dict) or not _positive_integer(repository.get("id")):
            raise GitHubImportError(f"GitHub did not return a repository ID for {self.url}.")
        name, url = repository.get("full_name"), repository.get("html_url")
        if not (isinstance(name, str) and name.lower() == self.name.lower()
                and isinstance(url, str) and url.lower() == self.url.lower()):
            raise GitHubImportError(f"GitHub returned a different repository for {self.url}. Use its current issue URL.")
        return {"id": repository["id"], "full_name": name, "url": url}

    def issue_url(self, number):
        return f"{self.url}/issues/{number}"

    def _issue_ref(self, value):
        url = value.get("html_url")
        if "pull_request" in value:
            raise GitHubImportError(f"Pull requests cannot be imported: {url}")
        owner, repo, number = parse_issue_url(url)
        if (not _positive_integer(value.get("id")) or not _positive_integer(value.get("number"))
                or value["number"] != number):
            raise GitHubImportError(f"Invalid GitHub issue identity for {url}. Retry the read.")
        return f"{owner}/{repo}", {"id": value["id"], "number": number, "url": url}

    def issue(self, number, *, comments=False):
        suffix = f"/issues/{number}"
        issue = self._get(suffix)
        url = self.issue_url(number)
        if not isinstance(issue, dict):
            raise GitHubImportError(f"Invalid GitHub issue response for {url}. Retry the read.")
        name, reference = self._issue_ref(issue)
        if name.lower() != self.name.lower() or reference["number"] != number:
            raise GitHubImportError(f"GitHub returned a different issue for {url}. Use its current URL.")
        labels = issue.get("labels")
        if not isinstance(labels, list) or any(
            not isinstance(label, dict) or not isinstance(label.get("name"), str) for label in labels
        ):
            raise GitHubImportError(f"Invalid GitHub labels for {url}. Retry the read.")
        state = _required_text(issue, "state", url)
        if state not in {"open", "closed"}:
            raise GitHubImportError(f"Invalid GitHub issue state for {url}. Retry the read.")
        data = {
            **reference,
            "title": _required_text(issue, "title", url),
            "body": _body(issue, url),
            "labels": sorted(label["name"] for label in labels),
            "state": state,
            "state_reason": issue.get("state_reason"),
            "updated_at": _required_text(issue, "updated_at", url),
            "author": _author(issue, url),
            "author_association": issue.get("author_association"),
            "comments": self._comments(suffix, reference, issue.get("comments")) if comments else [],
        }
        return _IssueRead(
            data,
            _summary_count(issue, "sub_issues_summary", "total", url),
            _summary_count(issue, "issue_dependencies_summary", "total_blocked_by", url),
        )

    def _comments(self, suffix, issue, count):
        url = issue["url"]
        if type(count) is not int or count < 0:
            raise GitHubImportError(f"Invalid GitHub comment count for {url}. Retry the read.")
        records = self.collection(f"{suffix}/comments")
        _require_complete(records, count, "comment", url)
        comments = []
        for comment in records:
            comment_url = _required_text(comment, "html_url", url)
            expected = f"{url.rstrip('/')}#issuecomment-{comment['id']}"
            if comment_url.lower() != expected.lower():
                raise GitHubImportError(f"GitHub returned a comment from a different issue for {url}.")
            comments.append({
                "id": comment["id"],
                "url": comment_url,
                "body": _body(comment, comment_url),
                "updated_at": _required_text(comment, "updated_at", comment_url),
                "author": _author(comment, comment_url),
                "author_association": comment.get("author_association"),
            })
        return comments

    def children(self, spec, tickets):
        selected = {ticket["number"]: ticket for ticket in tickets}
        children = []
        records = self.collection(f"/issues/{spec.data['number']}/sub_issues")
        _require_complete(records, spec.child_count, "child issue", spec.data["url"])
        for record in records:
            name, reference = self._issue_ref(record)
            if name.lower() == self.name.lower() and reference["number"] in selected:
                child = selected[reference["number"]]
                if child["id"] != reference["id"]:
                    raise _ChangingInput(child["url"], f"inconsistent child issue identity for {child['url']}")
                children.append(reference)
        return children

    def blocked_by(self, issue):
        records = self.collection(f"/issues/{issue.data['number']}/dependencies/blocked_by")
        _require_complete(records, issue.blocker_count, "blocker", issue.data["url"])
        blockers = []
        for record in records:
            name, reference = self._issue_ref(record)
            if name.lower() != self.name.lower():
                raise GitHubImportError(f"Cross-repository blocker for {issue.data['url']}: {reference['url']}")
            blockers.append(reference)
        return blockers


def _summary_count(issue, summary, field, url):
    if issue.get(summary) is None:
        return None
    group = issue[summary]
    if not isinstance(group, dict):
        raise GitHubImportError(f"Invalid GitHub {summary} for {url}. Retry the read.")
    count = group.get(field)
    if count is not None and (type(count) is not int or count < 0):
        raise GitHubImportError(f"Invalid GitHub {summary}.{field} for {url}. Retry the read.")
    return count


def _require_complete(records, count, collection, url):
    if count is not None and len(records) != count:
        raise _ChangingInput(
            url, f"incomplete {collection} pages for {url}: expected {count}, received {len(records)}"
        )


def _required_text(record, key, url):
    text = record.get(key)
    if not isinstance(text, str) or not text.strip():
        raise GitHubImportError(f"Missing or invalid GitHub {key} for {url}. Retry the read.")
    return text


def _body(record, url):
    body = record.get("body")
    if body is None:
        return ""
    if not isinstance(body, str):
        raise GitHubImportError(f"Invalid GitHub body for {url}. Retry the read.")
    return body


def _author(record, url):
    author = record.get("user")
    if author is None:
        return None
    if not isinstance(author, dict) or not _positive_integer(author.get("id")):
        raise GitHubImportError(f"Invalid GitHub author for {url}. Retry the read.")
    return {"id": author["id"], "login": _required_text(author, "login", url)}


def _capture_once(github, number, ticket_numbers, text_backed, text_blockers):
    repository = github.repository()
    spec_read = None if ticket_numbers is None else github.issue(number, comments=True)
    ticket_reads = sorted(
        (github.issue(ticket, comments=True) for ticket in ticket_numbers or (number,)),
        key=lambda issue: issue.data["id"],
    )
    spec = spec_read.data if spec_read else None
    tickets = [issue.data for issue in ticket_reads]
    native_children = github.children(spec_read, tickets) if spec_read and not text_backed else None
    native_blockers = None if text_backed else {
        issue.data["number"]: github.blocked_by(issue) for issue in ticket_reads
    }
    refs = [
        reference for group in (native_blockers or {}).values()
        for reference in group
    ]
    blocker_numbers = {reference["number"] for reference in refs}
    # Only selected ticket bodies supply text references. Comments are source evidence.
    if text_blockers is not None:
        for ticket in tickets:
            for blocker in text_blockers(ticket):
                if not _positive_integer(blocker):
                    raise GitHubImportError(f"Invalid blocker number for {ticket['url']}.")
                blocker_numbers.add(blocker)

    known_issues = {ticket["number"]: ticket for ticket in tickets}
    if spec:
        known_issues[spec["number"]] = spec
    blockers = {}
    for blocker in sorted(blocker_numbers):
        blockers[blocker] = known_issues.get(blocker) or github.issue(blocker).data
    for reference in refs:
        if blockers[reference["number"]]["id"] != reference["id"]:
            url = reference["url"]
            raise _ChangingInput(url, f"inconsistent blocker issue identity for {url}")
    return {
        "repository": repository,
        "spec": spec,
        "tickets": tickets,
        "native_children": native_children,
        "native_blockers": native_blockers,
        "blockers": blockers,
    }


def _changes(before, after):
    affected = set()
    for group in ("tickets", "blockers"):
        left = before[group].values() if group == "blockers" else before[group]
        right = after[group].values() if group == "blockers" else after[group]
        left = {issue["url"]: issue for issue in left}
        right = {issue["url"]: issue for issue in right}
        affected.update(url for url in left.keys() | right.keys() if left.get(url) != right.get(url))
    if before["spec"] != after["spec"] or before["native_children"] != after["native_children"]:
        affected.add(after["spec"]["url"])
    if before["native_blockers"] != after["native_blockers"]:
        for issue in after["tickets"]:
            number = issue["number"]
            if before["native_blockers"].get(number) != after["native_blockers"].get(number):
                affected.add(issue["url"])
    if before["repository"] != after["repository"]:
        affected.update(issue["url"] for issue in after["tickets"])
        if after["spec"]:
            affected.add(after["spec"]["url"])
    return affected


def capture(issue_url, ticket_numbers=None, *, text_backed=False, text_blockers=None,
            connection=None, remember_connection=False, ignore_environment=False, on_connection=None):
    """Read a standalone issue or a spec and explicit selection, then confirm the source stayed stable.

    Explicit text-backed mode skips native relationship endpoints. The optional
    text_blockers reader supplies same-repo numbers declared in each ticket body.
    """
    from github_connection import ConnectionError, resolve

    owner, repo, number = parse_issue_url(issue_url)
    if ticket_numbers is not None:
        ticket_numbers = tuple(ticket_numbers)
        if (not ticket_numbers or any(not _positive_integer(ticket) for ticket in ticket_numbers)
                or number in ticket_numbers or len(set(ticket_numbers)) != len(ticket_numbers)):
            raise GitHubImportError("Select distinct positive ticket numbers and exclude the spec itself.")
        ticket_numbers = tuple(sorted(ticket_numbers))
    try:
        operation = resolve(f"{owner}/{repo}", connection, ignore_environment=ignore_environment)
        if remember_connection:
            operation.require_rememberable()
    except ConnectionError as error:
        raise GitHubImportError(str(error)) from error
    if on_connection is not None:
        on_connection(operation.repository, operation.login, operation.reference)
    github = _GitHub(owner, repo, operation)
    previous = None
    changed, incomplete = set(), set()
    for _ in range(MAX_CAPTURE_PASSES):
        try:
            current = _capture_once(github, number, ticket_numbers, text_backed, text_blockers)
        except _ChangingInput as error:
            url, detail = error.args
            changed.add(url)
            incomplete.add(detail)
            previous = None
            continue
        if previous is not None:
            differences = _changes(previous, current)
            if not differences:
                if remember_connection:
                    try:
                        operation.remember()
                    except ConnectionError as error:
                        raise GitHubImportError(str(error)) from error
                return current
            changed.update(differences)
        previous = current
    details = f" ({'; '.join(sorted(incomplete))})" if incomplete else ""
    raise GitHubImportError(
        f"GitHub input changed or could not be captured consistently: {', '.join(sorted(changed))}{details}. "
        "Retry when the selected source is stable."
    )


def main():
    sys.dont_write_bytecode = True
    from afk import PreflightError, checkout_root
    from afk_github_snapshot import publish
    from afk_github_tickets import TicketInterpretationError, interpret, text_blockers
    from github_connection import add_selection_arguments

    def criterion(value):
        number, separator, statement = value.partition(":")
        if not separator or not re.fullmatch(r"[1-9][0-9]*", number) or not statement.strip():
            raise argparse.ArgumentTypeError("Use NUMBER:TEXT with verbatim text from the selected issue.")
        try:
            return int(number), statement
        except ValueError as error:
            raise argparse.ArgumentTypeError("Use a valid issue number.") from error

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--checkout", required=True, type=Path, help="Root of the target Git checkout")
    route = parser.add_mutually_exclusive_group(required=True)
    route.add_argument("--issue", help="GitHub.com URL of a standalone ticket")
    route.add_argument("--spec", help="GitHub.com URL of the parent spec")
    parser.add_argument("--ticket", action="append", type=int, help="Selected child ticket number (repeatable)")
    parser.add_argument("--ready-label", default="ready-for-agent", help="Project's mapped ready label")
    parser.add_argument("--text-backed", action="store_true",
                        help="Use issue-body relationships for trackers without native relationships")
    parser.add_argument("--brief-url", action="append", default=[], help="Exact Agent Brief comment URL (repeatable)")
    parser.add_argument("--criterion", action="append", type=criterion, default=[],
                        help="Verbatim acceptance statement as NUMBER:TEXT (repeatable)")
    parser.add_argument("--inspect", action="store_true",
                        help="Read the selected issues and comments without publishing a snapshot")
    add_selection_arguments(parser)
    args = parser.parse_args()
    if args.issue is not None and args.ticket:
        parser.error("--ticket requires --spec.")
    if args.spec is not None and not args.ticket:
        parser.error("--spec requires at least one --ticket.")
    if not args.ready_label.strip():
        parser.error("--ready-label must be nonempty.")

    prose = {}
    for number, statement in args.criterion:
        prose.setdefault(number, []).append(statement)
    try:
        checkout = checkout_root(args.checkout, str(args.checkout.resolve()))
        url = args.issue if args.issue is not None else args.spec
        source = capture(
            url, args.ticket, text_backed=args.text_backed, text_blockers=text_blockers,
            connection=args.connection, remember_connection=args.remember_connection,
            ignore_environment=args.ignore_environment,
            on_connection=lambda repository, login, reference: print(
                f"GitHub account {login} ({reference}) for {repository}",
                file=sys.stderr, flush=True,
            ),
        )
        if args.inspect:
            result = source
        else:
            ready = interpret(source, ready_label=args.ready_label, brief_urls=args.brief_url, prose=prose)
            result = publish(checkout, ready)
        print(json.dumps(result, indent=2, sort_keys=True))
    except (GitHubImportError, TicketInterpretationError, PreflightError, OSError, RuntimeError) as error:
        parser.exit(1, f"{error}\n")


if __name__ == "__main__":
    main()
