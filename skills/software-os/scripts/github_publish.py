"""Read a planning issue or publish an approved Software OS GitHub draft."""

import argparse
from dataclasses import dataclass
import hashlib
import hmac
import json
from pathlib import Path
import re
import subprocess
import sys
from typing import Optional
from urllib.parse import quote

sys.dont_write_bytecode = True
import github_connection


class PublicationError(Exception):
    """A planning issue read or authorized publication could not finish."""


@dataclass(frozen=True)
class DraftIssue:
    key: str
    title: str
    body: str
    blockers: tuple


@dataclass(frozen=True)
class Draft:
    kind: str
    issues: tuple
    parent: Optional[int]
    relationships: str


def positive_integer(value):
    return type(value) is int and value > 0


def draft_issue(draft, *, ticket=False):
    allowed = {"title", "body", "key", "blocked_by"} if ticket else {"title", "body"}
    if (
        not isinstance(draft, dict)
        or draft.keys() != allowed
        or any(not isinstance(draft[name], str) or not draft[name].strip() for name in ("title", "body"))
    ):
        raise PublicationError("Each draft needs a title and body. Each ticket also needs key and blocked_by.")
    if not ticket:
        return DraftIssue("spec", draft["title"], draft["body"], ())
    key = draft["key"]
    blockers = draft["blocked_by"]
    if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_-]{0,63}", key):
        raise PublicationError("Use a unique short identifier for each ticket key.")
    if not isinstance(blockers, list) or any(
        not isinstance(blocker, str) and not positive_integer(blocker)
        for blocker in blockers
    ):
        raise PublicationError("Each blocked_by entry needs a ticket key or an existing positive issue number.")
    if len(blockers) != len(set(blockers)):
        raise PublicationError("List each blocker once per ticket.")
    return DraftIssue(key, draft["title"], draft["body"], tuple(blockers))


def unique_keys(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise PublicationError("The draft JSON contains duplicate fields.")
    return fields


def load_draft(path):
    try:
        payload = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique_keys)
    except (OSError, ValueError) as error:
        raise PublicationError("Could not read the draft as a UTF-8 JSON file.") from error
    if isinstance(payload, dict) and payload.keys() == {"spec"}:
        return Draft("spec", (draft_issue(payload["spec"]),), None, "native")
    if (
        not isinstance(payload, dict)
        or payload.keys() - {"parent", "relationships", "tickets"}
        or not isinstance(payload.get("tickets"), list)
        or not payload["tickets"]
    ):
        raise PublicationError("Supply a spec or a nonempty set of tickets in the draft.")
    parent = payload.get("parent")
    if parent is not None and not positive_integer(parent):
        raise PublicationError("The draft parent must be a positive issue number in the target repository.")
    relationships = payload.get("relationships", "native")
    if relationships not in ("native", "text"):
        raise PublicationError("Use native or text for draft relationships.")

    tickets = [draft_issue(entry, ticket=True) for entry in payload["tickets"]]
    keys = {ticket.key for ticket in tickets}
    if len(keys) != len(tickets):
        raise PublicationError("Each draft ticket needs a distinct key.")
    if any(isinstance(blocker, str) and blocker not in keys
           for ticket in tickets for blocker in ticket.blockers):
        raise PublicationError("Every ticket blocker key must match a ticket in the draft.")

    remaining = list(tickets)
    ordered = []
    completed = set()
    while remaining:
        for ticket in remaining:
            if all(positive_integer(blocker) or blocker in completed for blocker in ticket.blockers):
                ordered.append(ticket)
                completed.add(ticket.key)
                remaining.remove(ticket)
                break
        else:
            raise PublicationError("Resolve the cycle in the draft ticket blockers before publishing.")
    return Draft("tickets", tuple(ordered), parent, relationships)


def text_relationship_header(parent, blockers):
    lines = []
    if parent is not None:
        lines.append(f"Part of #{parent}")
    if blockers:
        references = [f"#{ref}" if positive_integer(ref) else f"#<draft:{ref}>" for ref in blockers]
        lines.append("Blocked by: " + ", ".join(references))
    return "\n".join(lines) + "\n\n" if lines else ""


def prepare_publication(operation, draft, ready_label):
    payload = {
        "schema_version": 1,
        "repository": operation.repository,
        "login": operation.login,
        "connection": operation.reference,
        "ready_label": ready_label,
        "kind": draft.kind,
        "parent": draft.parent,
        "relationships": draft.relationships,
        "issues": [
            {
                "key": entry.key, "title": entry.title, "body": entry.body,
                "blocked_by": list(entry.blockers),
                "text_header": text_relationship_header(draft.parent, entry.blockers)
                if draft.relationships == "text" else "",
            }
            for entry in draft.issues
        ],
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    operation.require_credential_free(canonical)
    try:
        digest = hashlib.sha256(canonical.encode("utf-8")).hexdigest()
    except UnicodeEncodeError:
        raise PublicationError("Use valid Unicode in the draft and publication settings.") from None
    return {"publication": payload, "approval_sha256": digest}


class Tracker:
    def __init__(self, operation):
        self.operation = operation
        self.repository = operation.repository
        self.url = f"https://github.com/{self.repository}"
        self.endpoint = f"repos/{self.repository}"

    def request(self, suffix="", *, payload=None, paginated=False):
        method = "GET" if payload is None else "POST"
        args = ["api", "--hostname", "github.com", "--method", method, self.endpoint + suffix]
        options = {}
        if payload is not None:
            args.extend(["--input", "-"])
            options["input"] = json.dumps(payload)
        if paginated:
            args.extend(["--paginate", "--slurp"])
        action = f"{method} {self.url}{suffix} as {self.operation.login}"
        try:
            result = self.operation.run(args, **options)
        except subprocess.TimeoutExpired as error:
            raise PublicationError(f"GitHub timed out on {action}.") from error
        except OSError as error:
            raise PublicationError(f"Could not run GitHub CLI for {action}.") from error
        if result.returncode:
            match = re.search(r"\bHTTP[ /:]*(\d{3})\b", result.stderr, re.IGNORECASE)
            status = f" (HTTP {match[1]})" if match else ""
            access = "write" if method == "POST" else "read"
            raise PublicationError(
                f"GitHub failed on {action}{status}. Verify the repository, the selected connection's "
                f"Issues {access} permission and GitHub connectivity."
            )
        try:
            return json.loads(result.stdout)
        except ValueError as error:
            raise PublicationError(f"GitHub returned invalid JSON for {action}.") from error

    def collection(self, suffix):
        pages = self.request(suffix, paginated=True)
        if (
            not isinstance(pages, list)
            or not pages
            or any(not isinstance(page, list) for page in pages)
            or any(not isinstance(record, dict) for page in pages for record in page)
        ):
            raise PublicationError(f"GitHub returned incomplete pages for {self.url}{suffix}.")
        return [record for page in pages for record in page]

    def check_repository(self):
        repo = self.request()
        if (
            not isinstance(repo, dict)
            or not isinstance(repo.get("full_name"), str)
            or repo["full_name"].lower() != self.repository.lower()
            or repo.get("has_issues") is not True
        ):
            raise PublicationError(f"Verify GitHub Issues are enabled for the approved target {self.url}.")

    def issue(self, number, record=None):
        issue_url = f"{self.url}/issues/{number}"
        if record is None:
            record = self.request(f"/issues/{number}")
        if (
            not isinstance(record, dict)
            or "pull_request" in record
            or not positive_integer(record.get("id"))
            or not positive_integer(record.get("number"))
            or record["number"] != number
            or not isinstance(record.get("html_url"), str)
            or record["html_url"].lower() != issue_url.lower()
        ):
            raise PublicationError(f"GitHub did not return the expected issue at {issue_url}.")
        return record

    def read(self, number):
        issue = self.issue(number)
        comments = self.collection(f"/issues/{number}/comments")
        ids = {comment.get("id") for comment in comments if positive_integer(comment.get("id"))}
        if len(ids) != len(comments) or len(comments) != issue.get("comments"):
            raise PublicationError(f"GitHub returned incomplete comments for {issue['html_url']}. Retry the read.")
        for comment in comments:
            expected = f"{issue['html_url']}#issuecomment-{comment['id']}"
            if not isinstance(comment.get("html_url"), str) or comment["html_url"].lower() != expected.lower():
                raise PublicationError(f"GitHub returned a comment from a different issue for {issue['html_url']}.")
        return {
            "repository": self.repository,
            "login": self.operation.login,
            "issue": {
                key: issue.get(key)
                for key in ("number", "html_url", "title", "body", "labels")
            },
            "comments": [
                {**{key: comment.get(key) for key in ("html_url", "body")}, "author": self.author(comment)}
                for comment in comments
            ],
        }

    @staticmethod
    def author(record):
        user = record.get("user")
        return user.get("login") if isinstance(user, dict) else None

    def publish(self, draft, ready_label, *, remember=False):
        self.check_repository()
        if ready_label:
            label = self.request("/labels/" + quote(ready_label, safe=""))
            if not isinstance(label, dict) or label.get("name") != ready_label:
                raise PublicationError(f"Check the project's mapped ready label in {self.url}.")
        existing_numbers = {blocker for ticket in draft.issues for blocker in ticket.blockers
                            if positive_integer(blocker)}
        if draft.parent is not None:
            existing_numbers.add(draft.parent)
        existing = {number: self.issue(number) for number in sorted(existing_numbers)}
        parent_endpoint = None
        if draft.parent is not None and draft.relationships == "native":
            parent_endpoint = f"/issues/{draft.parent}/sub_issues"
            self.collection(parent_endpoint)
        if remember:
            self.operation.remember()

        published = {}
        confirmed_urls = []
        children = []
        pending_labels = []
        try:
            for entry in draft.issues:
                affected = f"draft entry {entry.key}"
                phase = "issue creation"
                blockers = [existing[ref] if positive_integer(ref) else published[ref] for ref in entry.blockers]
                body = entry.body
                if draft.relationships == "text":
                    body = text_relationship_header(draft.parent, [blocker["number"] for blocker in blockers]) + body
                payload = {"title": entry.title, "body": body}
                native_relationships = draft.relationships == "native" and (draft.parent is not None or bool(blockers))
                if ready_label and not native_relationships:
                    payload["labels"] = [ready_label]
                created = self.request("/issues", payload=payload)
                number = created.get("number") if isinstance(created, dict) else None
                if not positive_integer(number):
                    raise PublicationError("GitHub did not confirm the new issue number.")
                expected_url = f"{self.url}/issues/{number}"
                created_url = created.get("html_url")
                if isinstance(created_url, str) and created_url.lower() == expected_url.lower():
                    confirmed_urls.append(created_url)
                    affected += f" ({created_url})"
                issue = self.issue(number, created)
                author = self.author(issue)
                published[entry.key] = {
                    "key": entry.key, "id": issue["id"], "number": number, "url": issue["html_url"],
                    "author": author, "parent": draft.parent,
                    "blocked_by": [blocker["number"] for blocker in blockers],
                }
                if not isinstance(author, str) or author.lower() != self.operation.login.lower():
                    raise PublicationError(f"GitHub returned an unexpected author for {issue['html_url']}.")
                if ready_label and not native_relationships:
                    self.verify_ready_label(issue.get("labels"), ready_label, issue)
                if native_relationships:
                    phase = "relationship attachment"
                    self.add_relationships(parent_endpoint, issue, blockers)
                    if blockers:
                        phase = "blocker verification"
                        actual = self.relationship_ids(f"/issues/{number}/dependencies/blocked_by")
                        if any(blocker["id"] not in actual for blocker in blockers):
                            raise PublicationError(f"GitHub did not confirm all approved blockers for {issue['html_url']}.")
                    if parent_endpoint:
                        children.append(issue)
                    if ready_label:
                        pending_labels.append((entry.key, issue))

            if children:
                phase = f"parent #{draft.parent} verification"
                affected = "child issues " + ", ".join(issue["html_url"] for issue in children)
                actual = self.relationship_ids(parent_endpoint)
                missing = [issue["html_url"] for issue in children if issue["id"] not in actual]
                if missing:
                    raise PublicationError(f"GitHub did not confirm parent #{draft.parent} for {', '.join(missing)}.")

            for key, issue in pending_labels:
                phase = "ready label application"
                affected = f"draft entry {key} ({issue['html_url']})"
                labels = self.request(f"/issues/{issue['number']}/labels", payload={"labels": [ready_label]})
                self.verify_ready_label(labels, ready_label, issue)
        except (PublicationError, github_connection.ConnectionError) as error:
            detail = f" Confirmed new issues: {' '.join(confirmed_urls)}." if confirmed_urls else ""
            recovery = "Reconcile these URLs and check the tracker" if confirmed_urls else "Check the tracker"
            raise PublicationError(
                f"{error} Publication stopped at {affected} during {phase}.{detail} "
                f"{recovery} for any writes from this attempt before retrying."
            ) from error
        return {
            "repository": self.repository,
            "login": self.operation.login,
            "connection": self.operation.reference,
            "issues": list(published.values()),
        }

    @staticmethod
    def verify_ready_label(labels, ready_label, issue):
        if not isinstance(labels, list) or not any(
            isinstance(label, dict) and label.get("name") == ready_label for label in labels
        ):
            raise PublicationError(f"GitHub did not confirm the mapped ready label for {issue['html_url']}.")

    def relationship_ids(self, suffix):
        return {record["id"] for record in self.collection(suffix) if positive_integer(record.get("id"))}

    def add_relationships(self, parent_endpoint, issue, blockers):
        if parent_endpoint:
            self.request(parent_endpoint, payload={"sub_issue_id": issue["id"]})
        if blockers:
            suffix = f"/issues/{issue['number']}/dependencies/blocked_by"
            for blocker in blockers:
                self.request(suffix, payload={"issue_id": blocker["id"]})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    read = commands.add_parser("read", help="Read a planning issue and all comments")
    read.add_argument("--issue", type=int, required=True)
    prepare = commands.add_parser("prepare", help="Review the effective publication and its approval digest")
    publish = commands.add_parser("publish", help="Publish an approved spec or ticket draft")
    publish.add_argument("--approval", metavar="SHA256", help="reviewed digest from prepare")
    publish.add_argument("--approved", action="store_true", help=argparse.SUPPRESS)
    for command in (prepare, publish):
        command.add_argument("--draft", type=Path, required=True)
        command.add_argument("--expected-login", required=command is publish,
                             help="GitHub login approved for these writes")
        labels = command.add_mutually_exclusive_group()
        labels.add_argument("--ready-label", default="ready-for-agent")
        labels.add_argument("--no-ready-label", action="store_const", const=None, dest="ready_label")
    for command in (read, prepare, publish):
        command.add_argument("--repo", required=True, metavar="OWNER/REPO")
        github_connection.add_selection_arguments(command)
    args = parser.parse_args()
    try:
        publishing = args.command == "publish"
        reading = args.command == "read"
        if reading and not positive_integer(args.issue):
            raise PublicationError("Supply a positive issue number in the target repository.")
        if publishing and (args.approved or not re.fullmatch(r"[0-9a-f]{64}", args.approval or "")):
            raise PublicationError("Run prepare and pass the owner-approved digest with --approval SHA256.")
        draft = None if reading else load_draft(args.draft)
        connection = github_connection.resolve(
            args.repo, args.connection, ignore_environment=args.ignore_environment,
        )
        if not reading:
            if args.expected_login is not None and connection.login.lower() != args.expected_login.lower():
                connection.require_credential_free(args.expected_login)
                raise PublicationError(
                    f"The selected GitHub account is {connection.login}. Approval names {args.expected_login} "
                    f"for {connection.repository}. Select the approved account or get a new approval."
                )
            ready_label = args.ready_label or None
            proposal = prepare_publication(connection, draft, ready_label)
            if not publishing:
                print(json.dumps(proposal, indent=2))
                return 0
            if not hmac.compare_digest(args.approval, proposal["approval_sha256"]):
                raise PublicationError("The publication changed since approval. Run prepare and get a new approval.")
        if args.remember_connection:
            connection.require_rememberable()
        print(f"GitHub {connection.repository} as {connection.login} ({connection.reference}).",
              file=sys.stderr, flush=True)
        tracker = Tracker(connection)
        if publishing:
            result = tracker.publish(draft, ready_label, remember=args.remember_connection)
        else:
            result = tracker.read(args.issue)
            if args.remember_connection:
                connection.remember()
    except (PublicationError, github_connection.ConnectionError) as error:
        parser.exit(2, f"{error}\n")
    print(json.dumps(result))
    return 0


if __name__ == "__main__":
    sys.exit(main())
