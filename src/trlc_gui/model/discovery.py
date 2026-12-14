"""Find a project's files, by the same rules as the trlc command-line tool.

ProjectLoader and FileWatcher both use this module, so the watcher watches
exactly the files trlc loads (Discover_Files). It only reads the directory
(Read_Only).
"""

import os
import re
from pathlib import Path

# Directories trlc's command-line tool skips unless given
# --include-bazel-dirs, matched against the directory's own name.
EXCLUDED_DIRS = re.compile(r"^bazel-.*$")

EXTENSIONS = (".rsl", ".trlc", ".trlc.md")


def discover_files(directory, on_error=None):
    """Return the .rsl, .trlc and .trlc.md files under directory.

    The order is trlc's: a directory's own files, sorted, then each
    subdirectory in sorted order. Symlinked directories aren't followed,
    and bazel-* directories are skipped at any depth.

    Raises OSError if directory itself can't be read. For a subdirectory
    that can't be read, calls on_error(path, error) and keeps walking.
    """
    directory = Path(directory)
    # os.walk reports an unreadable root only to onerror, and then yields
    # nothing, so check the root first.
    with os.scandir(directory):
        pass

    def walk_error(error):
        if on_error is not None:
            on_error(Path(error.filename), error)

    found = []
    for path, dirs, files in os.walk(directory, onerror=walk_error):
        dirs[:] = sorted(d for d in dirs if not EXCLUDED_DIRS.match(d))
        found.extend(Path(path, name) for name in sorted(files)
                     if name.endswith(EXTENSIONS))
    return found


def stamp_files(paths):
    """Return (st_mtime_ns, st_size) for each path that can still be stat'ed.

    A file deleted or made unreachable since discovery is left out, so the
    watcher sees it as a difference.
    """
    stamps = {}
    for path in paths:
        try:
            info = os.stat(path)
        except OSError:
            continue
        stamps[path] = (info.st_mtime_ns, info.st_size)
    return stamps
