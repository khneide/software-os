import hashlib
import json
from pathlib import Path
import runpy
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
PACKAGE = ROOT / "skills" / "software-os"
FIXTURES = ROOT / "docs" / "fixtures"
BASE_SHA = "04ddd5d901c44c436d2c614ab8f49b1f75b7e275"


class AfkPreflightTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name).resolve()
        self.repo = self.root / "equipment"
        subprocess.run(["git", "init", "-q", "--object-format=sha1", "-b", "main", self.repo], check=True)
        self.git(
            "-c", "user.name=Software OS Pilot", "-c", "user.email=software-os-pilot@example.invalid",
            "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", "am",
            "--committer-date-is-author-date", FIXTURES / "v3-equipment-baseline.patch",
        )
        self.assertEqual(self.git("rev-parse", "HEAD").strip(), BASE_SHA)
        self.package = self.repo / ".agents/skills/software-os"
        shutil.copytree(PACKAGE, self.package)
        self.fixture = self.repo / ".scratch/v3-equipment"
        shutil.copytree(FIXTURES / "v3-equipment", self.fixture)
        self.run_dir = self.root / "run"
        self.plan_file = self.root / "plan.json"
        self.plan = {
            "checkout": str(self.repo),
            "base_ref": "refs/heads/main",
            "base_sha": BASE_SHA,
            "spec": ".scratch/v3-equipment/spec.md",
            "tickets": [str(path.relative_to(self.repo)) for path in sorted(self.fixture.glob("issues/*.md"))],
            "checks": [["sh", "./ci/check.sh"]],
            "integration_ref": "refs/heads/v3-pilot/integration",
            "ticket_ref_prefix": "refs/heads/v3-pilot/tickets",
            "run_dir": str(self.run_dir),
            "limits": {"attempts_per_ticket": 2, "runtime_seconds": 1800},
        }
        self.refs = self.git("show-ref")
        self.worktrees = self.git("worktree", "list", "--porcelain")

    def git(self, *arguments):
        return subprocess.check_output(["git", "-C", self.repo, *arguments], text=True)

    def invoke(self, action, *arguments, checkout=None, error=None):
        self.plan_file.write_text(json.dumps(self.plan), encoding="utf-8")
        result = subprocess.run(
            [sys.executable, self.package / "scripts/afk.py", action, "--checkout",
             checkout or self.repo, "--plan", self.plan_file, *arguments],
            capture_output=True, text=True,
        )
        self.assertEqual(self.git("show-ref"), self.refs)
        self.assertEqual(self.git("worktree", "list", "--porcelain"), self.worktrees)
        self.assertFalse(self.run_dir.exists())
        if error is not None:
            self.assertNotEqual(result.returncode, 0, result.stdout)
            self.assertIn(error, result.stderr)
            self.assertEqual(result.stdout, "")
            return None
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_installed_preflight_pins_the_exact_pilot_and_is_read_only(self):
        draft = self.invoke("prepare")
        self.assertEqual(draft["status"], "approval_required")
        approved = self.invoke("preflight", "--approval", draft["approval_sha256"])
        self.assertEqual(approved["definition"], draft["definition"])
        self.assertEqual(approved["status"], "preflight_passed")
        self.assertIn("only read the inputs", approved["message"])
        self.assertEqual(self.invoke("preflight", "--approval", draft["approval_sha256"]), approved)
        definition = approved["definition"]
        for field in ("checkout", "base_ref", "base_sha", "integration_ref", "ticket_ref_prefix", "limits"):
            self.assertEqual(definition[field], self.plan[field])
        self.assertEqual(definition["checks"], [[shutil.which("sh"), "./ci/check.sh"]])
        self.assertEqual(definition["artifact_dir"], str(self.run_dir / "artifacts"))
        self.assertEqual(definition["worktree_root"], str(self.run_dir / "worktrees"))
        self.assertFalse(definition["permissions"]["remote_writes"])
        self.assertFalse(definition["permissions"]["deployments"])
        a, b, c = definition["tickets"]
        self.assertEqual([a["depends_on"], b["depends_on"], c["depends_on"]], [[], [a["id"]], []])
        for artifact in [definition["spec"], a, b, c]:
            raw = (self.repo / artifact["path"]).read_bytes()
            self.assertEqual(artifact["sha256"], hashlib.sha256(raw).hexdigest())
            self.assertEqual(artifact["markdown"].encode(), raw)
        self.assertIn("prints `1` and exits 0", b["acceptance"])

    def test_missing_or_stale_approval_fails_before_any_write(self):
        self.invoke("preflight", error="Missing owner approval")
        digest = self.invoke("prepare")["approval_sha256"]
        for name in [self.plan["spec"], *self.plan["tickets"]]:
            with self.subTest(name=name):
                path = self.repo / name
                original = path.read_bytes()
                # Change exact source bytes without altering the dependency graph.
                path.write_bytes(b"\n" + original)
                self.invoke("preflight", "--approval", digest, error="Stale or mismatched approval")
                path.write_bytes(original)
        self.plan["limits"]["attempts_per_ticket"] += 1
        self.invoke("preflight", "--approval", digest, error="Stale or mismatched approval")

    def test_public_launch_and_resume_reject_missing_or_stale_approval(self):
        for action in ("launch", "resume"):
            with self.subTest(action=action):
                self.invoke(action, error="Missing owner approval")
                self.invoke(action, "--approval", "0" * 64, error="Stale or mismatched approval")

    def test_checkout_and_starting_revision_must_match(self):
        digest = self.invoke("prepare")["approval_sha256"]
        self.invoke("preflight", "--approval", digest, checkout=self.root, error="Target checkout mismatch")
        self.plan["base_sha"] = "0" * 40
        self.invoke("preflight", "--approval", digest, error="Starting revision")

    def test_destinations_cannot_overlap_existing_worktrees_or_protected_refs(self):
        self.plan["integration_ref"] = "refs/heads/MAIN"
        self.invoke("prepare", error="overlap the approved base branch")
        self.plan["integration_ref"] = self.plan["ticket_ref_prefix"] + "/nested"
        self.invoke("prepare", error="Integration branch and ticket ref prefix overlap")
        self.plan["integration_ref"] = "refs/heads/v3-pilot/integration"
        self.git("branch", "--", "v3-pilot/integration")
        self.refs = self.git("show-ref")
        self.invoke("prepare", error="overlaps existing branch")
        self.git("branch", "-d", "--", "v3-pilot/integration")
        self.refs = self.git("show-ref")
        self.plan["run_dir"] = str(self.repo / "untracked")
        self.invoke("prepare", error="separate from registered worktrees")
        self.assertFalse((self.repo / "untracked").exists())

    def test_unknown_prerequisites_and_dependency_cycles_fail(self):
        a, b, _ = (self.repo / name for name in self.plan["tickets"])
        original = a.read_text(encoding="utf-8")
        a.write_text(original.replace("None.", "[Missing](04-missing.md)"), encoding="utf-8")
        self.invoke("prepare", error="Unknown dependency")
        a.write_text(original.replace("None.", f"[B]({b.name})"), encoding="utf-8")
        self.invoke("prepare", error="Dependency cycle")

    def test_symlinked_input_is_rejected(self):
        outside = self.root / "spec.md"
        spec = self.repo / self.plan["spec"]
        spec.rename(outside)
        spec.symlink_to(outside)
        self.invoke("prepare", error="ordinary file within the checkout")

    def test_preflight_binds_a_check_but_does_not_execute_it(self):
        sentinel = self.root / "ran-check"
        self.plan["checks"] = [["sh", "-c", 'touch "$1"', "check", str(sentinel)]]
        digest = self.invoke("prepare")["approval_sha256"]
        self.invoke("preflight", "--approval", digest)
        self.assertFalse(sentinel.exists())
        self.plan["checks"][0][-1] += "-other"
        self.invoke("preflight", "--approval", digest, error="Stale or mismatched approval")

    def test_definition_can_be_resolved_after_run_destinations_exist(self):
        draft = self.invoke("prepare")
        self.run_dir.mkdir()
        self.git("branch", "--", "v3-pilot/integration")
        self.git("worktree", "add", "--quiet", "--detach", self.run_dir / "worktrees/attempt", BASE_SHA)
        afk = runpy.run_path(str(self.package / "scripts/afk.py"))
        resolved = afk["resolve_definition"](self.repo, self.plan_file)
        self.assertEqual(resolved, draft["definition"])
        afk["verify_approval"](resolved, draft["approval_sha256"])
        with self.assertRaises(afk["PreflightError"]):
            afk["prepare"](self.repo, self.plan_file)
