"""Keep atomic recovery snapshots per editor process."""
from pathlib import Path
from uuid import uuid4

from PySide6.QtCore import QLockFile

from cnc_lathe.project import Project


class Recovery:
    def __init__(self, directory):
        self.directory = Path(directory)
        self.path = self.directory / f"{uuid4().hex}.lathe.json"
        self.lock = None

    @staticmethod
    def claim(path):
        lock = QLockFile(str(path) + ".lock")
        # A living editor owns its snapshot independently of the lock's age.
        lock.setStaleLockTime(0)
        return lock if lock.tryLock(0) else None

    def write(self, project):
        self.directory.mkdir(parents=True, exist_ok=True)
        if self.lock is None:
            self.lock = self.claim(self.path)
            if self.lock is None:
                raise OSError("Could not lock the recovery snapshot.")
        project.save(self.path)

    def available(self):
        for path in sorted(self.directory.glob("*.lathe.json"), key=lambda item: item.stat().st_mtime_ns,
                           reverse=True):
            lock = self.claim(path)
            if lock is not None:
                lock.unlock()
                yield path

    def restore(self, path):
        if path.parent != self.directory or path.suffixes[-2:] != [".lathe", ".json"]:
            raise ValueError("Invalid recovery snapshot path.")
        lock = self.claim(path)
        if lock is None:
            raise OSError("This snapshot is in use by another editor.")
        try:
            project = Project.load(path)
            self.clear()
        except BaseException:
            lock.unlock()
            raise
        self.path, self.lock = path, lock
        return project

    def clear(self):
        if self.lock is not None:
            self.path.unlink(missing_ok=True)
            self.lock.unlock()
            self.lock = None
