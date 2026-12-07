import hashlib
import json
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import unittest

import test_afk_recovery as recovery
from afk_worker import local_git
from installation_fixtures import project_installation
from installation import legacy_installation


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = Path("vendor/mattpocock-skills")
LOCK = PACKAGE.with_suffix(".lock.json")


class UpstreamUpdateTests(unittest.TestCase):
    setUp = recovery.RecoveryTests.setUp
    fail_checks = recovery.RecoveryTests.fail_checks
    read_state = recovery.RecoveryTests.read_state
    start = recovery.RecoveryTests.start
    finish_process = staticmethod(recovery.RecoveryTests.finish_process)
    invoke = recovery.RecoveryTests.invoke
    moves = recovery.RecoveryTests.moves
    starts = recovery.RecoveryTests.starts

    def upstream_pair(self):
        upstream = self.root / "upstream"
        shutil.copytree(ROOT / PACKAGE, upstream)
        local_git(upstream, "init", "-q", "-b", "main")
        local_git(upstream, "config", "user.name", "Software OS test")
        local_git(upstream, "config", "user.email", "test@example.invalid")
        local_git(upstream, "config", "commit.gpgsign", "false")
        local_git(upstream, "add", ".")
        local_git(upstream, "commit", "-qm", "Verified upstream")
        prior = self.root / "prior"
        (prior / "vendor").mkdir(parents=True)
        shutil.copytree(ROOT / PACKAGE, prior / PACKAGE)
        manifest = json.loads((ROOT / LOCK).read_text())
        manifest["revision"] = local_git(upstream, "rev-parse", "HEAD")
        (prior / LOCK).write_text(json.dumps(manifest))
        shutil.copyfile(ROOT / "vendor/.gitattributes", prior / "vendor/.gitattributes")
        for name in ("scripts", "skills", "docs", "tests"):
            shutil.copytree(ROOT / name, prior / name, ignore=shutil.ignore_patterns("__pycache__"))
        for name in ("README.md", "SOFTWARE-OS.md"):
            shutil.copyfile(ROOT / name, prior / name)
        return upstream, prior

    def proposal(self, upstream, prior, output=None, *options):
        args = ["--output", output] if output else []
        result = subprocess.run(
            [sys.executable, "-B", ROOT / "scripts/check_upstream_pin.py",
             "--source", prior, "--upstream", upstream, *args,
             "--project", self.checkout, "--tracker", "local", *options],
            capture_output=True, text=True,
        )
        self.assertTrue(result.stdout, result.stderr)
        return result.returncode, json.loads(result.stdout)

    def configure_tracker(self):
        path = self.checkout / "docs/agents/issue-tracker.md"
        path.parent.mkdir(parents=True)
        path.write_bytes(b"# Local issues\n\nProject rule: retain owner notes.\n")
        return path

    def test_template_proposal_and_renamed_required_entry_do_not_edit_verified_project(self):
        upstream, prior = self.upstream_pair()
        path = self.configure_tracker()
        config = path.read_bytes()
        lock = (prior / LOCK).read_bytes()
        template = upstream / "skills/engineering/setup-matt-pocock-skills/issue-tracker-local.md"
        with template.open("a") as file:
            file.write("\n## Revised ticket template\n\nCall `tracker-helper` for the details.\n")
        support = upstream / "skills/engineering/tracker-helper"
        support.mkdir()
        (support / "SKILL.md").write_text("---\nname: tracker-helper\ndescription: Fixture helper\n---\n")
        with (upstream / "LICENSE").open("a") as file:
            file.write("\nFixture license notice.\n")
        local_git(upstream, "add", ".")
        local_git(upstream, "commit", "-qm", "Revise tracker template")
        destination = self.root / "candidate"
        status, review = self.proposal(upstream, prior, destination)
        self.assertEqual(status, 1)
        self.assertFalse(destination.exists())
        self.assertNotEqual(review["license"]["verified"]["sha256"], review["license"]["candidate"]["sha256"])
        self.assertEqual(review["reference_changes_for_review"]["setup-matt-pocock-skills"]["not_packaged"],
                         ["tracker-helper"])
        dependencies = self.root / "reviewed-dependencies.json"
        dependencies.write_text(json.dumps({"setup-matt-pocock-skills": ["pr", "triage", "tracker-helper"]}))
        options = ("--license-id", "MIT", "--dependency-map", dependencies)
        status, report = self.proposal(upstream, prior, destination, *options)
        self.assertEqual(status, 0, report)
        self.assertEqual(report["changed_dependencies"]["tracker-helper"]["candidate"], [])
        self.assertIn("+## Revised ticket template", report["tracker_template_diffs"][template.name])
        self.assertIn("+Project rule: retain owner notes.",
                      report["project_configuration_diffs"]["docs/agents/issue-tracker.md"]["project_delta"])
        self.assertIn("bounded AFK", report["affected_stages"])
        self.assertEqual((destination / PACKAGE / template.relative_to(upstream)).read_bytes(), template.read_bytes())
        entry = upstream / "skills/engineering/triage/SKILL.md"
        entry.write_text(entry.read_text().replace("name: triage\n", "name: triage-next\n", 1))
        local_git(upstream, "add", ".")
        local_git(upstream, "commit", "-qm", "Rename the triage entry")
        rejected = self.root / "rejected"
        status, report = self.proposal(upstream, prior, rejected, *options)
        self.assertEqual(status, 1)
        self.assertEqual(report["renamed_required_skills"], {"triage": "triage-next"})
        self.assertEqual(report["missing_entry_points"], ["triage"])
        self.assertFalse(rejected.exists())
        self.assertEqual(path.read_bytes(), config)
        self.assertEqual((prior / LOCK).read_bytes(), lock)

    def test_rollback_resumes_the_approved_candidate_bundle(self):
        external_prior = os.environ.get("SOFTWARE_OS_ROLLBACK_PRIOR")
        external_candidate = os.environ.get("SOFTWARE_OS_ROLLBACK_CANDIDATE")
        self.assertEqual(bool(external_prior), bool(external_candidate),
                         "Set both SOFTWARE_OS_ROLLBACK_PRIOR and SOFTWARE_OS_ROLLBACK_CANDIDATE")
        if external_prior and external_candidate:
            prior, candidate = Path(external_prior).resolve(), Path(external_candidate).resolve()
        else:
            upstream, prior = self.upstream_pair()
            file = upstream / "skills/engineering/implement-spec/SKILL.md"
            with file.open("a") as entry:
                entry.write("\nPrefer the verified integration branch.\n")
            local_git(upstream, "add", ".")
            local_git(upstream, "commit", "-qm", "Revise the coordinator skill")
            candidate = self.root / "candidate"
            status, report = self.proposal(upstream, prior, candidate)
            self.assertEqual(status, 0, report)
        a = json.loads((prior / LOCK).read_text())
        b = json.loads((candidate / LOCK).read_text())
        self.assertNotEqual(a["revision"], b["revision"])
        path = self.configure_tracker()
        config = path.read_bytes()
        def install(source, lock, archived=None):
            if archived:
                (self.checkout / ".agents").rename(self.root / archived)
            isolated = self.root / "discovery"
            isolated.mkdir(exist_ok=True)
            runner = (
                "import runpy, sys; from pathlib import Path; "
                "discovery_root = Path(sys.argv.pop(1)); "
                "Path.home = classmethod(lambda cls: discovery_root); "
                "runpy.run_path(sys.argv.pop(1), run_name='__main__')"
            )
            env = dict(os.environ)
            env.pop("CODEX_HOME", None)
            subprocess.run([sys.executable, "-B", "-c", runner, isolated, source / "scripts/install_codex.py"],
                           cwd=self.checkout, env=env, check=True, capture_output=True)
            self.assertEqual(path.read_bytes(), config)
            # Historical source checkouts use the installer that shipped with them.
            installed = project_installation(self.checkout) or legacy_installation(self.checkout)
            self.assertEqual(installed.record["lock"], lock)
            return installed.skill_dir / "scripts"

        def prepare():
            result = subprocess.run(
                [sys.executable, "-B", scripts / "afk.py", "prepare",
                 "--checkout", self.checkout, "--plan", self.plan_file],
                check=True, capture_output=True, text=True,
            )
            return json.loads(result.stdout)

        scripts = install(prior, a)
        self.assertEqual(prepare()["definition"]["execution"]["upstream_revision"], a["revision"])
        scripts = install(candidate, b, "verified-install")
        prepared = prepare()
        self.assertEqual(prepared["definition"]["execution"]["upstream_revision"], b["revision"])
        self.approval = prepared["approval_sha256"]
        self.invoke("after-integration", -signal.SIGKILL, scripts=scripts)
        interrupted = self.read_state()
        first_commit, = self.moves()
        self.assertEqual(interrupted["tickets"]["a"]["attempts"][0]["phase"], "pending_integration")
        scripts = install(prior, a, "candidate-install")

        # Inspect the installed CLI's real selection at the exec boundary. The same
        # retained executable is then driven via the deterministic test adapter.
        selector = (
            "import json, os, runpy, sys; entry = sys.argv[1]; sys.argv = sys.argv[1:]; "
            "sys.path.insert(0, os.path.dirname(entry)); "
            "os.execv = lambda executable, argv: sys.exit(json.dumps(argv)); "
            "os.execve = lambda executable, argv, env: sys.exit(json.dumps(argv)); "
            "runpy.run_path(entry, run_name='__main__')"
        )
        selected = subprocess.run(
            [sys.executable, "-B", "-c", selector, scripts / "afk.py", "resume",
             "--checkout", self.checkout, "--plan", self.plan_file, "--approval", self.approval],
            text=True, capture_output=True,
        )
        self.assertEqual(selected.returncode, 1)
        retained = self.run_dir / "execution/software-os/scripts"
        self.assertEqual(json.loads(selected.stderr)[4], str(retained / "afk.py"))
        done = self.invoke("resume-final", scripts=retained)
        self.assertEqual(done["status"], "tickets_verified")
        self.assertEqual(done["definition"], prepared["definition"])
        self.assertEqual(done["approval_sha256"], self.approval)
        self.assertEqual(done["run_id"], interrupted["run_id"])
        self.assertEqual(done["tickets"]["a"]["accepted_commit"], first_commit)
        self.assertEqual(done["tickets"]["a"]["attempts"][0]["integrated_checks"]["revision"], first_commit)
        self.assertEqual(self.starts()[1], ["b", 1, first_commit])
        self.assertEqual([len(ticket["attempts"]) for ticket in done["tickets"].values()], [1, 1, 1])
        result = json.loads(Path(done["handback"]["handback"]).read_text())
        final = result["integration_sha"]
        verification = result["verification"]
        self.assertEqual(result["status"], "verified")
        self.assertEqual(final, self.moves()[-1])
        self.assertEqual(verification["checks"]["revision"], final)
        self.assertEqual(verification["checks"]["checks"][0]["exit_code"], 0)
        self.assertEqual(verification["review"]["revision"], final)
        self.assertEqual(self.invoke("resume-final", scripts=retained), done)
        self.assertEqual(local_git(self.checkout, "rev-parse", "main"), self.base)
        receipt = os.environ.get("SOFTWARE_OS_ROLLBACK_RECEIPT")
        if receipt:
            Path(receipt).write_text(json.dumps({
                "prior_pin": a["revision"], "approved_candidate_pin": b["revision"],
                "approval": self.approval, "run_id": done["run_id"],
                "interrupted_commit": first_commit, "verified_commits": self.moves(),
                "attempts": [len(ticket["attempts"]) for ticket in done["tickets"].values()],
                "project_config_sha256": hashlib.sha256(config).hexdigest(), "status": result["status"],
                "final_revision": final, "independent_check_exit": verification["checks"]["checks"][0]["exit_code"],
            }, indent=2) + "\n")


if __name__ == "__main__":
    unittest.main()
