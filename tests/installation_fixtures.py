"""Resolve the project installations created by test fixtures."""

from pathlib import Path
import sys


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skills/software-os/scripts"))

from installation import managed_root, read_installation


def project_installation(checkout):
    return read_installation(managed_root("project", checkout), "project")
