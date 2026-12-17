"""Disk usage scanning for the largest files and folders.

This is intentionally separate from the health checks: scanning a whole disk
can take seconds to minutes, so it runs only when the user explicitly asks for
it, never as part of ``preflight check``.
"""

from __future__ import annotations

import os
import heapq
import threading
from dataclasses import dataclass
from typing import Callable, Optional

# Directory names that should never be scanned for user-facing size reports.
# These are pseudo-filesystems, recovery areas, or per-user transient caches.
_SKIP_DIR_NAMES = frozenset({
    # Linux / macOS pseudo-filesystems
    "proc", "sys", "dev", "run",
    # Windows system areas
    "$recycle.bin", "system volume information",
    # Common container / mount points that would double-count
    "mnt", "media",
})

# Top-level mount points we never descend into on POSIX systems.
_SKIP_MOUNT_PREFIXES = (
    "/proc", "/sys", "/dev", "/run",
)

# On Windows, reparse point tags that indicate a link we should not follow.
_IO_REPARSE_TAG_MOUNT_POINT = 0xA0000003
_IO_REPARSE_TAG_SYMLINK = 0xA000000C


@dataclass(frozen=True)
class DiskEntry:
    """One entry in a disk usage list."""

    rank: int
    size_bytes: int
    entry_type: str  # "file" or "folder"
    path: str

    def size_human(self) -> str:
        """Return a human readable size string."""
        size = float(self.size_bytes)
        for unit in ("B", "KB", "MB", "GB", "TB"):
            if size < 1024.0:
                return f"{size:.1f} {unit}"
            size /= 1024.0
        return f"{size:.1f} PB"


class DiskUsageScanner:
    """Walk a directory tree and return the largest files and folders.

    Folder sizes are cumulative: a folder's size includes everything below it.
    Files are kept in a bounded heap so memory stays flat regardless of how
    many files exist on disk.
    """

    def __init__(self, root: str, top_n: int = 100) -> None:
        self.root = os.path.abspath(root)
        self.top_n = max(1, top_n)
        self._cancel = threading.Event()
        self._dir_sizes: dict[str, int] = {}
        # Min-heap of (size, path) for the top_n largest files seen so far.
        self._top_files: list[tuple[int, str]] = []
        self._scanned = 0
        self._skipped = 0

    def cancel(self) -> None:
        """Request cancellation. The scanner stops as soon as practical."""
        self._cancel.set()

    def cancelled(self) -> bool:
        return self._cancel.is_set()

    def scan(self, progress: Optional[Callable[[int, int], None]] = None) -> list[DiskEntry]:
        """Walk ``self.root`` and return the top ``top_n`` entries by size."""
        self._dir_sizes = {}
        self._top_files = []
        self._scanned = 0
        self._skipped = 0

        self._scan_recursive(self.root, progress)

        # Folder entries: every folder we could read.
        folders = [
            (size, path, "folder")
            for path, size in self._dir_sizes.items()
        ]
        # File entries: bounded heap, largest first.
        files = [
            (size, path, "file")
            for size, path in self._top_files
        ]

        combined = folders + files
        combined.sort(key=lambda item: item[0], reverse=True)
        top = combined[: self.top_n]

        results = [
            DiskEntry(
                rank=rank,
                size_bytes=size,
                entry_type=etype,
                path=path,
            )
            for rank, (size, path, etype) in enumerate(top, start=1)
        ]
        return results

    # -- internals -------------------------------------------------------

    def _should_skip_dir(self, path: str, name: str) -> bool:
        """Decide whether a directory should not be descended into."""
        lower = name.lower()
        if lower in _SKIP_DIR_NAMES:
            return True
        if os.name == "posix":
            for prefix in _SKIP_MOUNT_PREFIXES:
                if path == prefix or path.startswith(prefix + os.sep):
                    return True
        return False

    def _is_reparse_point(self, entry) -> bool:
        """True on Windows for junction points and symlinks we won't follow."""
        if os.name != "nt":
            return False
        try:
            import ctypes
            stat = ctypes.windll.kernel32.GetFileAttributesW(entry.path)
            if stat == -1:
                return False
            # FILE_ATTRIBUTE_REPARSE_POINT = 0x400
            return bool(stat & 0x400)
        except (AttributeError, OSError):
            return False

    def _scan_recursive(self, path: str, progress: Optional[Callable[[int, int], None]]) -> int:
        """Return the total byte size of ``path`` and everything below it."""
        if self._cancel.is_set():
            return 0

        total = 0

        try:
            entries = list(os.scandir(path))
        except (PermissionError, OSError):
            self._skipped += 1
            return 0

        for entry in entries:
            if self._cancel.is_set():
                break

            try:
                # Never follow symlinks or reparse points.
                if entry.is_symlink() or self._is_reparse_point(entry):
                    self._skipped += 1
                    continue

                if entry.is_dir(follow_symlinks=False):
                    name = entry.name
                    if self._should_skip_dir(entry.path, name):
                        self._skipped += 1
                        continue
                    dir_size = self._scan_recursive(entry.path, progress)
                    total += dir_size
                    self._dir_sizes[entry.path] = dir_size
                else:
                    # Regular file.
                    try:
                        stat = entry.stat(follow_symlinks=False)
                        size = stat.st_size
                        total += size
                        self._push_top_file(size, entry.path)
                        self._scanned += 1
                    except OSError:
                        self._skipped += 1
            except OSError:
                self._skipped += 1

        if progress is not None:
            progress(self._scanned, self._skipped)

        return total

    def _push_top_file(self, size: int, path: str) -> None:
        """Keep only the largest ``top_n`` files in the heap."""
        if len(self._top_files) < self.top_n:
            heapq.heappush(self._top_files, (size, path))
        elif size > self._top_files[0][0]:
            heapq.heapreplace(self._top_files, (size, path))
