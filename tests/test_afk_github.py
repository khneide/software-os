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
FIXTURES = ROOT / "tests/fixtures/afk_github"
RECORDING = FIXTURES / "github_responses.json"
REPO = "acme/equipment"
ENDPOINT = f"repos/{REPO}"
URL = f"https://github.com/{REPO}/issues"


class InstalledGithubFixture:
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.checkout = self.root / "fork"
        self.checkout.mkdir()
        self.seed_checkout()
        self.git("remote", "add", "origin", "https://github.com/developer/equipment.git")
        self.git("remote", "add", "upstream", "https://github.com/unrelated/equipment.git")
        home = self.root / "home"
        home.mkdir()
        self.env = {key: value for key, value in os.environ.items()
                    if not key.startswith(("GH_", "GITHUB_"))}
        self.env.update(HOME=str(home), CODEX_HOME=str(home / ".codex"),
                        XDG_CONFIG_HOME=str(home / ".config"))
        installed = subprocess.run(
            [sys.executable, ROOT / "scripts/install_codex.py"],
            cwd=self.checkout, env=self.env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(installed.returncode, 0, installed.stderr)
        self.reader = project_installation(self.checkout).skill_dir / "scripts/afk_github.py"
        self.assertTrue(self.reader.is_file())
        self.assertFalse(self.reader.is_symlink())
        mock_bin = self.root / "bin"
        mock_bin.mkdir()
        self.gh = mock_bin / "gh"
        shutil.copyfile(FIXTURES / "fake_gh.py", self.gh)
        self.gh.chmod(0o755)
        self.log = self.root / "gh.log"
        self.imports = self.checkout / ".scratch/afk-imports"
        self.replies = json.loads(RECORDING.read_text(encoding="utf-8"))
        self.env.update({
            "PATH": os.pathsep.join([str(mock_bin), os.environ.get("PATH", os.defpath)]),
            "GH_HOST": "unrelated.example.invalid",
            "AFK_TEST_GH_LOG": str(self.log),
            "AFK_TEST_GH_RESPONSES": str(RECORDING),
        })
        self.before = self.repo_state()

    def seed_checkout(self):
        self.git("init", "-q", "-b", "main")
        self.git("-c", "user.name=AFK fixture", "-c", "user.email=afk@example.invalid",
                 "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null",
                 "commit", "--allow-empty", "-qm", "Fixture base")

    def git(self, *arguments):
        return subprocess.check_output(["git", "-C", self.checkout, *arguments], text=True)

    def repo_state(self):
        return (self.git("status", "--porcelain=v1", "--untracked-files=all", "--", ".",
                         ":(exclude).scratch/afk-imports"), self.git("for-each-ref"),
                self.git("symbolic-ref", "HEAD"), self.git("remote", "-v"),
                self.git("worktree", "list", "--porcelain"))

    def invoke(self, *arguments, overrides=None, error=None):
        snapshots = self.snapshot_entries()
        self.log.write_text("", encoding="utf-8")
        process = subprocess.run(
            [sys.executable, "-B", self.reader, "--checkout", self.checkout, *arguments],
            cwd=self.root, env={**self.env, "AFK_TEST_GH_OVERRIDES": json.dumps(overrides or {})},
            capture_output=True, text=True, timeout=30,
        )
        self.gh_commands = [json.loads(line) for line in self.log.read_text(encoding="utf-8").splitlines()]
        self.requests = [request for request in self.gh_commands
                         if request[0] == "api" and request[5:6] != ["user"]]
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
            self.assertEqual(self.snapshot_entries(), snapshots)
            return None
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertTrue(self.requests, process.stderr)
        self.assertIn(f"GitHub account equipment-reader (cli:equipment-reader) for {REPO}", process.stderr)
        identity = ["api", "--hostname", "github.com", "--method", "GET", "user"]
        self.assertLess(self.gh_commands.index(identity), self.gh_commands.index(self.requests[0]))
        return json.loads(process.stdout)

    def run_setup_command(self, *arguments, env=None):
        return subprocess.run(arguments, cwd=self.checkout, env=env or self.env,
                              capture_output=True, text=True, timeout=30)

    def snapshot_entries(self):
        entries = {}
        for path in self.imports.rglob("*"):
            if path.is_symlink():
                saved = path.readlink()
            else:
                saved = None if path.is_dir() else path.read_bytes()
            entries[path.relative_to(self.imports)] = saved
        return entries

    def draft(self, imported):
        draft_path = self.root / "plan.json"
        run_directory = self.root / "run"
        draft_path.write_text(json.dumps({
            "checkout": imported["checkout"],
            "base_ref": "refs/heads/main",
            "base_sha": self.git("rev-parse", "HEAD").strip(),
            "spec": imported["spec"],
            "tickets": imported["tickets"],
            "checks": [[sys.executable, "-c", "pass"]],
            "integration_ref": "refs/heads/afk/integration",
            "ticket_ref_prefix": "refs/heads/afk/tickets",
            "run_dir": str(run_directory),
            "limits": {"attempts_per_ticket": 2, "runtime_seconds": 300},
            "model": "gpt-6.2-sol",
            "reasoning_effort": "medium",
        }), encoding="utf-8")
        prior_requests = self.log.read_bytes()
        process = subprocess.run(
            [sys.executable, "-B", self.reader.with_name("afk.py"), "prepare",
             "--checkout", self.checkout, "--plan", draft_path],
            cwd=self.root, env=self.env, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(process.returncode, 0, process.stderr)
        self.assertEqual(self.log.read_bytes(), prior_requests)
        self.assertEqual(self.repo_state(), self.before)
        self.assertFalse(run_directory.exists())
        prepared = json.loads(process.stdout)
        self.assertEqual(prepared["status"], "approval_required")
        return prepared["definition"]

    def issue(self, number):
        return self.replies[f"{ENDPOINT}/issues/{number}"]

    def blocker_response(self, number):
        issue = self.issue(number)
        return [{"body": [[{field: issue[field] for field in ("id", "number", "html_url")}]]}]


class InstalledGithubImportTests(InstalledGithubFixture, unittest.TestCase):
    def test_standalone_ticket_needs_no_parent_or_type_label(self):
        result = self.invoke("--issue", f"{URL}/57")
        self.assertEqual(result["checkout"], str(self.checkout))
        source = result["source"]
        self.assertEqual(source["repository"]["id"], 701)
        self.assertEqual(source["repository"]["full_name"], REPO)
        self.assertIsNone(source["spec"])
        ticket, = source["tickets"]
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
        spec = Path(result["spec"])
        self.assertRegex(result["spec"], r"^\.scratch/afk-imports/[0-9a-f]{64}/spec\.md$")
        self.assertEqual(result["tickets"], [(spec.parent / "issues/57-github-9057.md").as_posix()])
        definition = self.draft(result)
        self.assertIn(f"{URL}/57", definition["spec"]["markdown"])
        self.assertIn("The command currently includes loans due today.", definition["spec"]["markdown"])
        prepared, = definition["tickets"]
        self.assertEqual(prepared["depends_on"], [])
        self.assertEqual(prepared["acceptance"],
                         "- [ ] Exclude loans due today.\n- [ ] Keep the existing output format.")

    def test_prose_ticket_uses_verbatim_criteria(self):
        source = f"{URL}/58"
        criterion = "Print the missing database path and exit with status 2."
        self.invoke("--issue", source, error=[source, "criteria"])
        result = self.invoke("--issue", source, "--criterion", f"58:{criterion}")
        ticket, = result["source"]["tickets"]
        self.assertEqual(ticket["acceptance"]["source"], "prose")
        self.assertEqual(ticket["acceptance"]["url"], source)
        self.assertEqual(ticket["acceptance"]["criteria"], [criterion])
        alternate = self.invoke("--issue", source, "--criterion",
                                "58:Keep the existing exit codes for other errors.")
        self.assertNotEqual(alternate["spec"], result["spec"])
        self.invoke("--issue", source, "--criterion", "58:Show an error.", error=[source, "verbatim"])

    def test_distinct_prose_selections_with_identical_checkboxes_get_distinct_snapshots(self):
        wrapped = "Print the missing\n  database path."
        unwrapped = "Print the missing database path."
        issue = {**self.issue(58), "body": f"{wrapped}\n\n{unwrapped}"}
        overrides = {f"{ENDPOINT}/issues/58": [{"body": issue}]}
        imports = [self.invoke("--issue", f"{URL}/58", "--criterion", f"58:{choice}", overrides=overrides)
                   for choice in (wrapped, unwrapped)]
        self.assertNotEqual(imports[0]["spec"], imports[1]["spec"])
        for imported, choice in zip(imports, (wrapped, unwrapped)):
            with self.subTest(choice=choice):
                ticket, = self.draft(imported)["tickets"]
                self.assertEqual(ticket["acceptance"], f"- [ ] {unwrapped}")
                _, source = ticket["markdown"].split("### Metadata\n\n~~~json\n", maxsplit=1)
                metadata, _ = source.split("\n~~~\n", maxsplit=1)
                self.assertEqual(json.loads(metadata)["acceptance"]["criteria"], [choice])

    def test_spec_selects_published_tickets_and_reads_the_brief_on_page_two(self):
        result = self.invoke("--spec", f"{URL}/42", "--ticket", "45", "--ticket", "44", "--ticket", "43")
        source = result["source"]
        self.assertEqual(source["spec"]["id"], 9042)
        published, triaged, documentation = source["tickets"]
        self.assertEqual([ticket["number"] for ticket in source["tickets"]], [43, 44, 45])
        self.assertEqual([ticket["blocker_numbers"] for ticket in source["tickets"]], [[], [43], []])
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
        issue_44_comments = [request for request in self.requests if request[5].endswith("/44/comments")]
        self.assertGreaterEqual(len(issue_44_comments), 2)
        self.assertTrue(all(request[6:] == ["--paginate", "--slurp"] for request in issue_44_comments))
        self.assertFalse(any("/issues/46" in request[5] for request in self.requests))
        first, second, third = self.draft(result)["tickets"]
        self.assertEqual([ticket["depends_on"] for ticket in (first, second, third)], [[], [first["id"]], []])
        self.assertEqual(second["acceptance"],
                         "- [ ] Count loans with due dates strictly earlier than the supplied date.")
        self.assertRegex(second["markdown"], r"earlier\n[ >]*than the supplied date")
        for source_text in (f"{URL}/44#issuecomment-3102", "equipment-maintainer", "equipment-user", "#99"):
            self.assertIn(source_text, second["markdown"])

    def test_pull_request_cannot_be_imported_as_an_issue(self):
        self.invoke("--issue", f"{URL}/60", error=["pull request", "60"])

    def test_denied_issue_read_names_the_requested_issue(self):
        endpoint = f"{ENDPOINT}/issues/57"
        self.invoke("--issue", f"{URL}/57", overrides={endpoint: [
            {"error": "gh: Resource not accessible by integration (HTTP 403)"},
        ]}, error=[f"{URL}/57", "access"])

    def test_missing_cli_can_stop_or_retry_the_original_import_after_installation(self):
        # A private PATH containing the Git required by checkout validation, but no gh.
        (self.gh.parent / "git").symlink_to(shutil.which("git"))
        saved_cli = self.gh.rename(self.root / "saved-gh")
        arguments = ("--issue", f"{URL}/57")
        environment = {**self.env, "PATH": str(self.gh.parent)}
        self.assertNotEqual(self.run_setup_command("/bin/sh", "-c", "command -v gh", env=environment).returncode, 0)
        failed = self.run_setup_command(sys.executable, "-B", self.reader, "--checkout", self.checkout,
                                        *arguments, env=environment)
        self.assertEqual(failed.returncode, 1)
        self.assertIn("GitHub CLI (gh) is missing", failed.stderr)
        self.assertIn("gh --version", failed.stderr)
        # Declining installation leaves the checkout and snapshot directory unchanged.
        self.assertFalse(self.log.exists())
        self.assertFalse(self.imports.exists())
        self.assertEqual(self.repo_state(), self.before)

        # With installation approved, simulate the installer and verify the new executable.
        saved_cli.rename(self.gh)
        self.log.touch()
        self.assertEqual(self.run_setup_command("gh", "--version").returncode, 0)
        self.assertEqual(json.loads(self.log.read_text()), ["--version"])
        self.assertEqual(self.invoke(*arguments)["source"]["tickets"][0]["url"], f"{URL}/57")

    def test_sign_in_resumes_the_same_import_and_denied_access_stops_it(self):
        self.env["AFK_TEST_GH_AUTH_STATE"] = str(self.root / "gh-signed-in")
        arguments = ("--issue", f"{URL}/57")
        self.invoke(*arguments, error=[REPO, "gh auth login --hostname github.com"])
        self.assertEqual(self.requests, [])
        login = ("auth", "login", "--hostname", "github.com", "--web")
        self.assertEqual(self.run_setup_command("gh", *login).returncode, 0)
        self.assertEqual(json.loads(self.log.read_text().splitlines()[-1]), list(login))
        self.invoke(*arguments, overrides={f"{ENDPOINT}/issues/57": [
            {"error": "gh: Resource not accessible by integration (HTTP 403)"},
        ]}, error=[f"{URL}/57", "read access"])
        self.assertEqual(self.invoke(*arguments)["source"]["tickets"][0]["url"], f"{URL}/57")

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
        _, ticket = selected["source"]["tickets"]
        self.assertEqual(ticket["acceptance"]["url"], choice)

    def test_reordered_imports_reuse_bytes_and_an_edited_brief_gets_a_new_snapshot(self):
        base = ("--spec", f"{URL}/42")
        arguments = (*base, "--ticket", "43", "--ticket", "44")
        initial = self.invoke(*arguments)
        first_snapshot = self.checkout / initial["spec"]
        original_inode = first_snapshot.stat().st_ino
        original_entries = self.snapshot_entries()
        repeated = self.invoke(*base, "--ticket", "44", "--ticket", "43")
        self.assertEqual(repeated, initial)
        self.assertEqual(self.snapshot_entries(), original_entries)
        self.assertEqual(first_snapshot.stat().st_ino, original_inode)

        endpoint = f"{ENDPOINT}/issues/44/comments"
        first, (brief,) = self.replies[endpoint]
        edited = {**brief, "body": brief["body"].replace("Moving the database.", "Changing storage.")}
        changed = self.invoke(*arguments, overrides={endpoint: [{"body": [first, [edited]]}]})
        self.assertNotEqual(changed["spec"], initial["spec"])
        self.assertEqual(changed["source"]["tickets"], initial["source"]["tickets"])
        self.assertIn("Changing storage.", (self.checkout / changed["tickets"][1]).read_text(encoding="utf-8"))
        actual = self.snapshot_entries()
        self.assertEqual({path: actual[path] for path in original_entries}, original_entries)

    def test_literal_html_comment_marker_survives_prose_and_checklist_round_trips(self):
        criterion = "Print the literal `<!--marker-->` in the report."
        cases = (
            (criterion, ("--criterion", f"58:{criterion}")),
            (f"## Acceptance criteria\n\n- [ ] {criterion}", ()),
        )
        for body, options in cases:
            with self.subTest(body=body):
                issue = {**self.issue(58), "body": body}
                result = self.invoke("--issue", f"{URL}/58", *options,
                                     overrides={f"{ENDPOINT}/issues/58": [{"body": issue}]})
                ticket, = self.draft(result)["tickets"]
                self.assertEqual(ticket["acceptance"], f"- [ ] {criterion}")

    def test_numbered_blocker_never_matches_an_unrelated_issue_title(self):
        ticket = {**self.issue(45), "title": "#43"}
        result = self.invoke("--spec", f"{URL}/42", "--ticket", "43", "--ticket", "44", "--ticket", "45",
                             overrides={f"{ENDPOINT}/issues/45": [{"body": ticket}]})
        first, second, third = self.draft(result)["tickets"]
        self.assertEqual([ticket["depends_on"] for ticket in (first, second, third)], [[], [first["id"]], []])

    def test_explicit_text_backed_snapshot_uses_text_membership_and_blockers(self):
        original = self.issue(44)
        ticket = {**original, "body": f"Part of #42\nBlocked by: #43\n\n{original['body']}"}
        result = self.invoke("--text-backed", "--spec", f"{URL}/42", "--ticket", "43", "--ticket", "44",
                             overrides={f"{ENDPOINT}/issues/44": [{"body": ticket}]})
        self.assertFalse(any("/sub_issues" in request[5] or "/dependencies/" in request[5]
                             for request in self.requests))
        self.assertEqual([ticket["membership"]["source"] for ticket in result["source"]["tickets"]],
                         ["text", "text"])
        first, second = self.draft(result)["tickets"]
        self.assertEqual(second["depends_on"], [first["id"]])

    def test_missing_open_blocker_stops_both_routes_before_publication(self):
        self.invoke("--spec", f"{URL}/42", "--ticket", "44", error=[f"{URL}/43"])
        self.invoke("--issue", f"{URL}/57", error=[f"{URL}/43"],
                    overrides={f"{ENDPOINT}/issues/57/dependencies/blocked_by": self.blocker_response(43)})
        self.assertFalse(self.imports.exists())

    def test_completed_blocker_is_recorded_as_evidence_and_not_a_local_edge(self):
        closed = {**self.issue(43), "state": "closed", "state_reason": "completed"}
        arguments = ("--spec", f"{URL}/42", "--ticket", "44")
        result = self.invoke(*arguments, overrides={f"{ENDPOINT}/issues/43": [{"body": closed}]})
        summary = json.dumps(result["source"]["completed_blockers"])
        self.assertIn(f"{URL}/43", summary)
        self.assertIn("completed", summary)
        ticket, = self.draft(result)["tickets"]
        self.assertEqual(ticket["depends_on"], [])
        self.assertIn(f"{URL}/43", ticket["markdown"])
        self.assertIn("completed", ticket["markdown"])

    def test_unknown_and_incomplete_closure_reasons_stop_import(self):
        for reason in (None, "not_planned"):
            with self.subTest(reason=reason):
                blocker = {**self.issue(43), "state": "closed", "state_reason": reason}
                self.invoke("--spec", f"{URL}/42", "--ticket", "44", error=[f"{URL}/43", "closed"],
                            overrides={f"{ENDPOINT}/issues/43": [{"body": blocker}]})

    def test_conflicting_native_and_text_blockers_stop_import(self):
        original = self.issue(44)
        ticket = {**original, "body": f"Blocked by: #45\n\n{original['body']}"}
        self.invoke("--spec", f"{URL}/42", "--ticket", "43", "--ticket", "44", "--ticket", "45",
                    overrides={f"{ENDPOINT}/issues/44": [{"body": ticket}]},
                    error=[f"{URL}/44", "conflicting"])

    def test_dependency_cycle_and_self_dependency_stop_import(self):
        original = self.issue(43)
        ticket = {**original, "body": original["body"].replace("None (can start immediately).", "#44")}
        self.invoke("--spec", f"{URL}/42", "--ticket", "43", "--ticket", "44", error=["cycle"], overrides={
            f"{ENDPOINT}/issues/43": [{"body": ticket}],
            f"{ENDPOINT}/issues/43/dependencies/blocked_by": self.blocker_response(44),
        })
        self.invoke("--issue", f"{URL}/57", error=[f"{URL}/57", "itself"],
                    overrides={f"{ENDPOINT}/issues/57/dependencies/blocked_by": self.blocker_response(57)})

    def test_existing_snapshot_with_edited_or_symlinked_file_is_left_intact(self):
        arguments = ("--issue", f"{URL}/57")
        result = self.invoke(*arguments)
        spec = self.checkout / result["spec"]
        original = spec.read_bytes()
        spec.write_bytes(original + b"\nEdited after import.\n")
        self.invoke(*arguments, error=["snapshot"])

        external = self.root / "same-bytes.md"
        external.write_bytes(original)
        spec.unlink()
        spec.symlink_to(external)
        self.invoke(*arguments, error=["snapshot"])
        self.assertEqual(external.read_bytes(), original)

    def test_symlinked_import_directory_cannot_publish_outside_the_checkout(self):
        external = self.root / "outside"
        external.mkdir()
        self.imports.parent.mkdir()
        self.imports.symlink_to(external, target_is_directory=True)
        self.invoke("--issue", f"{URL}/57", error=["afk-imports"])
        self.assertEqual(list(external.iterdir()), [])

    def test_identical_concurrent_imports_publish_one_complete_snapshot(self):
        argv = [sys.executable, "-B", self.reader, "--checkout", self.checkout, "--issue", f"{URL}/57"]
        workers = []
        for index in range(2):
            log = self.root / f"concurrent-{index}.log"
            log.touch()
            workers.append(subprocess.Popen(
                argv, cwd=self.root, env={**self.env, "AFK_TEST_GH_LOG": str(log), "AFK_TEST_GH_OVERRIDES": "{}"},
                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
            ))
        results = []
        try:
            for worker in workers:
                stdout, stderr = worker.communicate(timeout=30)
                self.assertEqual(worker.returncode, 0, stderr)
                results.append(json.loads(stdout))
        finally:
            for worker in workers:
                if worker.poll() is None:
                    worker.kill()
                    worker.communicate()
        self.assertEqual(results[0], results[1])
        spec = self.checkout / results[0]["spec"]
        self.assertEqual(list(self.imports.iterdir()), [spec.parent])
        self.assertTrue(spec.is_file())
        self.assertTrue(all((self.checkout / ticket).is_file() for ticket in results[0]["tickets"]))
        self.assertEqual(self.repo_state(), self.before)


if __name__ == "__main__":
    unittest.main()
