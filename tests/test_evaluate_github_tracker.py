"""Exercise the Slice 4 evidence commands using the installed GitHub reader."""

import json
import subprocess
import sys
import unittest

from test_afk_github import ENDPOINT, InstalledGithubFixture, ROOT, URL


class GitHubTrackerEvidenceTests(InstalledGithubFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.log.write_text("", encoding="utf-8")
        self.recording = self.root / "responses.json"
        self.env.update(AFK_TEST_GH_RESPONSES=str(self.recording), AFK_TEST_GH_OVERRIDES="{}")
        self.before_dir = self.root / "before"
        self.after_dir = self.root / "after"
        self.diff = self.root / "tracker.diff"
        self.skill = self.reader.parents[1]

    def evidence(self, command, *args, rc=0):
        self.recording.write_text(json.dumps(self.replies), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, ROOT / "scripts/evaluate_github_tracker.py", command, *args],
            cwd=self.root, env=self.env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode, rc, result.stderr)
        self.assertEqual(self.repo_state(), self.before)
        return result

    def recapture(self, *args):
        self.evidence("recapture", "--skill-dir", self.skill, "--before", self.before_dir,
                      "--output", self.after_dir, *args)

    def check_diff(self, *extra_args, rc=0):
        self.evidence("compare", "--before", self.before_dir, "--after", self.after_dir,
                      "--diff", self.diff, *extra_args, rc=rc)
        return self.diff.read_text(encoding="utf-8")

    def tracker(self, directory):
        return json.loads((directory / "tracker.json").read_text(encoding="utf-8"))

    def test_native_capture_retains_pages_and_compares_records_in_id_order(self):
        self.evidence("capture", "--skill-dir", self.skill, "--output", self.before_dir,
                      "--spec", f"{URL}/42", "--ticket", "45", "--ticket", "43", "--ticket", "44")
        tracker = self.tracker(self.before_dir)
        self.assertEqual(tracker["repository"]["id"], 701)
        self.assertEqual([issue["issue"]["id"] for issue in tracker["issues"]], [9042, 9043, 9044, 9045])
        self.assertEqual([child["id"] for child in tracker["children"]], [9043, 9044, 9045, 9046])
        self.assertEqual([comment["id"] for comment in tracker["issues"][2]["comments"]], [3101, 3102])
        self.assertEqual([blocker["id"] for blocker in tracker["issues"][2]["blocked_by"]], [9043])
        comments = f"{ENDPOINT}/issues/44/comments"
        children = f"{ENDPOINT}/issues/42/sub_issues"
        raw = json.loads((self.before_dir / "responses.json").read_text(encoding="utf-8"))
        self.assertEqual(raw[comments], self.replies[comments])
        self.assertEqual(raw[children], self.replies[children])
        self.replies[comments].reverse()
        self.replies[children].reverse()
        self.recapture()
        self.assertEqual(self.check_diff(), "")

    def test_rotating_repository_clone_token_is_never_retained(self):
        self.env["AFK_TEST_GH_OVERRIDES"] = json.dumps({ENDPOINT: [
            {"body": {**self.replies[ENDPOINT], "temp_clone_token": token}}
            for token in ("first-test-secret", "second-test-secret")
        ]})
        self.evidence("capture", "--skill-dir", self.skill, "--output", self.before_dir,
                      "--issue", f"{URL}/57")
        self.recapture()
        self.assertEqual(self.check_diff(), "")
        for directory in (self.before_dir, self.after_dir):
            for path in directory.iterdir():
                self.assertNotIn("test-secret", path.read_text(encoding="utf-8"))

    def test_recapture_keeps_prerequisites_and_reports_edits(self):
        issue = self.issue(43)
        issue.update(state="closed", state_reason="completed", comments=1)
        comment = dict(self.replies[f"{ENDPOINT}/issues/44/comments"][0][0])
        comment.update(html_url=f"{URL}/43#issuecomment-3101", body="Original prerequisite note")
        self.replies[f"{ENDPOINT}/issues/43/comments"] = [[comment]]
        self.evidence("capture", "--skill-dir", self.skill, "--output", self.before_dir,
                      "--spec", f"{URL}/42", "--ticket", "44")
        self.assertEqual(self.tracker(self.before_dir)["prerequisite_numbers"], [43])
        self.replies[f"{ENDPOINT}/issues/44/dependencies/blocked_by"] = [[]]
        comment["body"] = "Edited prerequisite note"
        self.recapture()
        after = self.tracker(self.after_dir)
        self.assertEqual(after["prerequisite_numbers"], [43])
        self.assertEqual(after["issues"][1]["comments"][0]["body"], comment["body"])
        self.assertEqual(after["issues"][2]["blocked_by"], [])
        diff = self.check_diff(rc=1)
        self.assertIn('"body": "Original prerequisite note"', diff)
        self.assertIn('"body": "Edited prerequisite note"', diff)

    def test_text_capture_preserves_bodies_without_native_api_requests(self):
        issue = self.issue(57)
        issue["body"] = "Blocked by: #58\n\n" + issue["body"]
        self.evidence("capture", "--skill-dir", self.skill, "--output", self.before_dir,
                      "--issue", f"{URL}/57", "--text-backed")
        tracker = self.tracker(self.before_dir)
        self.assertEqual(tracker["prerequisite_numbers"], [58])
        self.assertEqual(tracker["issues"][0]["issue"]["body"], issue["body"])
        self.recapture()
        self.assertEqual(self.check_diff(), "")
        calls = [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]
        self.assertFalse(any("/dependencies/" in call[5] or call[5].endswith("/sub_issues") for call in calls
                             if call[0] == "api"))

    def test_logs_actual_importer_requests(self):
        request_log = self.root / "import-requests.jsonl"
        result = self.evidence("import", "--skill-dir", self.skill, "--log", request_log, "--",
                               "--checkout", self.checkout, "--issue", f"{URL}/57")
        self.assertEqual(json.loads(result.stdout)["source"]["tickets"][0]["id"], 9057)
        calls = [json.loads(line) for line in request_log.read_text(encoding="utf-8").splitlines()]
        actual = [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]
        self.assertEqual(calls, actual[3:])
        self.assertEqual([call[:2] for call in actual[:3]], [["auth", "status"], ["auth", "token"],
                                                           ["api", "--hostname"]])
        self.assertEqual(actual[2][-1], "user")
        self.assertEqual(len(calls), 8)
        for call in calls:
            self.assertEqual(call[:5], ["api", "--hostname", "github.com", "--method", "GET"])
            self.assertTrue(call[5] == ENDPOINT or call[5].startswith(ENDPOINT + "/"))

    def test_capture_and_import_use_the_same_explicit_connection_without_leaking_it(self):
        identity_log = self.root / "identity.jsonl"
        request_log = self.root / "import-requests.jsonl"
        token = "fixture-pat-personal-readonly-464b"
        self.env.update(GITHUB_TOKEN=token, AFK_TEST_GH_LOGINS="equipment-reader,personal-reader",
                        AFK_TEST_GH_IDENTITY_LOG=str(identity_log))
        selection = ("--connection", "cli:personal-reader", "--ignore-environment")
        capture = self.evidence("capture", "--skill-dir", self.skill, "--output", self.before_dir,
                                "--issue", f"{URL}/57", *selection)
        self.assertIn(f"personal-reader (cli:personal-reader) for {ENDPOINT.removeprefix('repos/')}", capture.stderr)
        imported = self.evidence("import", "--skill-dir", self.skill, "--log", request_log, "--",
                                 "--checkout", self.checkout, "--issue", f"{URL}/57", *selection)
        self.recapture(*selection)
        self.assertEqual(self.check_diff("--import-log", request_log), "")
        calls = [json.loads(line) for line in identity_log.read_text(encoding="utf-8").splitlines()]
        self.assertTrue(calls)
        self.assertEqual({call["credential"] for call in calls}, {"cli:personal-reader"})
        self.assertNotIn(token, capture.stdout + capture.stderr + imported.stdout + imported.stderr)
        for path in [request_log, *self.before_dir.iterdir(), *self.after_dir.iterdir()]:
            self.assertNotIn(token, path.read_text(encoding="utf-8"))

    def test_compares_capture_coverage_for_logged_requests(self):
        self.evidence("capture", "--skill-dir", self.skill, "--output", self.before_dir,
                      "--issue", f"{URL}/57")
        request_log = self.root / "import-requests.jsonl"
        self.evidence("import", "--skill-dir", self.skill, "--log", request_log, "--",
                      "--checkout", self.checkout, "--issue", f"{URL}/57")
        self.recapture()
        self.assertEqual(self.check_diff("--import-log", request_log), "")

        endpoint = f"{ENDPOINT}/issues/57/comments"
        responses_path = self.after_dir / "responses.json"
        responses = json.loads(responses_path.read_text(encoding="utf-8"))
        del responses[endpoint]
        responses_path.write_text(json.dumps(responses), encoding="utf-8")
        self.diff.unlink()
        result = self.evidence("compare", "--before", self.before_dir, "--after", self.after_dir,
                               "--diff", self.diff, "--import-log", request_log, rc=2)
        self.assertIn(f"Missing after response for import GET: {endpoint}", result.stderr)

        request_log.write_text(json.dumps(["api", "--hostname", "github.com", "--method", "POST", endpoint]),
                               encoding="utf-8")
        self.diff.unlink()
        result = self.evidence("compare", "--before", self.before_dir, "--after", self.after_dir,
                               "--diff", self.diff, "--import-log", request_log, rc=2)
        self.assertIn("outside the allowed tracker GET requests", result.stderr)
