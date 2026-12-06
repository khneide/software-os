import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
INSTALLER = ROOT / "scripts" / "install_codex.py"
VENDOR = ROOT / "vendor" / "mattpocock-skills"
LOCK = json.loads(VENDOR.with_suffix(".lock.json").read_text())


class InstallCodexTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        scratch_root = Path(scratch.name).resolve()
        self.project = scratch_root / "project"
        self.project.mkdir()
        self.home = scratch_root / "home"
        self.home.mkdir()
        self.launch = self.project / "src"
        self.launch.mkdir()
        self.skills = self.project / ".agents" / "skills"
        self.upstream = self.skills / "software-os-upstream"
        subprocess.run(["git", "init", "-q", str(self.project)], check=True)

    def install(self, *args):
        env = dict(os.environ, HOME=str(self.home), CODEX_HOME=str(self.home / ".codex"))
        return subprocess.run(
            [sys.executable, str(INSTALLER), *args], cwd=self.launch, env=env,
            capture_output=True, text=True,
        )

    def copy_upstream(self, name, target):
        shutil.copytree(VENDOR / LOCK["skills"][name]["path"], target)
        return target

    def test_copied_install_preserves_all_pinned_files_and_reports_reuse(self):
        first = self.install()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertFalse((self.skills / "software-os").is_symlink())
        self.assertTrue((self.skills / "software-os" / "references/tdd/guide.md").is_file())
        self.assertEqual((self.upstream / "LICENSE").read_bytes(), (VENDOR / "LICENSE").read_bytes())
        self.assertSetEqual(
            {path.name for path in self.upstream.iterdir() if path.is_dir()}, set(LOCK["skills"])
        )
        for name, spec in LOCK["skills"].items():
            source = VENDOR / spec["path"]
            expected = {
                path.relative_to(source): path.read_bytes()
                for path in source.rglob("*") if path.is_file()
            }
            target = self.upstream / name
            installed = {
                path.relative_to(target): path.read_bytes()
                for path in target.rglob("*") if path.is_file()
            }
            self.assertEqual(installed, expected, name)
        repeated = self.install()
        self.assertEqual(repeated.returncode, 0, repeated.stderr)
        self.assertNotIn("Installed ", repeated.stdout)
        self.assertIn("Using installed tdd", repeated.stdout)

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

    def test_preserves_an_occupied_resolution_path(self):
        self.upstream.mkdir(parents=True)
        path = self.upstream / "software-os-resolution.json"
        path.write_text('{"owner": "project"}\n')
        result = self.install()
        self.assertEqual(result.returncode, 1)
        self.assertIn(str(path), result.stderr)
        self.assertEqual(path.read_text(), '{"owner": "project"}\n')
        self.assertEqual(list(self.upstream.iterdir()), [path])
        self.assertFalse((self.skills / "software-os").exists())

    def test_conflicting_nested_install_reports_exact_path_and_preserves_files(self):
        existing = self.copy_upstream("tdd", self.launch / ".agents" / "skills" / "other-tdd")
        entry = existing / "SKILL.md"
        entry.write_text(entry.read_text().replace("name: tdd", '"name": "tdd" # personal skill', 1))
        edited = existing / "tests.md"
        edited.write_text("User edits\n")
        result = self.install()
        self.assertEqual(result.returncode, 1)
        self.assertIn(str(existing.resolve()), result.stderr)
        self.assertIn("tdd", result.stderr)
        self.assertEqual(edited.read_text(), "User edits\n")
        self.assertFalse(self.skills.exists())

    def test_duplicate_matching_copies_are_reported_before_install(self):
        project = self.copy_upstream("tdd", self.skills / "tdd")
        personal = self.copy_upstream("tdd", self.home / ".agents" / "skills" / "different-name")
        result = self.install()
        self.assertEqual(result.returncode, 1)
        self.assertIn(str(project.resolve()), result.stderr)
        self.assertIn(str(personal.resolve()), result.stderr)
        self.assertFalse(self.upstream.exists())


if __name__ == "__main__":
    unittest.main()
