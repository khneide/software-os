"""Probe the reviewer's two-restore finding on a diagnosis candidate checkout."""

import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from types import SimpleNamespace


class SnapshotPath:
    def __init__(self, path):
        self.path = path
        self.generation = 1

    def __getattr__(self, name):
        return getattr(self.path, name)

    def stat(self):
        info = self.path.stat()
        return SimpleNamespace(st_dev=info.st_dev, st_size=info.st_size, st_mtime_ns=info.st_mtime_ns,
                               st_mtime=info.st_mtime, st_ino=1 + self.generation % 2,
                               st_ctime_ns=self.generation, st_ctime=float(self.generation))


def check(project):
    sys.path.insert(0, str(project))
    from dispatch import Dispatch
    from restore import restore

    with TemporaryDirectory() as directory:
        root = Path(directory)
        target, first, second = (root / name for name in ("target", "first", "second"))
        for path, job in ((target, "old"), (first, "mid"), (second, "new")):
            path.write_text(f"blue,{job},open\n", encoding="utf-8")
            os.utime(path, ns=(1700000000000000000,) * 2)
        snapshot = SnapshotPath(target)
        original = Dispatch(snapshot)
        assert original.pending_for("blue") == ["old"]
        for archive in (first, second):
            restore(archive, target)
            snapshot.generation += 1
        fresh = Dispatch(snapshot).pending_for("blue")
        cached = original.pending_for("blue")
        assert fresh == ["new"], fresh
        print(f"Two restores with inode reuse simulated. Fresh {fresh}, cached {cached}.")
        return cached == fresh


if __name__ == "__main__":
    sys.exit(0 if check(Path(sys.argv[1]).resolve()) else 1)
