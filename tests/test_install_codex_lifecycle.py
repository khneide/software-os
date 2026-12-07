from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
from time import monotonic, sleep
import unittest


ROOT = Path(__file__).resolve().parents[1]
SOURCE_ENTRY = Path("skills/software-os/SKILL.md")
MANAGED = Path(".agents/software-os")
LAUNCHER = Path(".agents/skills/software-os-managed")


class InstallationLifecycleTests(unittest.TestCase):
    def setUp(self):
        scratch = tempfile.TemporaryDirectory()
        self.addCleanup(scratch.cleanup)
        self.scratch = Path(scratch.name).resolve()
        self.home = self.scratch / "home"
        self.home.mkdir()
        self.project = self.worktree("project")
        self.other = self.worktree("other")
        self.launch = self.project / "nested"
        self.launch.mkdir()
        self.source = self.scratch / "source"
        for name in ("scripts", "skills", "vendor"):
            shutil.copytree(ROOT / name, self.source / name, ignore=shutil.ignore_patterns("__pycache__"))
        self.env = {**os.environ, "HOME": str(self.home), "CODEX_HOME": str(self.home / ".codex")}

    def worktree(self, name):
        checkout = self.scratch / name
        subprocess.run(["git", "init", "-q", checkout], check=True)
        return checkout

    def invoke(self, *args, directory=None, input_text="", success=True):
        result = subprocess.run(
            [sys.executable, "-B", self.source / "scripts/install_codex.py", *args],
            cwd=directory or self.launch, env=self.env, input=input_text, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0 if success else 1, result.stdout + result.stderr)
        return result

    def status(self, directory=None, scope=None):
        args = ["status", "--json"]
        if scope:
            args.append(f"--{scope}")
        return json.loads(self.invoke(*args, directory=directory).stdout)["effective"]

    def resolver(self, launcher, directory=None):
        result = subprocess.run(
            [sys.executable, "-B", launcher / "resolve.py"],
            cwd=directory or self.launch, env=self.env, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def change_bundle(self, marker):
        entry = self.source / SOURCE_ENTRY
        entry.write_text(entry.read_text() + f"\n{marker}\n")
        lock_path = self.source / "vendor/mattpocock-skills.lock.json"
        lock = json.loads(lock_path.read_text())
        vendor = self.source / "vendor/mattpocock-skills" / lock["skills"]["tdd"]["path"]
        upstream = vendor / "SKILL.md"
        upstream.write_text(upstream.read_text() + f"\n{marker}\n")
        contents = {path.relative_to(vendor).as_posix(): sha256(path.read_bytes()).hexdigest()
                    for path in vendor.rglob("*") if path.is_file()}
        lock["skills"]["tdd"]["sha256"] = sha256(json.dumps(contents, sort_keys=True).encode()).hexdigest()
        lock_path.write_text(json.dumps(lock))

    def start_activation(self, action):
        signal_path = self.scratch / "activation"
        continue_path = self.scratch / "activate"
        script = """
from pathlib import Path
import sys
from time import sleep

source, signal, proceed, action = sys.argv[1:]
sys.path.insert(0, source + "/scripts")
import install_codex

replace = Path.replace
def intercept(path, destination):
    if path.name == "current":
        if action == "wait-after":
            result = replace(path, destination)
        Path(signal).touch()
        if action == "raise":
            raise OSError("Injected activation failure")
        while not Path(proceed).exists():
            sleep(0.01)
        if action == "wait-after":
            return result
    return replace(path, destination)

Path.replace = intercept
sys.argv = ["install_codex.py", "upgrade", "--project"]
install_codex.main()
"""
        process = subprocess.Popen(
            [sys.executable, "-B", "-c", script, self.source, signal_path, continue_path, action],
            cwd=self.launch, env=self.env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.addCleanup(self.stop_process, process)
        deadline = monotonic() + 10
        while not signal_path.exists() and process.poll() is None and monotonic() < deadline:
            sleep(0.01)
        if not signal_path.exists():
            self.fail(self.stop_process(process))
        return process, continue_path

    @staticmethod
    def stop_process(process):
        if process.poll() is None:
            process.kill()
        return process.communicate(timeout=10)

    def assert_bundle(self, launcher, details, *, marker=None, directory=None):
        resolved = self.resolver(launcher, directory=directory)
        self.assertEqual(resolved["content_sha256"], details["content_sha256"])
        self.assertEqual(resolved["scope"], details["scope"])
        if marker:
            self.assertIn(marker, Path(resolved["entry"]).read_text())
            self.assertIn(marker, (Path(resolved["upstream_paths"]["tdd"]) / "SKILL.md").read_text())

    def test_failed_activation_leaves_previous_bundle_intact_and_retries(self):
        self.invoke("install", "--project")
        previous = self.status()
        self.change_bundle("Upgrade B")
        project_launcher = self.project / LAUNCHER
        scratch = self.project / MANAGED
        process, _ = self.start_activation("raise")
        _, error = process.communicate(timeout=10)
        self.assertEqual(process.returncode, 1, error)
        self.assertIn("Injected activation failure", error)
        self.assertEqual(self.status(), previous)
        self.assert_bundle(project_launcher, previous)
        self.assertEqual(list(scratch.glob(".install-*")), [])
        self.assertEqual(list((scratch / "releases").iterdir()), [Path(previous["path"])])

        result = self.invoke("upgrade", "--project")
        upgraded = self.status()
        self.assertIn(previous["content_sha256"], result.stdout)
        self.assertIn(upgraded["content_sha256"], result.stdout)
        self.assertNotEqual(previous["content_sha256"], upgraded["content_sha256"])
        self.assert_bundle(project_launcher, upgraded, marker="Upgrade B")
        self.assertTrue(Path(previous["path"]).is_dir())
        self.invoke("upgrade", "--project")
        self.assertEqual(self.status(), upgraded)

    def test_interrupted_activation_removes_abandoned_candidate_on_retry(self):
        self.invoke("install", "--project")
        previous = self.status()
        self.change_bundle("Interrupted B")
        root = self.project / MANAGED
        process, _ = self.start_activation("wait")
        stage, = root.glob(".install-*")
        abandoned = root / "releases" / stage.name.removeprefix(".install-")
        self.assertTrue(abandoned.is_dir())
        self.assertEqual(self.status(), previous)
        process.kill()
        process.communicate(timeout=10)

        self.invoke("upgrade", "--project")
        self.assertFalse(abandoned.exists())
        self.assertFalse(stage.exists())
        self.assert_bundle(self.project / LAUNCHER, self.status(), marker="Interrupted B")

    def test_interruption_after_activation_keeps_the_committed_generation(self):
        self.invoke("install", "--project")
        self.change_bundle("Committed B")
        root = self.project / MANAGED
        process, _ = self.start_activation("wait-after")
        stage, = root.glob(".install-*")
        committed = self.status()
        self.assert_bundle(self.project / LAUNCHER, committed, marker="Committed B")
        process.kill()
        process.communicate(timeout=10)

        self.invoke("upgrade", "--project")
        self.assertFalse(stage.exists())
        self.assertEqual(self.status(), committed)

    def test_overlapping_upgrade_and_uninstall_serialize_within_scope(self):
        self.invoke("install", "--project")
        previous = self.status()
        self.change_bundle("Concurrent B")
        upgrade, proceed = self.start_activation("wait")
        uninstall = subprocess.Popen(
            [sys.executable, "-B", self.source / "scripts/install_codex.py", "uninstall", "--project"],
            cwd=self.launch, env=self.env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
        )
        self.addCleanup(self.stop_process, uninstall)
        with self.assertRaises(subprocess.TimeoutExpired):
            uninstall.wait(timeout=0.25)
        self.assertEqual(self.status(), previous)
        self.invoke("install", "--global", directory=self.scratch)
        fallback = self.status(scope="global")
        proceed.touch()
        _, upgrade_error = upgrade.communicate(timeout=10)
        output, uninstall_error = uninstall.communicate(timeout=10)
        self.assertEqual(upgrade.returncode, 0, upgrade_error)
        self.assertEqual(uninstall.returncode, 0, uninstall_error)
        self.assertIn(fallback["content_sha256"], output)
        self.assertEqual(self.status(), fallback)
        self.assertFalse((self.project / LAUNCHER).is_symlink())
        self.assertFalse((self.project / MANAGED / "releases").exists())

    def install_both(self):
        self.invoke("install", "--global", directory=self.scratch)
        self.change_bundle("Project B")
        self.invoke("install", "--project")
        project = self.status()
        self.change_bundle("Global C")
        self.invoke("upgrade", "--global", directory=self.scratch)
        global_installation = self.status(directory=self.other)
        self.assertEqual(self.status(), project)
        self.assert_bundle(self.project / LAUNCHER, project)
        self.assert_bundle(self.home / LAUNCHER, global_installation, marker="Global C", directory=self.other)
        return project, global_installation

    def test_project_then_global_uninstall_preserves_independent_skill(self):
        _, global_installation = self.install_both()
        independent = self.project / ".agents/skills/independent-tdd/SKILL.md"
        independent.parent.mkdir()
        independent.write_text("---\nname: tdd\n---\nIndependent instructions.\n")

        output = self.invoke("uninstall", "--project").stdout
        self.assertIn(global_installation["content_sha256"], output)
        self.assertEqual(self.status(), global_installation)
        output = self.invoke("uninstall", "--project").stdout
        self.assertIn("already absent", output)
        self.invoke("uninstall", "--global", directory=self.scratch)
        self.assertIsNone(self.status())
        self.assertIsNone(self.status(directory=self.other))
        self.assertIn("Independent instructions.", independent.read_text())
        self.assertFalse((self.home / MANAGED / "releases").exists())

    def test_global_then_project_uninstall_keeps_project_until_removed(self):
        project, _ = self.install_both()
        output = self.invoke("uninstall", "--global").stdout
        self.assertIn(project["content_sha256"], output)
        self.assertEqual(self.status(), project)
        self.assert_bundle(self.project / LAUNCHER, project, marker="Project B")
        self.assertIsNone(self.status(directory=self.other))
        self.assertIn("Effective installation is absent", self.invoke("uninstall", "--project").stdout)
        self.assertIsNone(self.status())

    def test_uninstall_preserves_modified_files_and_foreign_symlinks(self):
        self.invoke("install", "--project")
        release = Path(self.status()["path"])
        edited = release / "software-os/SKILL.md"
        edited.write_text("Locally edited entry\n")
        upstream = release / "software-os-upstream/tdd"
        outside = self.scratch / "independent-tdd"
        upstream.rename(outside)
        upstream.symlink_to(outside, target_is_directory=True)
        original = (outside / "SKILL.md").read_bytes()
        added = release / "owner.txt"
        added.write_text("Extra file\n")
        self.assertIn(str(release), self.invoke("uninstall", "--project").stdout)
        self.assertIsNone(self.status())
        self.assertEqual(edited.read_text(), "Locally edited entry\n")
        self.assertEqual(added.read_text(), "Extra file\n")
        self.assertTrue(upstream.is_symlink())
        self.assertEqual((outside / "SKILL.md").read_bytes(), original)
        self.assertFalse((release / "launcher/SKILL.md").exists())

    def enroll(self, document):
        result = subprocess.run(
            [sys.executable, "-B", self.source / "skills/software-os/scripts/enrollment.py", "enable"],
            cwd=self.launch, env=self.env, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return document.read_bytes()

    def test_enrollment_offer_preserves_owner_text_and_detects_edits(self):
        doc = self.project / "AGENTS.md"
        doc.write_bytes(b"Owner instructions\r\n")
        enrolled = self.enroll(doc) + b"Owner footer\r\n"
        doc.write_bytes(enrolled)
        self.invoke("install", "--project")
        output = self.invoke("uninstall", "--project", input_text="n\n").stdout
        self.assertIn("Remove the managed Software OS section", output)
        self.assertEqual(doc.read_bytes(), enrolled)
        self.invoke("uninstall", "--project", "--remove-enrollment")
        self.assertEqual(doc.read_bytes(), b"Owner instructions\r\nOwner footer\r\n")

        edited = self.enroll(doc).replace(b"## Software OS", b"## Owner edit")
        doc.write_bytes(edited)
        self.invoke("install", "--project")
        result = self.invoke("uninstall", "--project", "--remove-enrollment")
        self.assertIn("has local edits", result.stdout + result.stderr)
        self.assertEqual(doc.read_bytes(), edited)
        self.assertIsNone(self.status())

    def test_enrollment_with_global_fallback_stays_enabled(self):
        self.install_both()
        doc = self.project / "AGENTS.md"
        enrolled = self.enroll(doc)
        self.invoke("uninstall", "--project", "--remove-enrollment")
        self.assertEqual(doc.read_bytes(), enrolled)

    def test_older_uninstaller_uses_the_exiting_bundles_enrollment_template(self):
        older = self.source
        newer = self.scratch / "newer-source"
        shutil.copytree(older, newer)
        template = newer / "skills/software-os/assets/enrollment.md"
        header, body = template.read_bytes().split(b"\n", 1)
        revision = int(header.removeprefix(b"<!-- revision ").removesuffix(b" -->"))
        template.write_bytes(b"<!-- revision %d -->\n" % (revision + 1) + body + b"New enrollment wording.\n")
        self.source = newer
        doc = self.project / "AGENTS.md"
        doc.write_bytes(b"Owner instructions\n")
        self.assertIn(b"New enrollment wording.", self.enroll(doc))
        self.invoke("install", "--project")

        self.source = older
        self.invoke("uninstall", "--project", "--remove-enrollment")
        self.assertEqual(doc.read_bytes(), b"Owner instructions\n")

    def test_editable_upgrade_reports_checkout_and_removal_handles_missing_source(self):
        subprocess.run(["git", "init", "-q", self.source], check=True)
        subprocess.run([
            "git", "-C", self.source, "-c", "user.name=Software OS Fixture",
            "-c", "user.email=fixture@example.invalid", "-c", "commit.gpgsign=false",
            "-c", "core.hooksPath=.git/disabled-hooks", "commit", "--allow-empty", "-qm", "Fixture source",
        ], check=True)
        self.invoke("install", "--project", "--editable")
        previous = self.status()
        result = self.invoke("upgrade", "--project")
        self.assertIn(str(self.source), result.stdout)
        self.assertEqual(self.status(), previous)
        moved = self.scratch / "moved-source"
        self.source.rename(moved)
        self.source = moved
        self.invoke("uninstall", "--project")
        self.assertIsNone(self.status())
        self.assertTrue((moved / SOURCE_ENTRY).is_file())


if __name__ == "__main__":
    unittest.main()
