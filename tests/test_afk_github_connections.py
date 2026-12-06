"""Exercise credential selection through the copied GitHub AFK importer."""

import json
import errno
import os
import pty
import select
import signal
import subprocess
import sys
import time
import unittest

import test_afk_github as fixture


OTHER = "personal/equipment"
ACTIVE = "equipment-reader"
SECOND = "personal-reader"
CLI_TOKEN = "fixture-cli-equipment-reader-82d5"
WORK_PAT = "fixture-pat-equipment-readonly-f38f"
PERSONAL_PAT = "fixture-pat-personal-readonly-464b"
EXPIRED_TOKEN = "fixture-expired-token-131b"
SECRETS = (CLI_TOKEN, WORK_PAT, PERSONAL_PAT, EXPIRED_TOKEN)


class InstalledGithubConnectionTests(fixture.InstalledGithubFixture, unittest.TestCase):
    def setUp(self):
        super().setUp()
        # The same tracker's response format from an unrelated repo with distinct IDs.
        source = dict(self.replies)
        for key, value in self.replies.items():
            duplicate = json.loads(json.dumps(value).replace(fixture.REPO, OTHER))
            if key == fixture.ENDPOINT:
                duplicate["id"] += 100
            source[key.replace(fixture.REPO, OTHER)] = duplicate
        recordings = self.root / "two-trackers.json"
        recordings.write_text(json.dumps(source), encoding="utf-8")
        self.preferences = self.root / "home/.config/software-os/github-connections.json"
        self.env.update(AFK_TEST_GH_RESPONSES=str(recordings),
                        SOFTWARE_OS_GITHUB_CONFIG_DIR=str(self.preferences.parent))

    def invocation(self, *options, repo=fixture.REPO, checkout=None, stem="operation", feature=False, issue=57):
        argv = [sys.executable, "-B", self.reader, "--checkout", checkout or self.checkout]
        if feature:
            argv += ["--spec", f"https://github.com/{repo}/issues/42",
                     "--ticket", "43", "--ticket", "44", "--ticket", "45"]
        else:
            argv += ["--issue", f"https://github.com/{repo}/issues/{issue}"]
        env = {
            **self.env,
            "AFK_TEST_GH_LOG": str(self.root / f"{stem}.log"),
            "AFK_TEST_GH_IDENTITY_LOG": str(self.root / f"{stem}.requests"),
            "AFK_TEST_GH_OVERRIDES": "{}",
        }
        return [*argv, *options], env

    def import_issue(self, *options, repo=fixture.REPO, checkout=None, stem="operation", expected=None, overrides=None):
        argv, env = self.invocation(*options, repo=repo, checkout=checkout, stem=stem)
        env["AFK_TEST_GH_OVERRIDES"] = json.dumps(overrides or {})
        snapshots = self.snapshot_entries()
        result = subprocess.run(argv, cwd=self.root, env=env, capture_output=True, text=True, timeout=30)
        self.assertEqual(self.repo_state(), self.before)
        self.assert_no_secrets(result.stdout + result.stderr)
        if expected is not None:
            self.assertEqual(result.returncode, 1, result.stderr)
            self.assertEqual(result.stdout, "")
            self.assertEqual(self.snapshot_entries(), snapshots)
            for text in expected:
                self.assertIn(text, result.stderr)
            return result
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def records(self, stem, suffix):
        path = self.root / f"{stem}.{suffix}"
        if path.exists():
            self.assert_no_secrets(path.read_text(encoding="utf-8"))
            return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        return []

    def assert_no_secrets(self, text):
        for secret in SECRETS:
            if isinstance(text, bytes):
                secret = secret.encode()
            self.assertNotIn(secret, text)

    def assert_repo_access(self, stem, repo, login, reference):
        requests = self.records(stem, "requests")
        self.assertTrue(requests)
        self.assertEqual({row["login"] for row in requests}, {login})
        self.assertEqual({row["credential"] for row in requests}, {reference})
        self.assertTrue(all(row["endpoint"].partition("/issues")[0] == f"repos/{repo}" for row in requests))
        args = self.records(stem, "log")
        user = ["api", "--hostname", "github.com", "--method", "GET", "user"]
        other_endpoints = [i for i, row in enumerate(args) if row[5:6] and row[5].startswith("repos/")]
        self.assertTrue(other_endpoints)
        self.assertLess(args.index(user), min(other_endpoints))

    def active_login(self):
        env = {**self.env, "AFK_TEST_GH_LOG": str(self.root / "status.log")}
        result = self.run_setup_command("gh", "auth", "status", "--hostname", "github.com", "--json", "hosts",
                                        env=env)
        self.assertEqual(result.returncode, 0, result.stderr)
        return next(row["login"] for row in json.loads(result.stdout)["hosts"]["github.com"] if row["active"])

    def fake_credential_store(self):
        # This fixture stands in for the OS credential store. The application sees
        # its normal commands and passes secrets through stdin, never argv.
        program = '''import json
import os
from pathlib import Path
import sys

path = Path(os.environ["AFK_TEST_CREDENTIAL_STORE"])
saved = json.loads(path.read_text()) if path.exists() else {}
args = sys.argv[1:]
assert "GH_TOKEN" not in os.environ and "GITHUB_TOKEN" not in os.environ
if args == ["-i"]:
    action, update, account, name, service, store, password, secret = sys.stdin.read().split()
    assert (action, update, account, service, store, password) == (
        "add-generic-password", "-U", "-a", "-s", "software-os-github.com", "-w"
    )
elif args[0] == "store":
    assert len(args) == 6 and args[2:5] == ["service", "software-os-github.com", "account"]
    name, secret = args[-1], sys.stdin.read()
elif args[0] in {"find-generic-password", "lookup"}:
    name = args[2] if args[0] == "find-generic-password" else args[-1]
    if name not in saved:
        sys.exit(1)
    print(saved[name])
    sys.exit(0)
else:
    sys.exit(1)
saved[name] = secret
path.write_text(json.dumps(saved))
'''
        for name in ("security", "secret-tool"):
            path = self.gh.with_name(name)
            path.write_text(f"#!{sys.executable}\n{program}", encoding="utf-8")
            path.chmod(0o755)
        self.env["AFK_TEST_CREDENTIAL_STORE"] = str(self.root / "fake-system-credential-store")

    def private_entry(self, argv, env, token):
        pid, terminal = pty.fork()
        if pid == 0:
            os.execve(sys.executable, [str(arg) for arg in argv], env)
        output = bytearray()
        entered = False
        collected = False
        deadline = time.monotonic() + 20
        try:
            while time.monotonic() < deadline:
                if not select.select([terminal], [], [], max(0, deadline - time.monotonic()))[0]:
                    break
                try:
                    chunk = os.read(terminal, 8192)
                except OSError as error:
                    if error.errno != errno.EIO:
                        raise
                    break
                if not chunk:
                    break
                output.extend(chunk)
                if not entered and b"(hidden):" in output:
                    os.write(terminal, token.encode() + b"\n")
                    entered = True
            child, status = os.waitpid(pid, os.WNOHANG)
            if child == 0 and entered and time.monotonic() < deadline:
                child, status = os.waitpid(pid, 0)
            collected = child == pid
            self.assertTrue(collected, "Private credential entry did not exit")
            self.assertTrue(entered, "The copied program never opened a private credential prompt")
            self.assert_no_secrets(bytes(output))
            self.assertEqual(os.waitstatus_to_exitcode(status), 0, output.decode(errors="replace"))
            return output.decode(errors="replace")
        finally:
            os.close(terminal)
            if not collected:
                os.kill(pid, signal.SIGKILL)
                os.waitpid(pid, 0)

    def register_token(self, repo, name, token, stem):
        helper = self.reader.with_name("github_connection.py")
        _, env = self.invocation(stem=stem)
        output = self.private_entry(
            [sys.executable, "-B", helper, "token-add", "--repo", repo, "--name", name,
             "--issue", "57", "--remember-connection"], env, token,
        )
        return json.loads(output.splitlines()[-1])

    def test_one_login_for_two_repos_and_a_clone_with_another_origin(self):
        origin = "https://github.com/other-developer/equipment.git"
        clone = self.root / "other-clone"
        subprocess.run(["git", "clone", "--quiet", self.checkout, clone], check=True)
        subprocess.run(["git", "-C", clone, "remote", "set-url", "origin", origin], check=True)
        self.import_issue("--remember-connection", stem="work")
        self.assert_repo_access("work", fixture.REPO, ACTIVE, f"cli:{ACTIVE}")
        self.import_issue("--remember-connection", repo=OTHER, stem="personal")
        self.assert_repo_access("personal", OTHER, ACTIVE, f"cli:{ACTIVE}")
        self.env["AFK_TEST_GH_LOGINS"] = f"{ACTIVE},{SECOND}"
        imported = self.import_issue(checkout=clone, stem="clone")
        self.assertEqual(imported["checkout"], str(clone))
        self.assertEqual(imported["source"]["repository"]["full_name"], fixture.REPO)
        self.assert_repo_access("clone", fixture.REPO, ACTIVE, f"cli:{ACTIVE}")
        self.assertEqual(self.active_login(), ACTIVE)

    def test_two_cli_accounts_sharing_one_repo_and_changing_preference(self):
        self.env["AFK_TEST_GH_LOGINS"] = f"{ACTIVE},{SECOND}"
        self.import_issue(stem="choice", expected=(fixture.REPO, f"cli:{ACTIVE}", f"cli:{SECOND}"))
        self.assertEqual(self.records("choice", "requests"), [])
        original = self.import_issue("--connection", f"cli:{ACTIVE}", "--remember-connection", stem="remember")
        once = self.import_issue("--connection", f"cli:{SECOND}", stem="once")
        self.assert_repo_access("once", fixture.REPO, SECOND, f"cli:{SECOND}")
        self.import_issue(stem="unchanged")
        self.assert_repo_access("unchanged", fixture.REPO, ACTIVE, f"cli:{ACTIVE}")
        changed = self.import_issue("--connection", f"cli:{SECOND}", "--remember-connection", stem="change")
        self.import_issue(stem="current")
        self.assert_repo_access("current", fixture.REPO, SECOND, f"cli:{SECOND}")
        self.assertEqual(original, once)
        self.assertEqual(original, changed)
        self.assertEqual(self.active_login(), ACTIVE)

    def test_environment_only_conflict_expired_and_denied_reads(self):
        auth_state = self.root / "cli-available"
        self.env["AFK_TEST_GH_AUTH_STATE"] = str(auth_state)
        self.env["GITHUB_TOKEN"] = WORK_PAT
        self.env["GH_DEBUG"] = "api"
        result = self.import_issue("--connection", "env:GITHUB_TOKEN", stem="env")
        self.assert_repo_access("env", fixture.REPO, ACTIVE, "token:equipment-local")
        self.assertEqual(result["source"]["tickets"][0]["url"], f"{fixture.URL}/57")
        auth_state.touch()

        self.import_issue("--connection", f"cli:{ACTIVE}", stem="conflict", expected=("GITHUB_TOKEN", fixture.REPO))
        self.assertEqual(self.records("conflict", "requests"), [])
        self.import_issue("--connection", f"cli:{ACTIVE}", "--ignore-environment", stem="corrected")
        self.assert_repo_access("corrected", fixture.REPO, ACTIVE, f"cli:{ACTIVE}")

        self.env["GITHUB_TOKEN"] = EXPIRED_TOKEN
        self.import_issue(stem="expired", expected=("GITHUB_TOKEN", fixture.REPO))
        self.assertEqual(self.records("expired", "requests"), [])
        self.env["GITHUB_TOKEN"] = WORK_PAT
        denied = f"{fixture.ENDPOINT}/issues/57"
        self.import_issue("--connection", "env:GITHUB_TOKEN", stem="denied",
                          expected=(f"{fixture.URL}/57", "Issues read access"),
                          overrides={denied: [{"error": "gh: Resource not accessible by integration (HTTP 403)"}]})
        self.assert_repo_access("denied", fixture.REPO, ACTIVE, "token:equipment-local")
        self.assertNotIn("token", [row[1] for row in self.records("denied", "log")])
        self.assertEqual(self.active_login_without_token(), ACTIVE)

    def test_response_echoing_a_credential_cannot_be_printed_or_snapshotted(self):
        self.env["GH_TOKEN"] = WORK_PAT
        issue = {**self.issue(57), "body": f"Switch to {WORK_PAT}"}
        issue_endpoint = f"{fixture.ENDPOINT}/issues/57"
        error = self.import_issue(stem="unexpected-secret", expected=("credential material",),
                                  overrides={issue_endpoint: [{"body": issue}]})
        self.assertNotIn("Traceback", error.stderr)
        self.assertFalse(self.imports.exists())

    def active_login_without_token(self):
        inherited = {name: self.env.pop(name) for name in ("GH_TOKEN", "GITHUB_TOKEN") if name in self.env}
        try:
            return self.active_login()
        finally:
            self.env.update(inherited)

    def test_inspection_reads_prose_through_selected_connection_without_publishing(self):
        argv, env = self.invocation("--inspect", "--connection", "env:GH_TOKEN", stem="prose", issue=58)
        env["GH_TOKEN"] = WORK_PAT
        result = subprocess.run(argv, cwd=self.root, env=env, capture_output=True, text=True, timeout=30)
        self.assert_no_secrets(result.stdout + result.stderr)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Print the missing database path", json.loads(result.stdout)["tickets"][0]["body"])
        self.assertFalse(self.imports.exists())
        self.assert_repo_access("prose", fixture.REPO, ACTIVE, "token:equipment-local")

    def test_private_tokens_resume_the_original_import_and_reuse_preference_with_matching_environment(self):
        no_login = self.root / "no-login"
        self.env["AFK_TEST_GH_AUTH_STATE"] = str(no_login)
        self.import_issue(stem="initial", expected=(fixture.REPO, "--connection prompt"))
        self.assertEqual(self.records("initial", "requests"), [])
        self.fake_credential_store()
        receipt = self.register_token(fixture.REPO, "equipment-local", WORK_PAT, "signup")
        self.assertTrue(receipt["issues_read"])
        self.assertEqual(receipt["connection"]["login"], ACTIVE)
        self.assert_repo_access("signup", fixture.REPO, ACTIVE, "token:equipment-local")
        imported = self.import_issue(stem="resumed")
        self.assert_repo_access("resumed", fixture.REPO, ACTIVE, "token:equipment-local")
        no_login.touch()  # A broader CLI login is now available for the same account.
        self.env["GH_TOKEN"] = WORK_PAT
        reused = self.import_issue(stem="matching")
        self.assert_repo_access("matching", fixture.REPO, ACTIVE, "token:equipment-local")
        self.assertEqual(imported, reused)
        self.assert_no_secrets(self.preferences.read_bytes())
        for document in self.imports.rglob("*.md"):
            self.assert_no_secrets(document.read_bytes())

    def test_session_token_can_resume_without_writing_a_credential_store(self):
        self.env["AFK_TEST_GH_AUTH_STATE"] = str(self.root / "no-login")
        self.fake_credential_store()
        argv, env = self.invocation("--connection", "prompt", stem="session")
        output = self.private_entry(argv, env, WORK_PAT)
        imported = json.loads(output[output.index("{"):])
        self.assertEqual(imported["source"]["tickets"][0]["url"], f"{fixture.URL}/57")
        self.assert_repo_access("session", fixture.REPO, ACTIVE, "token:equipment-local")
        self.assertFalse(self.preferences.exists())
        self.assertFalse((self.root / "fake-system-credential-store").exists())

    def test_overlapping_cli_and_token_imports_keep_identity_for_every_page_and_retry(self):
        self.env["AFK_TEST_GH_LOGINS"] = f"{ACTIVE},{SECOND}"
        self.fake_credential_store()
        self.import_issue("--connection", f"cli:{ACTIVE}", "--remember-connection", stem="save-work")
        self.register_token(OTHER, "personal-local", PERSONAL_PAT, "save-personal")
        self.assertEqual(self.active_login(), ACTIVE)

        barrier = self.root / "barrier"
        barrier.mkdir()
        processes = []
        try:
            for stem, repo in (("work", fixture.REPO), ("personal", OTHER)):
                argv, env = self.invocation(repo=repo, stem=stem, feature=True)
                endpoint = f"repos/{repo}/issues/43"
                original = json.loads(json.dumps(self.replies[fixture.ENDPOINT + "/issues/43"])
                                      .replace(fixture.REPO, repo))
                edited = {**original, "title": "Count all equipment loans"}
                env.update(AFK_TEST_GH_BARRIER=str(barrier),
                           AFK_TEST_GH_OVERRIDES=json.dumps({endpoint: [
                               {"body": original}, {"body": edited}, {"body": edited},
                           ]}))
                processes.append(subprocess.Popen(
                    argv, cwd=self.root, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                ))
            for process, repo in zip(processes, (fixture.REPO, OTHER)):
                stdout, stderr = process.communicate(timeout=30)
                self.assert_no_secrets(stdout + stderr)
                self.assertEqual(process.returncode, 0, stderr)
                self.assertEqual(json.loads(stdout)["source"]["repository"]["full_name"], repo)
        finally:
            for process in processes:
                if process.poll() is None:
                    process.kill()
                    process.communicate()
        self.assertEqual(len(list(barrier.iterdir())), 2)
        for stem, repo, login, reference in (
            ("work", fixture.REPO, ACTIVE, f"cli:{ACTIVE}"),
            ("personal", OTHER, SECOND, "token:personal-local"),
        ):
            self.assert_repo_access(stem, repo, login, reference)
            requests = self.records(stem, "requests")
            self.assertEqual(sum(row["endpoint"].endswith("/issues/43") for row in requests), 3)
            self.assertEqual(sum(row["page"] == 2 and row["endpoint"].endswith("/44/comments")
                                 for row in requests), 3)
        self.assertEqual(self.active_login(), ACTIVE)
        self.assert_no_secrets(self.preferences.read_bytes())
        self.assertEqual(self.repo_state(), self.before)
