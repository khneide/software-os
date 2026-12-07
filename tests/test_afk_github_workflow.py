"""Exercise the copied AFK installation from issue import to local handback."""

import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import unittest

import test_afk_github as github

sys.path.insert(0, str(github.ROOT / "scripts"))
import evaluate_sop as pilot


INHERITED_CREDENTIALS = {
    "GH_TOKEN": "fixture-offline-gh-token-046e",
    "GITHUB_TOKEN": "fixture-offline-github-token-953c",
    "GH_ENTERPRISE_TOKEN": "fixture-offline-gh-enterprise-token-dd8f",
    "GITHUB_ENTERPRISE_TOKEN": "fixture-offline-github-enterprise-token-2591",
    "GH_DEBUG": "api",
}


class InstalledGithubWorkflowTests(github.InstalledGithubFixture, unittest.TestCase):
    def seed_checkout(self):
        self.git("init", "-q", "--object-format=sha1", "-b", "main")
        self.git("config", "user.name", "Software OS Pilot")
        self.git("config", "user.email", "software-os-pilot@example.invalid")
        self.git("config", "commit.gpgsign", "false")
        self.git("-c", "core.hooksPath=/dev/null", "am", "--committer-date-is-author-date",
                 pilot.FIXTURES / "v3-equipment-baseline.patch")
        self.assertEqual(self.git("rev-parse", "HEAD").strip(), pilot.SEED)

    def fixture_edits(self):
        # Use the existing reviewed delivery tree. Remove the later filter from the
        # first candidate so dispatching the dependent is required to get the full CLI.
        reviewed = self.root / "reviewed"
        pilot.run(self.root, "git", "clone", "--quiet", "--no-local", self.checkout, reviewed)
        pilot.git(reviewed, "apply", "--unidiff-zero", str(pilot.FIXTURES / "sop-replay/reviewed-delivery.patch"))
        first = self.root / "43"
        (first / "tests").mkdir(parents=True)
        program = (reviewed / "equipment.py").read_text()
        start = program.index("                if args.as_of is None:")
        end = program.index("                (loan_count,) = result.fetchone()", start)
        total_query = '                result = database.execute("SELECT COUNT(*) FROM loans")\n'
        program = program[:start] + total_query + program[end:]
        start = program.index('    count = commands.add_parser("count",')
        end = program.index("\n", program.index("    count.add_argument", start))
        total_parser = '    commands.add_parser("count", help="Count all recorded loans")'
        program = program[:start] + total_parser + program[end:]
        (first / "equipment.py").write_text(program)
        tests = (reviewed / "tests/test_equipment.py").read_text()
        start = tests.index("    def test_count_with_a_report_date_")
        end = tests.index("\n    def ", tests.index("    def test_count_rejects_invalid_report_dates", start) + 1)
        (first / "tests/test_equipment.py").write_text(tests[:start] + tests[end + 1:])
        (self.root / "44").symlink_to(reviewed)
        (self.root / "45").symlink_to(reviewed)

    def offline(self):
        self.fixture_edits()
        host = (github.FIXTURES / "offline_host.py").read_text()
        codex = self.gh.with_name("codex")
        codex.write_text(f"#!{sys.executable}\n{host}")
        codex.chmod(0o755)
        git = self.gh.with_name("git")
        # Interrupt the installed coordinator only after real Git succeeds at its
        # first conditional integration update. Initialization uses --create-reflog.
        git.write_text('''#!/bin/sh
if [ -n "${GH_TOKEN-}${GITHUB_TOKEN-}${GH_ENTERPRISE_TOKEN-}${GITHUB_ENTERPRISE_TOKEN-}${GH_DEBUG-}" ]; then
  exit 99
fi
case " $* " in
  *" update-ref --no-deref $AFK_TEST_INTERRUPT_REF "*)
    "$AFK_TEST_REAL_GIT" "$@" || exit "$?"
    kill -KILL "$PPID"
    ;;
  *) exec "$AFK_TEST_REAL_GIT" "$@" ;;
esac
''')
        git.chmod(0o755)
        self.offline_log = self.root / "unexpected-gh"
        self.gh.write_text(f"#!{sys.executable}\nfrom pathlib import Path\n"
                           f"Path({str(self.offline_log)!r}).touch()\nraise SystemExit(1)\n")
        self.env = {key: value for key, value in self.env.items()
                    if not key.startswith(("GH_", "GITHUB_", "AFK_TEST_GH_"))}
        self.env.update(INHERITED_CREDENTIALS, AFK_TEST_REAL_GIT=shutil.which("git"),
                        AFK_TEST_EQUIPMENT_EDITS=str(self.root), AFK_TEST_INTERRUPT_REF="")

    def run_afk(self, action, *args, rc=0, error=None, interrupt=False, reader=None):
        result = subprocess.run(
            [sys.executable, "-B", reader or self.reader.with_name("afk.py"), action,
             "--checkout", self.checkout, "--plan", self.plan_file, *args],
            cwd=self.root, env={**self.env, "AFK_TEST_INTERRUPT_REF": self.integration_ref if interrupt else ""},
            capture_output=True, text=True, timeout=90,
        )
        self.assertFalse(self.offline_log.exists(), "AFK tried to use gh after import")
        self.assertEqual(result.returncode, rc, f"{result.stderr}\n{result.stdout}")
        if error:
            self.assertIn(error, result.stderr)
        if rc == 0:
            return json.loads(result.stdout)

    def prepare(self, plan, *, reader=None):
        self.plan_file = self.root / "plan.json"
        self.run_dir = self.root / "run"
        self.integration_ref = "refs/heads/afk/integration"
        self.plan_file.write_text(json.dumps({
            **plan,
            "base_ref": "refs/heads/main",
            "base_sha": pilot.SEED,
            "checks": [["sh", "./ci/check.sh"]],
            "integration_ref": self.integration_ref,
            "ticket_ref_prefix": "refs/heads/afk/tickets",
            "run_dir": str(self.run_dir),
            "limits": {"attempts_per_ticket": 2, "runtime_seconds": 120},
            "model": "gpt-6.2-sol",
            "reasoning_effort": "medium",
        }))
        self.journal = self.run_dir / "artifacts/run.json"
        refs = self.git("show-ref")
        prepared = self.run_afk("prepare", reader=reader)
        self.assertEqual(prepared["status"], "approval_required")
        definition = prepared["definition"]
        encoded = json.dumps(definition, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
        self.assertEqual(prepared["approval_sha256"], hashlib.sha256(encoded.encode("ascii")).hexdigest())
        self.run_afk("launch", reader=reader, rc=1, error="Missing owner approval")
        self.run_afk("launch", "--approval", "0" * 64, reader=reader, rc=1, error="Stale or mismatched approval")
        approval = "--approval", prepared["approval_sha256"]
        self.assertEqual(self.run_afk("preflight", *approval, reader=reader)["definition"], definition)
        self.assertEqual(self.git("show-ref"), refs)
        self.assertFalse(self.run_dir.exists())
        return definition, approval

    def verify_resumed_equipment(self, definition, approval, interrupted, integrated, summary):
        self.assertEqual(summary["status"], "verified")
        state = json.loads(self.journal.read_bytes())
        self.assertEqual(state["run_id"], interrupted["run_id"])
        self.assertEqual(state["deadline_at"], interrupted["deadline_at"])
        self.assertEqual(state["definition"], definition)
        self.assertEqual(state["approval_sha256"], approval[1])
        first, second, third = [state["tickets"][ticket["id"]] for ticket in definition["tickets"]]
        self.assertEqual(first["accepted_commit"], integrated)
        for actual, base in zip((first, second, third), (pilot.SEED, integrated, second["accepted_commit"])):
            self.assertEqual(actual["status"], "verified")
            attempt, = actual["attempts"]
            self.assertEqual(attempt["expected_integration_sha"], base)
            for key in ("candidate_checks", "integrated_checks"):
                receipt = attempt[key]
                self.assertTrue(receipt["passed"])
                self.assertEqual(receipt["revision"], actual["accepted_commit"])
                self.assertEqual(receipt["checks"][0]["exit_code"], 0)
        handback = json.loads(Path(summary["handback"]).read_bytes())
        final = self.git("rev-parse", self.integration_ref).strip()
        self.assertEqual(handback["integration_sha"], final)
        self.assertEqual(third["accepted_commit"], final)
        verification = handback["verification"]
        self.assertEqual(verification["revision"], final)
        self.assertTrue(verification["passed"])
        self.assertTrue(verification["checks"]["passed"])
        self.assertEqual(verification["review"]["thread_id"], "fixture-reviewer")
        self.assertTrue(verification["review"]["passed"])
        self.assertEqual(self.git("rev-parse", "refs/heads/main").strip(), pilot.SEED)

        clean = self.root / "clean"
        pilot.run(self.root, "git", "clone", "--quiet", "--no-local", self.checkout, clean)
        pilot.git(clean, "checkout", "--quiet", "--detach", final)
        _, _, documentation = pilot.check_equipment_checkout(clean, self.root / "database")
        self.assertIn("docs/database-location.md", documentation)

        refs, journal = self.git("show-ref"), self.journal.read_bytes()
        self.assertEqual(self.run_afk("resume", *approval), summary)
        self.assertEqual(self.journal.read_bytes(), journal)
        self.assertEqual(self.git("show-ref"), refs)
        return handback

    def interrupt(self, definition, approval, *, reader=None):
        self.run_afk("launch", *approval, rc=-signal.SIGKILL, interrupt=True, reader=reader)
        integrated = self.git("rev-parse", self.integration_ref).strip()
        interrupted = json.loads(self.journal.read_bytes())
        first, second, third = [interrupted["tickets"][ticket["id"]] for ticket in definition["tickets"]]
        self.assertEqual(first["attempts"][0]["phase"], "pending_integration")
        self.assertEqual(first["attempts"][0]["candidate_sha"], integrated)
        self.assertEqual(interrupted["integration_sha"], pilot.SEED)
        self.assertEqual(second["attempts"], [])
        self.assertEqual(third["attempts"], [])
        return interrupted, integrated

    def test_copied_install_runs_approved_github_equipment_snapshot_offline(self):
        imported = self.invoke("--spec", f"{github.URL}/42", "--ticket", "43", "--ticket", "44", "--ticket", "45")
        self.assertEqual([source["blocker_numbers"] for source in imported["source"]["tickets"]], [[], [43], []])
        self.assertEqual(imported["source"]["repository"]["full_name"], github.REPO)
        self.assertEqual(imported["checkout"], str(self.checkout))
        original_requests = self.log.read_bytes()
        self.offline()
        plan = {key: imported[key] for key in ("checkout", "spec", "tickets")}
        definition, approval = self.prepare(plan)
        self.assertEqual(definition["schema_version"], 3)
        first, second, third = definition["tickets"]
        self.assertEqual([ticket["depends_on"] for ticket in (first, second, third)], [[], [first["id"]], []])
        for artifact, path in zip((definition["spec"], first, second, third), (plan["spec"], *plan["tickets"])):
            self.assertEqual(artifact["path"], path)
            self.assertEqual(artifact["markdown"].encode(), (self.checkout / path).read_bytes())
        interrupted, integrated = self.interrupt(definition, approval)

        refs, journal = self.git("show-ref"), self.journal.read_bytes()
        snapshot = self.checkout / plan["tickets"][1]
        original = snapshot.read_bytes()
        snapshot.write_bytes(original + b"\nEdited after approval.\n")
        self.run_afk("resume", *approval, rc=1, error="Stale or mismatched approval")
        self.assertEqual(self.git("show-ref"), refs)
        self.assertEqual(self.journal.read_bytes(), journal)
        snapshot.write_bytes(original)

        summary = self.run_afk("resume", *approval)
        report = self.verify_resumed_equipment(definition, approval, interrupted, integrated, summary)
        markdown = Path(summary["handback_markdown"]).read_text()
        self.assertIn(f"{github.URL}/42", markdown)
        for source, ticket in zip(imported["source"]["tickets"], report["tickets"]):
            line, = [line for line in markdown.splitlines() if f"`{ticket['id']}`" in line]
            self.assertIn(source["url"], line)
            self.assertIn(source["acceptance"]["url"], line)
            self.assertIn(ticket["accepted_commit"], line)
        self.assertEqual(self.log.read_bytes(), original_requests)
        for location in (self.run_dir / "artifacts", self.imports):
            for artifact in location.rglob("*"):
                if artifact.is_file() and not artifact.is_symlink():
                    contents = artifact.read_bytes()
                    self.assertNotIn(b"fixture-offline-", contents, str(artifact))
                    self.assertNotIn(b"fixture-cli-equipment-reader-82d5", contents, str(artifact))

    def test_copied_install_recovers_the_equipment_local_markdown_pilot_without_gh(self):
        self.offline()
        definition, approval = self.prepare(self.local_plan())
        interrupted, integrated = self.interrupt(definition, approval)
        summary = self.run_afk("resume", *approval)
        self.verify_resumed_equipment(definition, approval, interrupted, integrated, summary)
        self.assertNotIn("handback_markdown", summary)
        self.assertFalse(self.log.exists())

    def local_plan(self):
        backlog = self.checkout / pilot.BACKLOG
        shutil.copytree(pilot.FIXTURES / "upstream-equipment", backlog, ignore=shutil.ignore_patterns("README.md"))
        return {
            "checkout": str(self.checkout),
            "spec": f"{pilot.BACKLOG}/spec.md",
            "tickets": [path.relative_to(self.checkout).as_posix() for path in sorted(backlog.glob("issues/*.md"))],
        }
