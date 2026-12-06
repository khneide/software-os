"""Exercise authorized publication from a copied Software OS installation."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
WORK_REPO = "company/equipment"
PERSONAL_REPO = "personal/workshop"
MAPPED_READY = "approved / agent-ready"
CLI_SECRET = "fake-company-cli-secret"
READ_ONLY_TOKEN = "fake-company-read-secret"
WRITE_TOKEN = "fake-personal-write-secret"


def git_issue(repo, number, *, title="Equipment spec", count=0):
    return {
        "id": 10000 + number, "number": number, "title": title,
        "body": "A spec from the tracker.", "labels": [], "comments": count,
        "html_url": f"https://github.com/{repo}/issues/{number}", "user": {"login": "company"},
    }


def new_tracker(repo):
    issue = git_issue(repo, 42, count=2)
    comments = [
        {"id": number, "html_url": f"{issue['html_url']}#issuecomment-{number}",
         "body": f"Comment on page {number}", "user": {"login": "company"}}
        for number in (1, 2)
    ]
    return {
        "first_id": 10000, "labels": ["ready-for-agent", MAPPED_READY],
        "issues": {"42": issue, "43": git_issue(repo, 43, title="Existing blocker")},
        "parents": {}, "blockers": {}, "comments": {"42": [[comment] for comment in comments]},
    }


def ticket(key, blocked_by=()):
    return {
        "key": key, "title": f"Deliver {key}", "blocked_by": list(blocked_by),
        "body": "## Acceptance criteria\n\n- [ ] Check the public command's output.\n",
    }


class InstalledGitHubPublicationTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        checkout = self.root / "fork"
        checkout.mkdir()
        home = self.root / "home"
        home.mkdir()
        state_home = self.root / "state"
        self.log = self.root / "requests.jsonl"
        self.state = self.root / "github.json"
        self.initial = {"active": "personal", "repos": {
            repo: new_tracker(repo) for repo in (WORK_REPO, PERSONAL_REPO)
        }}
        self.state.write_text(json.dumps(self.initial))
        self.draft = self.root / "draft.json"
        self.draft.write_text(json.dumps({"spec": {"title": "A spec", "body": "The approved spec."}}))
        binary = self.root / "bin"
        binary.mkdir()
        shutil.copyfile(ROOT / "tests/fixtures/github_publish/fake_gh.py", binary / "gh")
        (binary / "gh").chmod(0o755)
        self.env = {key: value for key, value in os.environ.items() if not key.startswith(("GH_", "GITHUB_"))}
        self.env.update(
            HOME=str(home), CODEX_HOME=str(home / ".codex"), XDG_CONFIG_HOME=str(state_home),
            PATH=str(binary) + os.pathsep + os.environ.get("PATH", os.defpath),
            GH_HOST="unrelated.example.invalid", GH_ENTERPRISE_TOKEN="fake-irrelevant-enterprise-secret",
            PUBLISH_TEST_STATE=str(self.state), PUBLISH_TEST_LOG=str(self.log),
        )
        for command in (["git", "init", "-q"],
                        ["git", "remote", "add", "origin", "https://github.com/unrelated/equipment.git"],
                        [sys.executable, ROOT / "scripts/install_codex.py"]):
            result = subprocess.run(command, cwd=checkout, env=self.env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.publisher = checkout / ".agents/skills/software-os/scripts/github_publish.py"
        self.assertFalse(self.publisher.is_symlink())
        self.checkout = checkout

    def records(self):
        return json.loads(self.state.read_text())

    def requests(self):
        return [json.loads(line) for line in self.log.read_text().splitlines()] if self.log.exists() else []

    def gh_active(self):
        result = subprocess.run(
            ["gh", "auth", "status", "--hostname", "github.com", "--json", "hosts"],
            cwd=self.checkout, env=self.env, capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        accounts = json.loads(result.stdout)["hosts"]["github.com"]
        return next(account["login"] for account in accounts if account["active"])

    def invoke(self, *arguments, credential=None, rc=0):
        environment = {**self.env}
        if credential:
            environment["GH_TOKEN"] = credential
        process = subprocess.run(
            [sys.executable, "-B", self.publisher, *arguments], cwd=self.checkout, env=environment,
            capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(process.returncode, rc, process.stderr)
        self.assertNotIn("Traceback", process.stderr)
        retained = (process.stdout + process.stderr + self.state.read_text() + self.draft.read_text()
                    + (self.log.read_text() if self.log.exists() else ""))
        for value in (CLI_SECRET, READ_ONLY_TOKEN, WRITE_TOKEN, self.env["GH_ENTERPRISE_TOKEN"]):
            self.assertNotIn(value, retained)
        return process

    def publish(self, *arguments, repo=WORK_REPO, login="company", selection="cli:company", **kwargs):
        return self.invoke(
            "publish", "--repo", repo, "--expected-login", login, "--draft", self.draft,
            "--approved", "--connection", selection, *arguments, **kwargs,
        )

    def test_authorized_spec_uses_named_cli_account_and_explicit_repository(self):
        self.assertEqual(self.gh_active(), "personal")
        outcome = self.publish("--ready-label", MAPPED_READY, repo=WORK_REPO.upper())
        receipt = json.loads(outcome.stdout)
        self.assertEqual(receipt["login"], "company")
        self.assertIn(f"{WORK_REPO} as company (cli:company)", outcome.stderr)
        new_issue, = receipt["issues"]
        self.assertEqual(new_issue["author"], "company")
        self.assertEqual(new_issue["url"], f"https://github.com/{WORK_REPO}/issues/44")
        records = self.records()["repos"]
        self.assertEqual(records[WORK_REPO]["issues"]["44"]["labels"], [{"name": MAPPED_READY}])
        self.assertEqual(records[PERSONAL_REPO], self.initial["repos"][PERSONAL_REPO])
        self.assertEqual(self.gh_active(), "personal")
        requests = self.requests()
        self.assertEqual(requests[0], ["company", "CLI", "GET", "user"])
        self.assertTrue(all(row[:2] == ["company", "CLI"] for row in requests))
        self.assertTrue(all(row[3].startswith(f"repos/{WORK_REPO}") for row in requests[1:]))

    def test_authorized_native_tickets_use_pat_for_labels_parent_and_blockers(self):
        self.draft.write_text(json.dumps({
            "parent": 42, "tickets": [ticket("second", ["first", 43]), ticket("first")],
        }))
        outcome = self.publish(repo=PERSONAL_REPO, login="personal", selection="env:GH_TOKEN", credential=WRITE_TOKEN)
        receipt = json.loads(outcome.stdout)
        self.assertEqual([(issue["key"], issue["author"]) for issue in receipt["issues"]],
                         [("first", "personal"), ("second", "personal")])
        self.assertEqual([issue["blocked_by"] for issue in receipt["issues"]], [[], [44, 43]])
        records = self.records()["repos"]
        tracker = records[PERSONAL_REPO]
        self.assertEqual(tracker["parents"], {"42": [10044, 10045]})
        self.assertEqual(tracker["blockers"], {"45": [10044, 10043]})
        self.assertEqual(tracker["issues"]["42"], self.initial["repos"][PERSONAL_REPO]["issues"]["42"])
        self.assertEqual(tracker["issues"]["45"]["labels"], [{"name": "ready-for-agent"}])
        self.assertEqual(records[WORK_REPO], self.initial["repos"][WORK_REPO])
        requests = self.requests()
        self.assertEqual(requests[0], ["personal", "PAT-write", "GET", "user"])
        self.assertTrue(all(row[:2] == ["personal", "PAT-write"] for row in requests))
        self.assertTrue(all(row[3].startswith(f"repos/{PERSONAL_REPO}") for row in requests[1:]))
        self.assertEqual(self.gh_active(), "personal")

    def test_pat_reads_every_comment_page_and_is_denied_publication_without_fallback(self):
        result = self.invoke("read", "--repo", WORK_REPO, "--issue", "42", "--connection", "env:GH_TOKEN",
                             credential=READ_ONLY_TOKEN)
        self.assertEqual([comment["body"] for comment in json.loads(result.stdout)["comments"]],
                         ["Comment on page 1", "Comment on page 2"])
        denied = self.publish(selection="env:GH_TOKEN", credential=READ_ONLY_TOKEN, rc=2)
        self.assertIn("Issues write", denied.stderr)
        self.assertIn("(HTTP 403)", denied.stderr)
        self.assertIn(WORK_REPO, denied.stderr)
        self.assertEqual(self.records(), self.initial)
        self.assertEqual([row for row in self.requests() if row[2] == "POST"],
                         [["company", "PAT-read", "POST", f"repos/{WORK_REPO}/issues"]])
        self.assertTrue(all(row[:2] == ["company", "PAT-read"] for row in self.requests()))
        self.assertEqual(self.gh_active(), "personal")

    def test_text_relationships_keep_upstream_convention_and_mapped_label_opt_out(self):
        self.draft.write_text(json.dumps({"parent": 42, "relationships": "text", "tickets": [ticket("next", [43])]}))
        self.publish("--no-ready-label")
        tracker = self.records()["repos"][WORK_REPO]
        created = tracker["issues"]["44"]
        self.assertEqual(created["body"], "Part of #42\nBlocked by: #43\n\n" + ticket("next")["body"])
        self.assertEqual(created["labels"], [])
        self.assertEqual(tracker["parents"], {})
        self.assertEqual(tracker["blockers"], {})
        self.assertFalse(any("sub_issues" in row[3] or "blocked_by" in row[3] for row in self.requests()))

    def test_missing_approval_wrong_account_and_invalid_graph_stop_before_repo_requests(self):
        no_approval = self.invoke("publish", "--repo", WORK_REPO, "--expected-login", "company",
                                  "--draft", self.draft, "--connection", "cli:company", rc=2)
        self.assertIn("--approved", no_approval.stderr)
        wrong_login = self.publish(login="personal", rc=2)
        self.assertIn("Approval names personal", wrong_login.stderr)
        self.draft.write_text(json.dumps({"tickets": [ticket("one", ["two"]), ticket("two", ["one"])]}))
        invalid = self.publish(rc=2)
        self.assertIn("cycle", invalid.stderr)
        self.assertEqual(self.requests(), [["company", "CLI", "GET", "user"]])
        self.assertEqual(self.records(), self.initial)

    def test_partial_native_write_reports_confirmed_issues_and_stops_the_batch(self):
        self.draft.write_text(json.dumps({"tickets": [ticket("one"), ticket("two", ["one"]), ticket("three")]}))
        self.initial["repos"][WORK_REPO]["deny_blocker"] = True
        self.state.write_text(json.dumps(self.initial))
        failure = self.publish(rc=2)
        self.assertIn("stopped at draft entry two", failure.stderr)
        self.assertIn(f"https://github.com/{WORK_REPO}/issues/44", failure.stderr)
        self.assertIn(f"https://github.com/{WORK_REPO}/issues/45", failure.stderr)
        self.assertIn("before retrying", failure.stderr)
        self.assertEqual(set(self.records()["repos"][WORK_REPO]["issues"]), {"42", "43", "44", "45"})
