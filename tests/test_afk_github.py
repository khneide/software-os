import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
FIXTURES = ROOT / "tests/fixtures/afk_github"
RECORDING = FIXTURES / "github_responses.json"
REPO = "acme/equipment"
ENDPOINT = f"repos/{REPO}"
URL = f"https://github.com/{REPO}/issues"


class InstalledGithubReaderTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.checkout = self.root / "fork"
        self.checkout.mkdir()
        self.git("init", "-q")
        self.git("remote", "add", "origin", "https://github.com/developer/equipment.git")
        self.git("remote", "add", "upstream", "https://github.com/unrelated/equipment.git")
        home = self.root / "home"
        home.mkdir()
        self.env = {**os.environ, "HOME": str(home), "CODEX_HOME": str(home / ".codex")}
        installed = subprocess.run(
            [sys.executable, ROOT / "scripts/install_codex.py"],
            cwd=self.checkout, env=self.env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(installed.returncode, 0, installed.stderr)
        self.reader = self.checkout / ".agents/skills/software-os/scripts/afk_github.py"
        self.assertTrue(self.reader.is_file())
        self.assertFalse(self.reader.is_symlink())
        mock_bin = self.root / "bin"
        mock_bin.mkdir()
        self.gh = mock_bin / "gh"
        shutil.copyfile(FIXTURES / "fake_gh.py", self.gh)
        self.gh.chmod(0o755)
        self.log = self.root / "gh.log"
        self.replies = json.loads(RECORDING.read_text(encoding="utf-8"))
        self.env.update({
            "PATH": os.pathsep.join([str(mock_bin), os.environ.get("PATH", os.defpath)]),
            "GH_HOST": "unrelated.example.invalid",
            "AFK_TEST_GH_LOG": str(self.log),
            "AFK_TEST_GH_RESPONSES": str(RECORDING),
        })
        self.before = self.repo_state()

    def git(self, *arguments):
        return subprocess.check_output(["git", "-C", self.checkout, *arguments], text=True)

    def repo_state(self):
        return (self.git("status", "--porcelain=v1", "--untracked-files=all"),
                self.git("for-each-ref"), self.git("symbolic-ref", "HEAD"), self.git("remote", "-v"))

    def invoke(self, *arguments, overrides=None, error=None):
        self.log.write_text("", encoding="utf-8")
        process = subprocess.run(
            [sys.executable, "-B", self.reader, "--checkout", self.checkout, *arguments],
            cwd=self.root, env={**self.env, "AFK_TEST_GH_OVERRIDES": json.dumps(overrides or {})},
            capture_output=True, text=True, timeout=30,
        )
        self.requests = [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(self.requests, process.stderr)
        for request in self.requests:
            self.assertEqual(request[:5], ["api", "--hostname", "github.com", "--method", "GET"])
            self.assertTrue(request[5] == ENDPOINT or request[5].startswith(ENDPOINT + "/"), request)
        self.assertEqual(self.repo_state(), self.before)
        if error:
            self.assertNotEqual(process.returncode, 0, process.stdout)
            self.assertEqual(process.stdout, "")
            self.assertNotIn("Traceback", process.stderr)
            for expected in error:
                self.assertIn(expected.casefold(), process.stderr.casefold())
            self.assertFalse((self.checkout / ".scratch/afk-imports").exists())
            return None
        self.assertEqual(process.returncode, 0, process.stderr)
        return json.loads(process.stdout)

    def test_standalone_ticket_needs_no_parent_or_type_label(self):
        result = self.invoke("--issue", f"{URL}/57")
        self.assertEqual(result["checkout"], str(self.checkout))
        self.assertEqual(result["repository"]["id"], 701)
        self.assertEqual(result["repository"]["full_name"], REPO)
        self.assertIsNone(result["spec"])
        ticket, = result["tickets"]
        self.assertEqual(ticket["id"], 9057)
        self.assertEqual(ticket["acceptance"]["criteria"], [
            "Exclude loans due today.", "Keep the existing output format.",
        ])
        self.assertEqual(ticket["acceptance"]["url"], f"{URL}/57")
        self.assertIsNone(ticket["membership"])
        self.assertEqual(ticket["blocker_numbers"], [])
        self.assertEqual({request[5] for request in self.requests}, {
            ENDPOINT, f"{ENDPOINT}/issues/57", f"{ENDPOINT}/issues/57/comments",
            f"{ENDPOINT}/issues/57/dependencies/blocked_by",
        })

    def test_prose_ticket_uses_verbatim_criteria(self):
        source = f"{URL}/58"
        criterion = "Print the missing database path and exit with status 2."
        self.invoke("--issue", source, error=[source, "criteria"])
        result = self.invoke("--issue", source, "--criterion", f"58:{criterion}")
        ticket, = result["tickets"]
        self.assertEqual(ticket["acceptance"]["source"], "prose")
        self.assertEqual(ticket["acceptance"]["url"], source)
        self.assertEqual(ticket["acceptance"]["criteria"], [criterion])
        self.invoke("--issue", source, "--criterion", "58:Show an error.", error=[source, "verbatim"])

    def test_spec_selects_published_tickets_and_reads_the_brief_on_page_two(self):
        result = self.invoke("--spec", f"{URL}/42", "--ticket", "45", "--ticket", "44", "--ticket", "43")
        self.assertEqual(result["spec"]["id"], 9042)
        published, triaged, documentation = result["tickets"]
        self.assertEqual([ticket["number"] for ticket in result["tickets"]], [43, 44, 45])
        self.assertEqual([ticket["blocker_numbers"] for ticket in result["tickets"]], [[], [43], []])
        self.assertEqual(published["acceptance"]["criteria"], [
            "Print the count and exit successfully.",
            "An empty database prints zero.",
        ])
        self.assertEqual(documentation["acceptance"]["criteria"], [
            "Link the database location page from the main documentation.",
        ])
        self.assertEqual(triaged["acceptance"]["source"], "brief")
        self.assertEqual(triaged["acceptance"]["url"], f"{URL}/44#issuecomment-3102")
        self.assertEqual(triaged["acceptance"]["criteria"], [
            "Count loans with due dates strictly earlier than the supplied date.",
        ])
        self.assertIn("earlier\n  than the supplied date", triaged["acceptance"]["body"])
        self.assertEqual([(comment["id"], comment["author"]["login"]) for comment in triaged["comments"]], [
            (3101, "equipment-user"), (3102, "equipment-maintainer"),
        ])
        issue_44_comments = [request for request in self.requests if request[5].endswith("/44/comments")]
        self.assertGreaterEqual(len(issue_44_comments), 2)
        self.assertTrue(all(request[6:] == ["--paginate", "--slurp"] for request in issue_44_comments))
        self.assertFalse(any("/issues/46" in request[5] for request in self.requests))

    def test_pull_request_cannot_be_imported_as_an_issue(self):
        self.invoke("--issue", f"{URL}/60", error=["pull request", "60"])

    def test_denied_issue_read_names_the_requested_issue(self):
        endpoint = f"{ENDPOINT}/issues/57"
        self.invoke("--issue", f"{URL}/57", overrides={endpoint: [
            {"error": "gh: Resource not accessible by integration (HTTP 403)"},
        ]}, error=[f"{URL}/57", "access"])

    def test_changing_ticket_reports_its_url_and_terminates(self):
        endpoint = f"{ENDPOINT}/issues/57"
        original = self.replies[endpoint]
        changed = {**original, "body": original["body"].replace("today", "tomorrow")}
        self.invoke("--issue", f"{URL}/57", overrides={endpoint: [
            {"body": original}, {"body": changed},
        ]}, error=[f"{URL}/57", "chang"])
        issue_reads = [request for request in self.requests if request[5] == endpoint]
        self.assertGreaterEqual(len(issue_reads), 2)
        self.assertLessEqual(len(issue_reads), 4)

    def test_competing_briefs_require_an_exact_comment_url(self):
        endpoint = f"{ENDPOINT}/issues/44/comments"
        _, second = self.replies[endpoint]
        first_brief = {**second[0], "id": 3101, "html_url": f"{URL}/44#issuecomment-3101"}
        overrides = {endpoint: [{"body": [[first_brief], second]}]}
        arguments = ("--spec", f"{URL}/42", "--ticket", "43", "--ticket", "44")
        self.invoke(*arguments, overrides=overrides, error=[
            "brief", f"{URL}/44#issuecomment-3101", f"{URL}/44#issuecomment-3102",
        ])
        choice = f"{URL}/44#issuecomment-3102"
        selected = self.invoke(*arguments, "--brief-url", choice, overrides=overrides)
        _, ticket = selected["tickets"]
        self.assertEqual(ticket["acceptance"]["url"], choice)


if __name__ == "__main__":
    unittest.main()
