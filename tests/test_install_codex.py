import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
VENDOR = ROOT / "vendor" / "mattpocock-skills"
LOCK = json.loads(VENDOR.with_suffix(".lock.json").read_text())


class InstallCodexTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        scratch_root = Path(scratch.name).resolve()
        self.scratch = scratch_root
        self.project = scratch_root / "project"
        self.project.mkdir()
        self.home = scratch_root / "home"
        self.home.mkdir()
        self.launch = self.project / "src"
        self.launch.mkdir()
        self.skills = self.project / ".agents" / "skills"
        self.upstream = self.skills / "software-os-upstream"
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)

    def install(self, *args, directory=None, source=ROOT):
        return self.invoke(source / "scripts/install_codex.py", *args, directory=directory)

    def invoke(self, script, *args, directory=None):
        env = dict(os.environ, HOME=str(self.home), CODEX_HOME=str(self.home / ".codex"))
        return subprocess.run(
            [sys.executable, "-B", script, *args],
            cwd=directory or self.launch, env=env,
            capture_output=True, text=True,
        )

    def copy_upstream(self, name, target):
        shutil.copytree(VENDOR / LOCK["skills"][name]["path"], target)
        return target

    def status(self, *args, directory=None):
        result = self.install("status", "--json", *args, directory=directory)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def source_copy(self, *, with_git=True):
        source = self.scratch / "source"
        for name in ("scripts", "skills", "vendor"):
            shutil.copytree(ROOT / name, source / name, ignore=shutil.ignore_patterns("__pycache__"))
        if not with_git:
            return source
        subprocess.run(["git", "init", "-q", source], check=True)
        subprocess.run(["git", "-C", source, "add", "."], check=True)
        subprocess.run([
            "git", "-C", source, "-c", "user.name=Software OS Fixture",
            "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
            "-c", "core.hooksPath=.git/disabled-hooks", "commit", "-qm", "Source fixture",
        ], check=True)
        return source

    def test_copied_install_preserves_all_pinned_files_and_repeats(self):
        first = self.install()
        self.assertEqual(first.returncode, 0, first.stderr)
        active = self.status()["effective"]
        self.assertEqual((active["scope"], active["mode"]), ("project", "stable"))
        generation = Path(active["path"])
        self.assertTrue(generation.is_relative_to(self.project))
        record = json.loads((generation / "installation.json").read_text())
        self.assertEqual(record["lock"], LOCK)
        self.assertIn("launcher/resolve.py", record["owned_files"])
        for path in (*record["paths"].values(), *record["owned_files"], record["license"]):
            self.assertFalse(Path(path).is_absolute())
        upstream = generation / "software-os-upstream"
        self.assertFalse((generation / "software-os").is_symlink())
        self.assertEqual((upstream / "LICENSE").read_bytes(), (VENDOR / "LICENSE").read_bytes())
        self.assertSetEqual(
            {path.name for path in upstream.iterdir() if path.is_dir()}, set(LOCK["skills"])
        )
        for name, spec in LOCK["skills"].items():
            source = VENDOR / spec["path"]
            expected = {
                path.relative_to(source): path.read_bytes()
                for path in source.rglob("*") if path.is_file()
            }
            target = upstream / name
            installed = {
                path.relative_to(target): path.read_bytes()
                for path in target.rglob("*") if path.is_file()
            }
            self.assertEqual(installed, expected, name)
        repeated = self.install()
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertEqual(self.status()["effective"], active)

    def test_scope_selection_and_stable_copy_survive_checkout_move(self):
        source = self.source_copy()
        source_entry = source / "skills/software-os/SKILL.md"
        outside = self.scratch / "outside"
        outside.mkdir()
        global_install = self.install("install", "--global", directory=outside, source=source)
        self.assertEqual(global_install.returncode, 0, global_install.stderr)
        global_status = self.status(directory=outside)["effective"]
        self.assertEqual(global_status["scope"], "global")
        self.assertEqual(self.status()["effective"], global_status)

        original = source_entry.read_bytes()
        edited = original + b"\nProject fixture content.\n"
        source_entry.write_bytes(edited)
        project_install = self.install("install", "--project", source=source)
        self.assertEqual(project_install.returncode, 0, project_install.stderr)
        source.rename(self.scratch / "moved-source")

        here = self.status()
        project_status = here["effective"]
        self.assertEqual(project_status["scope"], "project")
        self.assertRegex(project_status["revision"], r"^[a-f0-9]{40}(?:[a-f0-9]{24})?$")
        self.assertEqual(project_status["revision"], global_status["revision"])
        self.assertNotEqual(project_status["content_sha256"], global_status["content_sha256"])
        self.assertEqual(here["global_fallback"], global_status)
        self.assertEqual(self.status("--global")["effective"], global_status)
        for status, contents in ((global_status, original), (project_status, edited)):
            installed = Path(status["path"]) / "software-os"
            self.assertEqual((installed / "SKILL.md").read_bytes(), contents)
            run = subprocess.run([sys.executable, "-B", installed / "scripts/afk.py", "--help"],
                                 capture_output=True, text=True, cwd=outside)
            self.assertEqual(run.returncode, 0, run.stderr)

        launchers = [base / ".agents/skills/software-os-managed" for base in (self.home, self.project)]
        for launcher in launchers:
            self.assertTrue(launcher.is_symlink())
            self.assertFalse(Path(os.readlink(launcher)).is_absolute())
            receipt = self.invoke(launcher / "resolve.py")
            self.assertEqual(receipt.returncode, 0, receipt.stderr)
            selected = json.loads(receipt.stdout)
            self.assertEqual(selected["entry"], str(Path(project_status["path"]) / "software-os/SKILL.md"))
            self.assertEqual(selected["content_sha256"], project_status["content_sha256"])
        outside_receipt = self.invoke(launchers[0] / "resolve.py", directory=outside)
        self.assertEqual(outside_receipt.returncode, 0, outside_receipt.stderr)
        self.assertEqual(json.loads(outside_receipt.stdout)["content_sha256"], global_status["content_sha256"])

    def test_invalid_upstream_pin_leaves_no_active_copy_and_can_be_retried(self):
        source = self.source_copy()
        license_path = source / "vendor/mattpocock-skills/LICENSE"
        original = license_path.read_bytes()
        license_path.write_bytes(b"Modified upstream license\n")
        invalid = self.install("install", "--global", source=source)
        self.assertEqual(invalid.returncode, 1)
        self.assertIn("Pinned upstream license differs", invalid.stderr)
        self.assertIsNone(self.status()["effective"])
        self.assertFalse((self.home / ".agents/skills").exists())

        license_path.write_bytes(original)
        retry = self.install("install", "--global", source=source)
        self.assertEqual(retry.returncode, 0, retry.stderr)
        self.assertEqual(self.status()["effective"]["scope"], "global")

    def test_source_export_without_git_has_a_content_identity(self):
        source = self.source_copy(with_git=False)
        installed = self.install("install", "--project", source=source)
        self.assertEqual(installed.returncode, 0, installed.stderr)
        active = self.status()["effective"]
        self.assertIsNone(active["revision"])
        self.assertRegex(active["content_sha256"], r"^[a-f0-9]{64}$")

    def test_rejects_global_editable_mode_before_installation(self):
        result = self.install("install", "--global", "--editable")
        self.assertEqual(result.returncode, 2)
        self.assertIn("--editable requires --project", result.stderr)
        self.assertEqual(list(self.home.iterdir()), [])
        self.assertFalse(self.skills.exists())

    def test_matching_renamed_skill_and_development_link_are_reused(self):
        personal = self.home / ".agents" / "skills"
        matching = self.copy_upstream("tdd", personal / "pinned-tdd")
        (personal / "software-os").symlink_to(ROOT / "skills" / "software-os")
        result = self.install("--link")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn(f"Using installed tdd at {matching.resolve()}", result.stdout)
        self.assertFalse((self.upstream / "tdd").exists())
        self.assertFalse((self.skills / "software-os").exists())
        self.assertTrue((self.upstream / "domain-modeling").is_symlink())
        self.assertTrue((self.upstream / "domain-modeling" / "ADR-FORMAT.md").is_file())
        resolved = json.loads((self.upstream / "software-os-resolution.json").read_text())
        self.assertEqual(resolved["lock"], LOCK)
        self.assertEqual(resolved["paths"]["tdd"], str(matching))

    def test_preserves_an_unrelated_legacy_resolution_path(self):
        self.upstream.mkdir(parents=True)
        path = self.upstream / "software-os-resolution.json"
        path.write_text('{"owner": "project"}\n')
        result = self.install()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(path.read_text(), '{"owner": "project"}\n')
        self.assertEqual(list(self.upstream.iterdir()), [path])
        self.assertFalse((self.skills / "software-os").exists())

    def test_stable_install_preserves_unrelated_same_name_skills(self):
        existing = self.skills / "software-os"
        existing.mkdir(parents=True)
        entry = existing / "SKILL.md"
        entry.write_text("---\nname: software-os\ndescription: Project skill\n---\nProject procedure.\n")
        upstream = self.copy_upstream("tdd", self.launch / ".agents" / "skills" / "other-tdd")
        document = upstream / "tests.md"
        document.write_text("User edits\n")
        before = entry.read_bytes()
        result = self.install("install", "--project")
        self.assertEqual(result.returncode, 0, result.stderr)
        active = Path(self.status()["effective"]["path"])
        self.assertEqual(entry.read_bytes(), before)
        self.assertEqual(document.read_text(), "User edits\n")
        self.assertNotEqual((active / "software-os/SKILL.md").read_bytes(), before)
        self.assertNotEqual((active / "software-os-upstream/tdd/tests.md").read_bytes(), document.read_bytes())


if __name__ == "__main__":
    unittest.main()
