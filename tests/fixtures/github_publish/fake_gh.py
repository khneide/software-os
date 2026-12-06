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

if verb == "GET":
    if not suffix:
        finish({"full_name": repo, "html_url": base_url, "has_issues": True})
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
        finish([[issue for issue in issues.values() if issue["id"] in linked]])
    if suffix[2:] == ["dependencies", "blocked_by"]:
        linked = tracker["blockers"].get(suffix[1], [])
        finish([[issue for issue in issues.values() if issue["id"] in linked]])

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
        "user": {"login": actor},
        "comments": 0,
    }
    issues[str(number)] = record
elif suffix[2:] == ["sub_issues"]:
    tracker["parents"].setdefault(suffix[1], []).append(payload["sub_issue_id"])
    record = {}
elif suffix[2:] == ["dependencies", "blocked_by"]:
    if tracker.get("deny_blocker"):
        deny(403)
    tracker["blockers"].setdefault(suffix[1], []).append(payload["issue_id"])
    record = {}
else:
    raise AssertionError(endpoint)

path.write_text(json.dumps(state))
finish(record)
