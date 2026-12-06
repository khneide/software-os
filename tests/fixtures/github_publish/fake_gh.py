#!/usr/bin/env python3
"""Stateful GitHub publication double. Request logs omit credential values."""

import json
import os
from pathlib import Path
import sys
from urllib.parse import unquote


TOKENS = {
    "fake-company-cli-secret": ("company", "CLI"),
    "fake-personal-cli-secret": ("personal", "CLI"),
    "fake-personal-write-secret": ("personal", "PAT-write"),
    "fake-company-read-secret": ("company", "PAT-read"),
}
path = Path(os.environ["PUBLISH_TEST_STATE"])
state = json.loads(path.read_text())
args = sys.argv[1:]


def finish(value):
    print(json.dumps(value))
    sys.exit(0)


def deny(status):
    # A subprocess diagnostic must never be copied into the user-facing error.
    print(f"gh: request refused (HTTP {status}) {os.getenv('GH_TOKEN', '')}", file=sys.stderr)
    sys.exit(1)


token = os.getenv("GH_TOKEN")
if args[:2] == ["auth", "token"]:
    assert args[2:4] == ["--hostname", "github.com"]
    assert not any(os.getenv(key) for key in ("GH_TOKEN", "GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN"))
    login = args[5] if args[4:] else state["active"]
    print(f"fake-{login}-cli-secret")
    sys.exit(0)
if args[:2] == ["auth", "status"]:
    finish({"hosts": {"github.com": [
        {"state": "success", "host": "github.com", "login": login, "active": login == state["active"]}
        for login in ("company", "personal")
    ]}})
if args[:2] == ["auth", "switch"]:
    state["active"] = args[-1]
    path.write_text(json.dumps(state))
    sys.exit(0)

assert args[:4] == ["api", "--hostname", "github.com", "--method"], args
assert token in TOKENS
assert not any(os.getenv(key) for key in ("GITHUB_TOKEN", "GH_ENTERPRISE_TOKEN", "GITHUB_ENTERPRISE_TOKEN"))
actor, method = TOKENS[token]
verb, endpoint, *options = args[4:]
log_path = Path(os.environ["PUBLISH_TEST_LOG"])
with log_path.open("a") as log:
    log.write(json.dumps([actor, method, verb, endpoint]) + "\n")
if endpoint == "user":
    finish({"login": actor})

route = endpoint.split("/")
repo = "/".join(route[1:3])
assert route[0] == "repos" and repo in state["repos"], endpoint
tracker = state["repos"][repo]
suffix = route[3:]
base_url = f"https://github.com/{repo}"
issues = tracker["issues"]


def linked_pages(ids):
    records = [issue for issue in issues.values() if issue["id"] in ids]
    size = tracker.get("page_size", len(records) or 1)
    return [records[offset:offset + size] for offset in range(0, len(records), size)] or [[]]


if verb == "GET":
    if not suffix:
        if "draft_replacement" in tracker:
            Path(os.environ["PUBLISH_TEST_DRAFT"]).write_text(json.dumps(tracker["draft_replacement"]))
        finish({"id": 1, "full_name": repo, "html_url": base_url, "has_issues": True})
    if suffix[0] == "labels":
        label = unquote(suffix[1])
        if label not in tracker["labels"]:
            deny(404)
        finish({"name": label})
    assert suffix[0] == "issues", endpoint
    issue = issues.get(suffix[1])
    if issue is None:
        deny(404)
    if len(suffix) == 2:
        finish(issue)
    assert options == ["--paginate", "--slurp"], options
    if suffix[2:] == ["comments"]:
        finish(tracker["comments"].get(suffix[1], [[]]))
    if suffix[2:] == ["sub_issues"]:
        linked = tracker["parents"].get(suffix[1], [])
        finish(linked_pages(set(linked) - set(tracker.get("omit_children", []))))
    if suffix[2:] == ["dependencies", "blocked_by"]:
        linked = tracker["blockers"].get(suffix[1], [])
        finish(linked_pages(linked))

assert verb == "POST" and options == ["--input", "-"], args
if method == "PAT-read":
    deny(403)
payload = json.load(sys.stdin)
assert suffix[0] == "issues"
if suffix == ["issues"]:
    number = max(map(int, issues), default=0) + 1
    record = {
        "number": number,
        "id": tracker["first_id"] + number,
        "html_url": f"{base_url}/issues/{number}",
        "title": payload["title"],
        "body": payload["body"],
        "labels": [{"name": label} for label in payload.get("labels", [])],
        "user": {"id": 1, "login": actor},
        "comments": 0,
        "state": "open",
        "updated_at": "2026-12-06T00:00:00Z",
    }
    issues[str(number)] = record
elif suffix[2:] == ["sub_issues"]:
    if tracker.get("deny_parent"):
        deny(403)
    tracker["parents"].setdefault(suffix[1], []).append(payload["sub_issue_id"])
    record = {}
elif suffix[2:] == ["dependencies", "blocked_by"]:
    if tracker.get("deny_blocker"):
        deny(403)
    tracker["blockers"].setdefault(suffix[1], []).append(payload["issue_id"])
    record = {}
elif suffix[2:] == ["labels"]:
    if tracker.get("deny_label_on") == int(suffix[1]):
        deny(403)
    record = issues[suffix[1]]["labels"]
    if tracker.get("concurrent_label"):
        record.append({"name": tracker["concurrent_label"]})
    for label in payload["labels"]:
        if {"name": label} not in record:
            record.append({"name": label})
else:
    raise AssertionError(endpoint)

path.write_text(json.dumps(state))
finish(record)
