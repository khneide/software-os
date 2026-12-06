import argparse
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stderr
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/software-os/scripts"))
import github_connection as connection


GH_API = ["gh", "api", "--hostname", "github.com", "--method", "GET"]
CLI_WORK = "fake_cli_work_234712"
CLI_PERSONAL = "fake_cli_personal_654886"
PAT_WORK = "fake_pat_work_185963"


class GitHubConnectionTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.directory = Path(temporary.name)
        self.preferences = self.directory / "github-connections.json"
        self.calls = []
        self.store = {}
        self.accounts = {"work-user": CLI_WORK, "personal-user": CLI_PERSONAL}
        self.identities = {CLI_WORK: "work-user", CLI_PERSONAL: "personal-user", PAT_WORK: "work-user"}
        self.active = "personal-user"
        environment = patch.dict(os.environ, {"SOFTWARE_OS_GITHUB_CONFIG_DIR": str(self.directory)}, clear=True)
        environment.start()
        self.addCleanup(environment.stop)
        process = patch.object(connection, "_process", side_effect=self.fake_process)
        process.start()
        self.addCleanup(process.stop)

    def fake_process(self, command, *, environment, timeout=60, input=None, cwd=None):
        self.calls.append((command, environment, input))
        if command == ["gh", "auth", "status", "--hostname", "github.com", "--json", "hosts", "--no-refresh"]:
            accounts = [{"login": login, "active": login == self.active, "state": "success"}
                        for login in self.accounts]
            return subprocess.CompletedProcess(command, 0, json.dumps({"hosts": {"github.com": accounts}}), "")
        if command[:6] == ["gh", "auth", "token", "--hostname", "github.com", "--user"]:
            token = self.accounts.get(command[6])
            return subprocess.CompletedProcess(command, 0 if token else 1, token or "", "")
        if command == GH_API + ["user"]:
            login = self.identities.get(environment["GH_TOKEN"])
            return subprocess.CompletedProcess(command, 0 if login else 1, json.dumps({"login": login}), "")
        if command == GH_API + ["repos/acme/equipment/issues/57"]:
            return subprocess.CompletedProcess(command, 0, '{"number": 57}', "")
        if command == GH_API + ["repos/acme/equipment/issues?per_page=1"]:
            return subprocess.CompletedProcess(command, 0, "[]", "")
        if command == ["security", "-i"]:
            _, _, _, name, _, _, _, token = input.strip().split()
            self.store[name] = token
            return subprocess.CompletedProcess(command, 0, "", "")
        if command[:2] == ["security", "find-generic-password"]:
            secret = self.store.get(command[3])
            return subprocess.CompletedProcess(command, 0 if secret else 1, secret or "", "")
        self.fail(f"Unexpected command: {command}")

    def test_chooses_only_available_cli_or_requires_choice_between_multiple(self):
        with self.assertRaisesRegex(connection.ConnectionError, "Choose a GitHub connection.*personal-user.*work-user"):
            connection.resolve("Acme/Equipment")
        self.assertEqual(len(self.calls), 1)
        del self.accounts["work-user"]
        operation = connection.resolve("GitHub.com/Acme/Equipment")
        self.assertEqual(operation.metadata(), {"login": "personal-user", "method": "cli",
                                                "reference": "cli:personal-user"})
        self.assertEqual(operation.repository, "acme/equipment")
        self.assertFalse(self.preferences.exists())

    def test_repository_preferences_override_by_operation_and_normalize(self):
        work = connection.resolve("GITHUB.COM/Acme/EQUIPMENT", "cli:work-user", remember=True)
        self.assertEqual(connection.resolve("acme/equipment").login, "work-user")
        self.assertEqual(connection.resolve("acme/equipment", "cli:personal-user").login, self.active)
        self.assertEqual(connection.resolve("acme/equipment").login, work.login)
        connection.resolve("acme/equipment", "cli:personal-user", remember=True)
        self.assertEqual(connection.resolve("acme/equipment").login, self.active)
        self.assertEqual(self.preferences.stat().st_mode & 0o777, 0o600)
        self.assertNotIn(CLI_WORK, self.preferences.read_text())

    def test_cli_keychain_lookup_preserves_canonical_login_case(self):
        self.accounts = {"Work-User": CLI_WORK}
        self.identities[CLI_WORK] = "Work-User"
        operation = connection.resolve("acme/equipment", remember=True)
        self.assertEqual(operation.reference, "cli:Work-User")
        self.assertEqual(connection.resolve("acme/equipment").login, "Work-User")
        self.assertEqual(self.calls[1][0][-1], "Work-User")
        self.assertEqual(self.calls[-2][0][-1], "Work-User")

    def test_concurrent_preference_writes_keep_both_repositories(self):
        work = connection.resolve("acme/equipment", "cli:work-user")
        personal = connection.resolve("person/other", "cli:personal-user")
        with ThreadPoolExecutor(max_workers=2) as executor:
            for future in [executor.submit(work.remember), executor.submit(personal.remember)]:
                future.result(timeout=4)
        records = json.loads(self.preferences.read_text())["repositories"]
        self.assertEqual(records, {"github.com/acme/equipment": work.metadata(),
                                   "github.com/person/other": personal.metadata()})

    def test_matching_login_environment_credential_keeps_its_own_scope(self):
        connection.resolve("acme/equipment", "cli:work-user", remember=True)
        with patch.dict(os.environ, {"GH_TOKEN": PAT_WORK, "GITHUB_TOKEN": CLI_PERSONAL}):
            with self.assertRaisesRegex(connection.ConnectionError, "Inherited GH_TOKEN conflicts with cli:work-user"):
                connection.resolve("acme/equipment")
            operation = connection.resolve("acme/equipment", "env:GH_TOKEN")
            self.assertEqual(operation.login, "work-user")
            self.assertEqual(self.calls[-1][1]["GH_TOKEN"], PAT_WORK)
            self.assertNotIn("GITHUB_TOKEN", self.calls[-1][1])
            explicit = connection.resolve("acme/equipment", "env:GITHUB_TOKEN")
            self.assertEqual(explicit.login, "personal-user")
            ignored = connection.resolve("acme/equipment", ignore_environment=True)
            self.assertEqual(ignored.reference, "cli:work-user")
            self.assertEqual(self.calls[-1][1]["GH_TOKEN"], CLI_WORK)
        with patch.dict(os.environ, {"GH_TOKEN": CLI_WORK}):
            self.assertEqual(connection.resolve("acme/equipment").login, "work-user")

    def test_unattended_environment_does_not_use_cli_discovery_or_fallback(self):
        with patch.dict(os.environ, {"GITHUB_TOKEN": PAT_WORK}):
            operation = connection.resolve("acme/equipment")
        self.assertEqual(operation.reference, "env:GITHUB_TOKEN")
        self.assertEqual([call[0] for call in self.calls], [GH_API + ["user"]])
        self.calls.clear()
        expired = "expired_env_fake_590345"
        with patch.dict(os.environ, {"GH_TOKEN": expired}):
            with self.assertRaisesRegex(connection.ConnectionError, "env:GH_TOKEN.*Replace or unset") as raised:
                connection.resolve("acme/equipment")
        self.assertNotIn(expired, str(raised.exception))
        self.assertEqual([call[0] for call in self.calls], [GH_API + ["user"]])

    def test_selected_credential_only_reaches_sanitized_repository_processes(self):
        with patch.dict(os.environ, {
            "GH_DEBUG": "api", "DEBUG": "1", "GH_HOST": "other.example", "GH_REPO": "fork/repo",
            "GH_TOKEN": CLI_PERSONAL, "GITHUB_TOKEN": PAT_WORK, "GH_ENTERPRISE_TOKEN": "unused",
        }):
            operation = connection.resolve("acme/equipment", "cli:work-user", ignore_environment=True)
            operation.run(GH_API[1:] + ["repos/Acme/Equipment/issues/57".lower()])
            self.assertEqual(os.environ["GH_TOKEN"], CLI_PERSONAL)
        for _, environment, _ in self.calls:
            self.assertNotIn("GH_DEBUG", environment)
            self.assertNotIn("DEBUG", environment)
            self.assertNotIn("GH_REPO", environment)
            self.assertNotIn("GITHUB_TOKEN", environment)
            self.assertNotIn("GH_ENTERPRISE_TOKEN", environment)
            self.assertEqual(environment["GH_HOST"], "github.com")
        self.assertNotIn("GH_TOKEN", self.calls[0][1])
        self.assertEqual([record[1]["GH_TOKEN"] for record in self.calls[1:]], [CLI_WORK, CLI_WORK])
        with self.assertRaisesRegex(connection.ConnectionError, "must stay within"):
            operation.run(GH_API[1:] + ["repos/fork/repo/issues/57"])
        with self.assertRaisesRegex(connection.ConnectionError, "unsupported GitHub API arguments"):
            operation.run(GH_API[1:] + ["repos/acme/equipment", "--hostname", "other.example"])

    def test_returns_no_credential_material_from_children(self):
        operation = connection.resolve("acme/equipment", "cli:work-user")
        command = GH_API[1:] + ["repos/acme/equipment"]
        with patch.object(connection, "_gh", return_value=subprocess.CompletedProcess(command, 1, "", CLI_WORK)):
            self.assertEqual(operation.run(command).stderr, "[redacted]")
        with patch.object(connection, "_gh", return_value=subprocess.CompletedProcess(command, 0, CLI_WORK, "")):
            with self.assertRaisesRegex(connection.ConnectionError, "credential material") as raised:
                operation.run(command)
        self.assertNotIn(CLI_WORK, str(raised.exception))
        self.assertNotIn(CLI_WORK, repr(operation))
        with patch.object(connection, "_gh", side_effect=subprocess.TimeoutExpired(command, 60, output=CLI_WORK)):
            with self.assertRaises(subprocess.TimeoutExpired) as timeout:
                operation.run(command)
        self.assertIsNone(timeout.exception.output)

    def test_registers_token_in_keychain_with_user_local_identity_only(self):
        args = argparse.Namespace(repo="ACME/Equipment", name="company-limited", issue=57,
                                  remember_connection=True, ignore_environment=False)
        with patch.object(connection.sys, "platform", "darwin"), patch.object(connection.shutil, "which", return_value="security"):
            with patch.object(connection.getpass, "getpass", return_value=PAT_WORK), redirect_stderr(io.StringIO()) as diagnostic:
                operation = connection._add_token(args)
            self.assertEqual(connection.resolve("acme/equipment").reference, "token:company-limited")
            self.assertEqual(connection.resolve("person/other", "token:company-limited").login, "work-user")
        self.assertEqual(operation.reference, "token:company-limited")
        self.assertIn("verified login work-user", diagnostic.getvalue())
        self.assertNotIn(PAT_WORK, diagnostic.getvalue())
        self.assertEqual(self.store, {"company-limited": PAT_WORK})
        self.assertNotIn(PAT_WORK, self.preferences.read_text())
        self.assertFalse(any(PAT_WORK in command for command, _, _ in self.calls))
        self.assertFalse(any("GH_TOKEN" in env for command, env, _ in self.calls if command[0] == "security"))

    def test_private_prompt_does_not_need_store_or_mutate_preferences(self):
        with patch.object(connection.getpass, "getpass", return_value=PAT_WORK):
            operation = connection.resolve("acme/equipment", "prompt")
        with self.assertRaisesRegex(connection.ConnectionError, "Session credentials cannot be remembered"):
            operation.remember()
        self.assertEqual(operation.login, "work-user")
        self.assertFalse(self.preferences.exists())
        self.assertEqual([call[0] for call in self.calls], [GH_API + ["user"]])
        with patch.object(connection.getpass, "getpass", side_effect=connection.getpass.GetPassWarning):
            with self.assertRaisesRegex(connection.ConnectionError, "private local terminal"):
                connection.resolve("acme/equipment", "prompt")

    def test_verified_login_must_match_the_named_cli_account(self):
        self.identities[CLI_WORK] = "personal-user"
        with self.assertRaisesRegex(connection.ConnectionError, "as personal-user.*belongs to work-user"):
            connection.resolve("acme/equipment", "cli:work-user")
        self.assertEqual([call[0] for call in self.calls[1:]], [GH_API + ["user"]])


if __name__ == "__main__":
    unittest.main()
