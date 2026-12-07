import codecs
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import unittest


PACKAGE = Path(__file__).resolve().parents[1] / "skills" / "software-os"


class EnrollmentTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.repo = Path(temporary.name)
        subprocess.run(["git", "init", "-q", self.repo], check=True)
        self.package = self.repo / ".agents/skills/software-os"
        shutil.copytree(PACKAGE, self.package)
        self.doc = self.repo / "AGENTS.md"
        self.cwd = self.repo / "subdir"
        self.cwd.mkdir()

    def invoke(self, action, success=True):
        result = subprocess.run(
            [sys.executable, self.package / "scripts/enrollment.py", action],
            cwd=self.cwd, capture_output=True, text=True,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return result.stdout if success else result.stderr

    def test_missing_file_and_unenrolled_refresh(self):
        self.invoke("remove")
        self.assertIn("unenrolled", self.invoke("refresh", success=False))
        self.assertFalse(self.doc.exists())
        self.invoke("enable")
        self.assertIn(b"software-os", self.doc.read_bytes())
        self.invoke("remove")
        self.assertFalse(self.doc.exists())
        self.invoke("remove")
        self.assertFalse((self.cwd / "AGENTS.md").exists())

    def test_owner_bytes_modes_and_unchanged_revisions(self):
        owners = (b"", b"owner\n", b"unterminated", b"owner\r\n\r\n",
                  codecs.BOM_UTF8 + b"owner\r\nlast", b"owner\xff\n")
        for owner in owners:
            with self.subTest(owner=owner):
                self.doc.write_bytes(owner)
                self.doc.chmod(0o640)
                self.invoke("enable")
                enrolled = self.doc.read_bytes()
                state = self.doc.stat()
                self.assertEqual(stat.S_IMODE(state.st_mode), 0o640)
                if b"\r\n" in owner:
                    self.assertNotIn(b"\n", enrolled.replace(b"\r\n", b""))
                for action in ("enable", "refresh"):
                    self.invoke(action)
                    self.assertEqual(self.doc.read_bytes(), enrolled)
                    self.assertEqual(self.doc.stat().st_mtime_ns, state.st_mtime_ns)
                    self.assertEqual(self.doc.stat().st_ino, state.st_ino)
                self.invoke("remove")
                self.assertEqual(self.doc.read_bytes(), owner)
                self.assertEqual(stat.S_IMODE(self.doc.stat().st_mode), 0o640)

    def test_refresh_upgrade_downgrade_and_outside_edits(self):
        self.doc.write_bytes(b"Owner above\r\n")
        self.invoke("enable")
        enrolled = self.doc.read_bytes() + b"Owner below\r\n"
        self.doc.write_bytes(enrolled)
        template = self.package / "assets/enrollment.md"
        first = template.read_bytes()
        header, _, body = first.partition(b"\n")
        revision = int(header.removeprefix(b"<!-- revision ").removesuffix(b" -->"))
        second = b"<!-- revision %d -->\n" % (revision + 1) + body + b"New release instruction.\n"
        template.write_bytes(second)
        self.invoke("enable")
        self.assertEqual(self.doc.read_bytes(), enrolled)
        self.invoke("refresh")
        upgraded = self.doc.read_bytes()
        self.assertIn(b"New release instruction.\r\n", upgraded)
        self.invoke("refresh")
        self.assertEqual(self.doc.read_bytes(), upgraded)
        template.write_bytes(first)
        for action in ("enable", "refresh", "remove"):
            self.assertIn("newer", self.invoke(action, success=False))
            self.assertEqual(self.doc.read_bytes(), upgraded)
        template.write_bytes(second)
        self.invoke("remove")
        self.assertEqual(self.doc.read_bytes(), b"Owner above\r\nOwner below\r\n")

    def test_owner_added_guidance_survives_removing_initially_created_file(self):
        self.invoke("enable")
        self.doc.write_bytes(self.doc.read_bytes() + b"Owner's new rule.")
        self.invoke("remove")
        self.assertEqual(self.doc.read_bytes(), b"Owner's new rule.")

    def test_conflicts_preserve_entire_file(self):
        self.invoke("enable")
        enrolled = self.doc.read_bytes()
        malformed = (
            enrolled.replace(b"## Software OS", b"## Owner edit"),
            enrolled.replace(b"origin=created", b"origin=existing"),
            enrolled.replace(b"<!-- software-os:begin", b"<!-- software-os:start"),
            enrolled.replace(b"<!-- software-os:end -->\n", b""),
            enrolled.replace(b"<!-- software-os:end -->", b"  <!-- software-os:end -->"),
            enrolled + enrolled,
            b"<!-- software-os:end -->\n",
        )
        for content in malformed:
            with self.subTest(content=content):
                self.doc.write_bytes(content)
                for action in ("enable", "refresh", "remove"):
                    self.invoke(action, success=False)
                    self.assertEqual(self.doc.read_bytes(), content)

    def test_symlink_override_and_existing_lock(self):
        other = self.repo / "other"
        other.write_bytes(b"Owner guidance\n")
        self.doc.symlink_to(other)
        self.invoke("enable", success=False)
        self.assertTrue(self.doc.is_symlink())
        self.assertEqual(other.read_bytes(), b"Owner guidance\n")
        self.doc.unlink()
        override = self.repo / "AGENTS.override.md"
        override.write_text("Use another workflow.")
        self.assertIn("takes precedence", self.invoke("enable", success=False))
        self.assertFalse(self.doc.exists())
        override.unlink()
        lock = self.repo / ".software-os-enrollment.lock"
        lock.write_bytes(b"lock already held")
        self.invoke("enable", success=False)
        self.assertFalse(self.doc.exists())
        self.assertEqual(lock.read_bytes(), b"lock already held")

    def test_override_added_after_enrollment(self):
        self.invoke("enable")
        before = self.doc.read_bytes()
        (self.repo / "AGENTS.override.md").write_text("Use another workflow.")
        for action in ("enable", "refresh"):
            self.assertIn("takes precedence", self.invoke(action, success=False))
            self.assertEqual(self.doc.read_bytes(), before)
        self.invoke("remove")
        self.assertFalse(self.doc.exists())

    def test_repository_path_ending_in_a_line_feed(self):
        nested = self.repo / "project\n"
        nested.mkdir()
        subprocess.run(["git", "init", "-q", nested], check=True)
        self.cwd = nested
        self.invoke("enable")
        self.assertTrue((nested / "AGENTS.md").is_file())
        self.assertFalse(self.doc.exists())

    def test_large_file_keeps_all_guidance_and_reports_discovery_limit(self):
        owner = b"Project rule\n" * 3000
        self.doc.write_bytes(owner)
        for action in ("enable", "refresh"):
            self.assertIn("project_doc_max_bytes", self.invoke(action))
            self.assertTrue(self.doc.read_bytes().startswith(owner))
        self.invoke("remove")
        self.assertEqual(self.doc.read_bytes(), owner)


if __name__ == "__main__":
    unittest.main()
