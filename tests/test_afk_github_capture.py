import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "skills/software-os/scripts"))
from afk_github import GitHubImportError, MAX_CAPTURE_PASSES, capture


REPO = "acme/equipment"
REPO_URL = f"https://github.com/{REPO}"
API = f"repos/{REPO}"
UPDATED = "2026-08-02T01:00:00Z"
FAKE_GH = """
import json
import os
from pathlib import Path
import sys

directory = Path(os.environ["AFK_GH_RECORDINGS"])
log = directory / "calls.jsonl"
calls = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
args = sys.argv[1:]
with log.open("a") as stream:
    print(json.dumps(args), file=stream)
if os.environ.get("GH_PROMPT_DISABLED") != "1":
    sys.exit("gh prompts must be disabled")
if os.environ.get("GH_TOKEN") != "fixture-capture-token-4f92":
    sys.exit("missing expected operation credential")
if args[5] == "user":
    print(json.dumps({"login": "equipment-reader"}))
    sys.exit(0)
options = json.loads((directory / "responses.json").read_text()).get(args[5], [])
visit = sum(previous[5] == args[5] for previous in calls)
if not options:
    sys.exit(f"unrecorded API request: {args}")
response = options[min(visit, len(options) - 1)]
if "stderr" in response:
    sys.exit(response["stderr"])
print(json.dumps(response["body"]))
"""


def issue(number, **fields):
    return {
        "id": number + 1000,
        "number": number,
        "html_url": f"{REPO_URL}/issues/{number}",
        "title": f"Issue {number}",
        "body": "Preserve this exact body.\n",
        "labels": [{"name": "ready-for-agent"}],
        "state": "open",
        "state_reason": None,
        "updated_at": UPDATED,
        "comments": 0,
        "user": {"id": 9, "login": "reporter"},
        "author_association": "CONTRIBUTOR",
        **fields,
    }


def comment(number, identifier, body):
    return {
        "id": identifier,
        "html_url": f"{REPO_URL}/issues/{number}#issuecomment-{identifier}",
        "body": body,
        "updated_at": UPDATED,
        "user": {"id": 10, "login": "maintainer"},
        "author_association": "MEMBER",
    }


class GitHubCaptureTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.directory = Path(directory.name)
        fake = self.directory / "gh"
        fake.write_text(f"#!{sys.executable}\n{FAKE_GH}")
        fake.chmod(0o755)
        environment = patch.dict(os.environ, {
            "PATH": str(self.directory), "AFK_GH_RECORDINGS": str(self.directory),
            "HOME": str(self.directory), "XDG_CONFIG_HOME": str(self.directory),
            "GH_TOKEN": "fixture-capture-token-4f92",
        })
        environment.start()
        self.addCleanup(environment.stop)
        os.environ.pop("GITHUB_TOKEN", None)
        self.responses = {}
        self.record("", {"id": 123, "full_name": REPO, "html_url": REPO_URL})
        self.record_issue(57)

    def record(self, endpoint, *bodies):
        self.responses[f"{API}{endpoint}"] = [{"body": body} for body in bodies]

    def error(self, endpoint, stderr):
        self.responses[f"{API}{endpoint}"] = [{"stderr": stderr}]

    def record_issue(self, number, **fields):
        self.record(f"/issues/{number}", issue(number, **fields))
        self.record(f"/issues/{number}/comments", [[]])
        self.record(f"/issues/{number}/dependencies/blocked_by", [[]])

    def capture(self, number=57, *args, **kwargs):
        self.directory.joinpath("responses.json").write_text(json.dumps(self.responses))
        return capture(f"{REPO_URL}/issues/{number}", *args, **kwargs)

    def calls(self):
        log = self.directory / "calls.jsonl"
        requests = [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []
        return [request for request in requests if request[5:6] != ["user"]]

    def test_standalone_reads_only_the_explicit_repo_and_paginates(self):
        self.record_issue(57, comments=2)
        page_one = comment(57, 910, "Discussion")
        page_two = comment(57, 911, "## Agent Brief\n")
        self.record("/issues/57/comments", [[page_one], [page_two]], [[page_two], [page_one]])
        captured = self.capture()
        self.assertEqual(captured["repository"], {"id": 123, "full_name": REPO, "url": REPO_URL})
        self.assertIsNone(captured["spec"])
        ticket, = captured["tickets"]
        self.assertEqual(ticket["id"], 1057)
        self.assertEqual(ticket["body"], "Preserve this exact body.\n")
        self.assertEqual(ticket["labels"], ["ready-for-agent"])
        self.assertEqual(ticket["updated_at"], UPDATED)
        self.assertEqual(ticket["author"], {"id": 9, "login": "reporter"})
        self.assertEqual(ticket["comments"][1], {
            "id": 911, "url": page_two["html_url"], "body": page_two["body"], "updated_at": UPDATED,
            "author": {"id": 10, "login": "maintainer"}, "author_association": "MEMBER",
        })
        commands = [
            ["api", "--hostname", "github.com", "--method", "GET", API + suffix, *pagination]
            for suffix, pagination in (
                ("", []), ("/issues/57", []),
                ("/issues/57/comments", ["--paginate", "--slurp"]),
                ("/issues/57/dependencies/blocked_by", ["--paginate", "--slurp"]),
            )
        ]
        self.assertEqual(self.calls(), commands * 2)

    def test_spec_captures_selected_children_and_out_of_scope_blocker(self):
        self.record_issue(42, sub_issues_summary={"total": 3})
        self.record_issue(43, issue_dependencies_summary={"total_blocked_by": 1})
        self.record_issue(45)
        self.record_issue(12, state="closed", state_reason="completed")
        self.record("/issues/42/sub_issues", [[issue(99), issue(45)], [issue(43)]])
        self.record("/issues/43/dependencies/blocked_by", [[issue(12)]])
        captured = self.capture(42, [45, 43])
        self.assertEqual(captured["spec"]["number"], 42)
        self.assertEqual([child["number"] for child in captured["native_children"]], [43, 45])
        self.assertEqual([ticket["number"] for ticket in captured["tickets"]], [43, 45])
        self.assertEqual(captured["native_blockers"][43][0]["number"], 12)
        self.assertEqual(captured["blockers"][12]["state_reason"], "completed")
        self.assertNotIn(f"{API}/issues/99", [command[5] for command in self.calls()])

    def test_explicit_text_backed_capture_skips_native_endpoints(self):
        self.record_issue(42)
        self.record_issue(12, state="closed", state_reason="completed")
        captured = self.capture(42, [57], text_backed=True, text_blockers=lambda ticket: [12])
        self.assertIsNone(captured["native_children"])
        self.assertIsNone(captured["native_blockers"])
        self.assertEqual(captured["blockers"][12]["number"], 12)
        self.assertFalse(any(
            "/dependencies/" in command[5] or command[5].endswith("/sub_issues")
            for command in self.calls()
        ))

    def test_rejects_pull_requests_and_non_github_issue_urls(self):
        with self.assertRaisesRegex(GitHubImportError, "Pull requests cannot be imported"):
            capture(f"{REPO_URL}/pull/57")
        with self.assertRaisesRegex(GitHubImportError, "Use a full"):
            capture("https://github.com.invalid/acme/equipment/issues/57")
        self.assertEqual(self.calls(), [])
        self.record_issue(57, pull_request={}, html_url=f"{REPO_URL}/pull/57")
        with self.assertRaisesRegex(GitHubImportError, "Pull requests cannot be imported"):
            self.capture()

    def test_cross_repository_blocker_is_rejected_without_reading_it(self):
        url = "https://github.com/acme/other/issues/3"
        self.record("/issues/57/dependencies/blocked_by", [[issue(3, html_url=url)]])
        with self.assertRaisesRegex(GitHubImportError, f"Cross-repository blocker.*{url}"):
            self.capture()
        self.assertTrue(all(command[5].startswith(API) for command in self.calls()))

    def test_missing_cli_gives_setup_guidance(self):
        self.directory.joinpath("gh").unlink()
        with self.assertRaisesRegex(GitHubImportError, "gh.*missing.*gh --version"):
            self.capture()

    def test_expired_connection_during_capture_gives_setup_guidance(self):
        self.error("", "gh: To get started, run gh auth login")
        with self.assertRaisesRegex(GitHubImportError, "equipment-reader.*Reconnect the chosen"):
            self.capture()

    def test_denied_blocker_read_reports_the_url(self):
        self.record("/issues/57/dependencies/blocked_by", [[issue(12)]])
        self.error("/issues/12", "gh: Not Found (HTTP 404)")
        with self.assertRaisesRegex(GitHubImportError, f"denied.*{REPO_URL}/issues/12.*read access"):
            self.capture()

    def test_rate_limit_is_identified(self):
        self.error("/issues/57", "gh: API rate limit exceeded (HTTP 403)")
        with self.assertRaisesRegex(GitHubImportError, "rate limit.*issues/57"):
            self.capture()

    def test_rejects_malformed_or_incomplete_pages(self):
        self.record_issue(57, comments=2)
        self.record("/issues/57/comments", [[comment(57, 910, "Only one page")]])
        with self.assertRaisesRegex(GitHubImportError, "incomplete comment pages.*issues/57"):
            self.capture()
        self.record("/issues/57/comments", [comment(57, 910, "Missing page wrapper")])
        with self.assertRaisesRegex(GitHubImportError, "Incomplete GitHub pages.*issues/57"):
            self.capture()

    def test_reports_incomplete_native_relationship_pages(self):
        self.record_issue(57, issue_dependencies_summary={"total_blocked_by": 2})
        self.record("/issues/57/dependencies/blocked_by", [[issue(12)]])
        with self.assertRaisesRegex(GitHubImportError, "incomplete blocker pages.*issues/57"):
            self.capture()

    def test_retries_and_reports_source_changing_after_maximum_passes(self):
        self.record("/issues/57", *(issue(57, body=f"Revision {i}") for i in range(MAX_CAPTURE_PASSES)))
        with self.assertRaisesRegex(GitHubImportError, f"input changed.*{REPO_URL}/issues/57"):
            self.capture()
        self.assertEqual(sum(command[5] == f"{API}/issues/57" for command in self.calls()), MAX_CAPTURE_PASSES)

    def test_retries_changed_comment_and_accepts_stable_reread(self):
        self.record_issue(57, comments=1)
        self.record("/issues/57/comments", [[comment(57, 910, "Draft")]], [[comment(57, 910, "Final")]])
        result = self.capture()
        self.assertEqual(result["tickets"][0]["comments"][0]["body"], "Final")
        self.assertEqual(sum(command[5].endswith("/comments") for command in self.calls()), 3)

    def test_retries_changed_native_relationship_even_when_issue_is_unchanged(self):
        self.record_issue(12, state="closed", state_reason="completed")
        self.record("/issues/57/dependencies/blocked_by", [[]], [[issue(12)]])
        result = self.capture()
        self.assertEqual(result["native_blockers"][57][0]["number"], 12)
        self.assertEqual(sum(command[5].endswith("/blocked_by") for command in self.calls()), 3)


if __name__ == "__main__":
    unittest.main()
