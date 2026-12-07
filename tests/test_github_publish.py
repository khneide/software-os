"""Exercise authorized publication from a copied Software OS installation."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from installation_fixtures import project_installation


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
        self.preferences = state_home / "software-os"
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
            SOFTWARE_OS_GITHUB_CONFIG_DIR=str(self.preferences),
            PATH=str(binary) + os.pathsep + os.environ.get("PATH", os.defpath),
            GH_HOST="unrelated.example.invalid", GH_ENTERPRISE_TOKEN="fake-irrelevant-enterprise-secret",
            PUBLISH_TEST_STATE=str(self.state), PUBLISH_TEST_LOG=str(self.log),
            PUBLISH_TEST_DRAFT=str(self.draft),
        )
        for command in (["git", "init", "-q"],
                        ["git", "remote", "add", "origin", "https://github.com/unrelated/equipment.git"],
                        [sys.executable, ROOT / "scripts/install_codex.py"]):
            result = subprocess.run(command, cwd=checkout, env=self.env, capture_output=True, text=True, timeout=30)
            self.assertEqual(result.returncode, 0, result.stderr)
        self.publisher = project_installation(checkout).skill_dir / "scripts/github_publish.py"
        self.assertFalse(self.publisher.is_symlink())
        self.checkout = checkout

    def records(self):
        return json.loads(self.state.read_text())

    def configure_tracker(self, repo=WORK_REPO, **settings):
        self.initial["repos"][repo].update(settings)
        self.state.write_text(json.dumps(self.initial))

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

    def prepare(self, *arguments, repo=WORK_REPO, selection="cli:company", credential=None):
        result = self.invoke("prepare", "--repo", repo, "--draft", self.draft,
                             "--connection", selection, *arguments, credential=credential)
        return json.loads(result.stdout)

    def publish(self, *arguments, repo=WORK_REPO, login="company", selection="cli:company",
                approval=None, credential=None, rc=0):
        if approval is None:
            approval = self.prepare(*arguments, repo=repo, selection=selection, credential=credential)["approval_sha256"]
        return self.invoke(
            "publish", "--repo", repo, "--expected-login", login, "--draft", self.draft,
            "--approval", approval, "--connection", selection, *arguments, credential=credential, rc=rc,
        )

    def test_authorized_spec_uses_named_cli_account_and_explicit_repository(self):
        self.assertEqual(self.gh_active(), "personal")
        proposal = self.prepare("--ready-label", MAPPED_READY, "--remember-connection", repo=WORK_REPO.upper())
        self.assertEqual(proposal["publication"], {
            "schema_version": 1, "repository": WORK_REPO, "login": "company", "connection": "cli:company",
            "ready_label": MAPPED_READY, "kind": "spec", "parent": None, "relationships": "native",
            "issues": [{"key": "spec", "title": "A spec", "body": "The approved spec.",
                        "blocked_by": [], "text_header": ""}],
        })
        self.assertRegex(proposal["approval_sha256"], r"^[0-9a-f]{64}$")
        self.assertNotIn(str(self.draft), json.dumps(proposal))
        self.assertEqual(self.requests(), [["company", "CLI", "GET", "user"]])
        self.assertFalse(self.preferences.exists())
        self.assertEqual(self.records(), self.initial)

        outcome = self.publish("--ready-label", MAPPED_READY, "--remember-connection", repo=WORK_REPO,
                               approval=proposal["approval_sha256"])
        receipt = json.loads(outcome.stdout)
        self.assertEqual(receipt["login"], "company")
        self.assertIn(f"{WORK_REPO} as company (cli:company)", outcome.stderr)
        new_issue, = receipt["issues"]
        self.assertEqual(new_issue["author"], "company")
        self.assertEqual(new_issue["url"], f"https://github.com/{WORK_REPO}/issues/44")
        records = self.records()["repos"]
        self.assertEqual(records[WORK_REPO]["issues"]["44"]["labels"], [{"name": MAPPED_READY}])
        self.assertEqual(records[WORK_REPO]["issues"]["44"]["body"], "The approved spec.")
        self.assertEqual(records[PERSONAL_REPO], self.initial["repos"][PERSONAL_REPO])
        preferences = json.loads((self.preferences / "github-connections.json").read_text())
        self.assertEqual(preferences["repositories"][f"github.com/{WORK_REPO}"],
                         {"reference": "cli:company", "login": "company", "method": "cli"})
        self.assertEqual(self.gh_active(), "personal")
        requests = self.requests()
        self.assertEqual(requests[:2], [["company", "CLI", "GET", "user"]] * 2)
        self.assertTrue(all(row[:2] == ["company", "CLI"] for row in requests))
        self.assertTrue(all(row[3].startswith(f"repos/{WORK_REPO}") for row in requests[2:]))

    def test_authorized_native_tickets_use_pat_for_labels_parent_and_blockers(self):
        self.configure_tracker(PERSONAL_REPO, parents={"42": [10043]}, page_size=1, concurrent_label="triage")
        self.draft.write_text(json.dumps({
            "parent": 42, "tickets": [ticket("second", ["first", 43]), ticket("first")],
        }))
        settings = {"repo": PERSONAL_REPO, "selection": "env:GH_TOKEN", "credential": WRITE_TOKEN}
        proposal = self.prepare("--ready-label", MAPPED_READY, **settings)
        self.assertEqual(proposal["publication"]["connection"], "env:GH_TOKEN")
        self.assertEqual(proposal["publication"]["login"], "personal")
        self.assertEqual([entry["key"] for entry in proposal["publication"]["issues"]], ["first", "second"])
        self.assertEqual(proposal["publication"]["issues"][1]["blocked_by"], ["first", 43])
        outcome = self.publish("--ready-label", MAPPED_READY, login="personal",
                               approval=proposal["approval_sha256"], **settings)
        receipt = json.loads(outcome.stdout)
        self.assertEqual([(issue["key"], issue["author"]) for issue in receipt["issues"]],
                         [("first", "personal"), ("second", "personal")])
        self.assertEqual([issue["blocked_by"] for issue in receipt["issues"]], [[], [44, 43]])
        records = self.records()["repos"]
        tracker = records[PERSONAL_REPO]
        self.assertEqual(tracker["parents"], {"42": [10043, 10044, 10045]})
        self.assertEqual(tracker["blockers"], {"45": [10044, 10043]})
        self.assertEqual(tracker["issues"]["42"], self.initial["repos"][PERSONAL_REPO]["issues"]["42"])
        for number in ("44", "45"):
            self.assertEqual(tracker["issues"][number]["labels"], [{"name": "triage"}, {"name": MAPPED_READY}])
        self.assertEqual(records[WORK_REPO], self.initial["repos"][WORK_REPO])
        requests = self.requests()
        self.assertEqual(requests[:2], [["personal", "PAT-write", "GET", "user"]] * 2)
        self.assertTrue(all(row[:2] == ["personal", "PAT-write"] for row in requests))
        self.assertTrue(all(row[3].startswith(f"repos/{PERSONAL_REPO}") for row in requests[2:]))
        routes = [(verb, endpoint.removeprefix(f"repos/{PERSONAL_REPO}"))
                  for _, _, verb, endpoint in requests if endpoint.startswith(f"repos/{PERSONAL_REPO}/issues")]
        self.assertEqual(routes, [
            ("GET", "/issues/42"),
            ("GET", "/issues/43"),
            ("GET", "/issues/42/sub_issues"),
            ("POST", "/issues"),
            ("POST", "/issues/42/sub_issues"),
            ("POST", "/issues"),
            ("POST", "/issues/42/sub_issues"),
            ("POST", "/issues/45/dependencies/blocked_by"),
            ("POST", "/issues/45/dependencies/blocked_by"),
            ("GET", "/issues/45/dependencies/blocked_by"),
            ("GET", "/issues/42/sub_issues"),
            ("POST", "/issues/44/labels"),
            ("POST", "/issues/45/labels"),
        ])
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
        issue = {**ticket("next", ["first", 43]), "title": "Café inventory", "body": "\r\nExact body\n "}
        payload = {"parent": 42, "relationships": "text", "tickets": [issue, ticket("first")]}
        self.draft.write_text(json.dumps(payload))
        proposal = self.prepare("--no-ready-label")
        publication = proposal["publication"]
        self.assertIsNone(publication["ready_label"])
        self.assertEqual(publication["issues"][1], {
            **issue, "text_header": "Part of #42\nBlocked by: #<draft:first>, #43\n\n",
        })
        self.draft.write_text(json.dumps(payload, indent=2, sort_keys=True, ensure_ascii=False), encoding="utf-8")
        self.publish("--no-ready-label", approval=proposal["approval_sha256"])
        tracker = self.records()["repos"][WORK_REPO]
        created = tracker["issues"]["45"]
        self.assertEqual(created["title"], issue["title"])
        self.assertEqual(created["body"], "Part of #42\nBlocked by: #44, #43\n\n" + issue["body"])
        self.assertEqual(created["labels"], [])
        self.assertEqual(tracker["parents"], {})
        self.assertEqual(tracker["blockers"], {})
        self.assertFalse(any("sub_issues" in row[3] or "blocked_by" in row[3] for row in self.requests()))
        self.publish("--ready-label", MAPPED_READY)
        self.assertEqual(self.records()["repos"][WORK_REPO]["issues"]["47"]["labels"], [{"name": MAPPED_READY}])
        self.assertEqual([row[3] for row in self.requests() if row[2] == "POST"], [f"repos/{WORK_REPO}/issues"] * 4)

    def test_native_label_opt_out_still_attaches_and_verifies_links(self):
        self.draft.write_text(json.dumps({"parent": 42, "tickets": [ticket("next", [43])]}))
        self.publish("--no-ready-label")
        tracker = self.records()["repos"][WORK_REPO]
        self.assertEqual(tracker["issues"]["44"]["labels"], [])
        self.assertEqual(tracker["parents"], {"42": [10044]})
        self.assertEqual(tracker["blockers"], {"44": [10043]})
        self.assertFalse(any(row[3].endswith("/labels") for row in self.requests()))

    def test_missing_approval_wrong_account_and_invalid_graph_stop_before_repo_requests(self):
        arguments = ("publish", "--repo", WORK_REPO, "--expected-login", "company", "--draft", self.draft,
                     "--connection", "cli:company", "--remember-connection")
        for extra in ((), ("--approved",), ("--approval", "invalid")):
            with self.subTest(arguments=extra):
                no_approval = self.invoke(*arguments, *extra, rc=2)
                self.assertIn("Run prepare", no_approval.stderr)
                self.assertIn("--approval SHA256", no_approval.stderr)
        self.assertEqual(self.requests(), [])

        approval = self.prepare()["approval_sha256"]
        wrong_login = self.publish(login="personal", approval=approval, rc=2)
        self.assertIn("Approval names personal", wrong_login.stderr)
        self.draft.write_text(json.dumps({"tickets": [ticket("one", ["two"]), ticket("two", ["one"])]}))
        invalid = self.publish(approval=approval, rc=2)
        self.assertIn("cycle", invalid.stderr)
        self.assertEqual(self.requests(), [["company", "CLI", "GET", "user"]] * 2)
        self.assertFalse(self.preferences.exists())
        self.assertEqual(self.records(), self.initial)

    def test_approval_binds_every_publication_setting_before_tracker_or_preference_writes(self):
        issue = ticket("next", [43])
        payload = {"parent": 42, "relationships": "native", "tickets": [issue]}
        self.draft.write_text(json.dumps(payload))
        approval = self.prepare()["approval_sha256"]
        for field, changed_draft, options, settings in (
            ("body whitespace", {"tickets": [{**issue, "body": issue["body"] + "\n"}]}, (), {}),
            ("blocker", {"tickets": [{**issue, "blocked_by": []}]}, (), {}),
            ("title", {"tickets": [{**issue, "title": "Another title"}]}, (), {}),
            ("parent", {"parent": 43}, (), {}),
            ("repository", {}, (), {"repo": PERSONAL_REPO}),
            ("connection", {}, (), {"selection": "env:GH_TOKEN", "credential": READ_ONLY_TOKEN}),
            ("mode", {"relationships": "text"}, (), {}),
            ("label", {}, ("--ready-label", MAPPED_READY), {}),
            ("label opt-out", {}, ("--no-ready-label",), {}),
        ):
            with self.subTest(field=field):
                self.draft.write_text(json.dumps({**payload, **changed_draft}))
                failure = self.publish("--remember-connection", *options, approval=approval, rc=2, **settings)
                self.assertIn("publication changed since approval", failure.stderr)

        self.draft.write_text(json.dumps(payload))
        proposal = self.prepare(selection="env:GH_TOKEN", credential=READ_ONLY_TOKEN)
        changed_login = self.publish("--remember-connection", login="personal", selection="env:GH_TOKEN",
                                     credential=WRITE_TOKEN, approval=proposal["approval_sha256"], rc=2)
        self.assertIn("publication changed since approval", changed_login.stderr)
        self.assertTrue(all(row[2:] == ["GET", "user"] for row in self.requests()))
        self.assertEqual(self.records(), self.initial)
        self.assertFalse(self.preferences.exists())

    def test_prepare_rejects_credentials_in_draft_without_printing_them(self):
        private_draft = self.root / "private.json"
        private_draft.write_text(json.dumps({"spec": {"title": "A spec", "body": CLI_SECRET}}))
        failure = self.invoke("prepare", "--repo", WORK_REPO, "--draft", private_draft,
                              "--connection", "cli:company", rc=2)
        self.assertIn("credential material", failure.stderr)
        self.assertEqual(failure.stdout, "")

    def test_publication_uses_approved_values_when_file_changes_during_preflight(self):
        replacement = {"spec": {"title": "Changed spec", "body": "Changed body."}}
        self.configure_tracker(draft_replacement=replacement)
        proposal = self.prepare()
        self.publish(approval=proposal["approval_sha256"])
        self.assertEqual(json.loads(self.draft.read_text()), replacement)
        created = self.records()["repos"][WORK_REPO]["issues"]["44"]
        approved = proposal["publication"]["issues"][0]
        self.assertEqual((created["title"], created["body"]), (approved["title"], approved["body"]))

    def test_partial_native_write_reports_confirmed_issues_and_stops_the_batch(self):
        self.draft.write_text(json.dumps({"tickets": [ticket("one"), ticket("two", ["one"]), ticket("three")]}))
        self.configure_tracker(deny_blocker=True)
        failure = self.publish(rc=2)
        self.assertIn("stopped at draft entry two", failure.stderr)
        self.assertIn("during relationship attachment", failure.stderr)
        self.assertIn(f"https://github.com/{WORK_REPO}/issues/44", failure.stderr)
        self.assertIn(f"https://github.com/{WORK_REPO}/issues/45", failure.stderr)
        self.assertIn("before retrying", failure.stderr)
        tracker = self.records()["repos"][WORK_REPO]
        self.assertEqual(set(tracker["issues"]), {"42", "43", "44", "45"})
        self.assertEqual(tracker["issues"]["44"]["labels"], [{"name": "ready-for-agent"}])
        self.assertEqual(tracker["issues"]["45"]["labels"], [])
        self.assertEqual(tracker["blockers"], {})
        import_attempt = subprocess.run(
            [sys.executable, "-B", self.publisher.with_name("afk_github.py"), "--checkout", self.checkout,
             "--issue", tracker["issues"]["45"]["html_url"], "--connection", "cli:company"],
            cwd=self.checkout, env=self.env, capture_output=True, text=True, timeout=20,
        )
        self.assertEqual(import_attempt.returncode, 1, import_attempt.stderr)
        self.assertIn("must be open and labeled 'ready-for-agent'", import_attempt.stderr)

    def test_refused_native_parent_leaves_child_unlabeled(self):
        self.draft.write_text(json.dumps({"parent": 42, "tickets": [ticket("first"), ticket("second")]}))
        self.configure_tracker(deny_parent=True)
        failure = self.publish(rc=2)
        self.assertIn("during relationship attachment", failure.stderr)
        self.assertIn(f"Confirmed new issues: https://github.com/{WORK_REPO}/issues/44", failure.stderr)
        tracker = self.records()["repos"][WORK_REPO]
        self.assertEqual(set(tracker["issues"]), {"42", "43", "44"})
        self.assertEqual(tracker["issues"]["44"]["labels"], [])
        self.assertEqual(tracker["parents"], {})

    def test_incomplete_parent_verification_leaves_all_children_unlabeled(self):
        self.draft.write_text(json.dumps({"parent": 42, "tickets": [ticket("first"), ticket("second")]}))
        self.configure_tracker(omit_children=[10045], page_size=1)
        failure = self.publish(rc=2)
        self.assertIn("during parent #42 verification", failure.stderr)
        self.assertIn(f"did not confirm parent #42 for https://github.com/{WORK_REPO}/issues/45", failure.stderr)
        tracker = self.records()["repos"][WORK_REPO]
        self.assertEqual(tracker["parents"], {"42": [10044, 10045]})
        self.assertEqual([tracker["issues"][number]["labels"] for number in ("44", "45")], [[], []])
        self.assertFalse(any(row[2] == "POST" and row[3].endswith("/labels") for row in self.requests()))

    def test_partial_ready_label_failure_leaves_verified_graph_for_reconciliation(self):
        self.draft.write_text(json.dumps({"parent": 42, "tickets": [ticket(key) for key in ("one", "two", "three")]}))
        self.configure_tracker(deny_label_on=45)
        failure = self.publish(rc=2)
        self.assertIn("during ready label application", failure.stderr)
        self.assertIn(f"stopped at draft entry two (https://github.com/{WORK_REPO}/issues/45)", failure.stderr)
        self.assertIn("Reconcile these URLs", failure.stderr)
        tracker = self.records()["repos"][WORK_REPO]
        self.assertEqual(tracker["parents"], {"42": [10044, 10045, 10046]})
        self.assertEqual(tracker["issues"]["44"]["labels"], [{"name": "ready-for-agent"}])
        self.assertEqual([tracker["issues"][number]["labels"] for number in ("45", "46")], [[], []])
        self.assertEqual([row[3] for row in self.requests() if row[2] == "POST" and row[3].endswith("/labels")],
                         [f"repos/{WORK_REPO}/issues/{number}/labels" for number in (44, 45)])
