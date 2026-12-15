"""Shared fixtures.

project: a copy of a test project from tests/projects/, which fails the
test if anything in it changed by the end (Read_Only, test plan section 6).
trlc_command_line: what the trlc command-line tool reports for a directory.
reported: the same view of a loaded Project, to compare with it.
"""

import hashlib
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

# pytester lets a test run other tests, to check the fixtures themselves.
pytest_plugins = ["pytester"]

PROJECTS = Path(__file__).resolve().parent / "projects"


def snapshot(directory):
    """Every entry under directory, with what Read_Only says can't change.

    Files map to their checksum, size and modification time, so even a
    rewrite with the same content is caught. Directories and symlinks are
    listed too, so a created or deleted one is caught.
    """
    entries = {}
    for path in sorted(Path(directory).rglob("*")):
        name = str(path.relative_to(directory))
        info = path.lstat()
        if path.is_symlink():
            entries[name] = ("link", str(path.readlink()))
        elif path.is_dir():
            entries[name] = ("dir", info.st_mode)
        else:
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            entries[name] = ("file", info.st_mode, info.st_size,
                             info.st_mtime_ns, digest)
    return entries


@pytest.fixture
def project(tmp_path):
    """Copy a test project into a temporary directory and return its path.

    Use as project("minimal"). When the test ends, the copy must be exactly
    as it was, or the test fails.
    """
    copies = []

    def copy(name):
        target = tmp_path / name
        shutil.copytree(PROJECTS / name, target, symlinks=True)
        copies.append((target, snapshot(target)))
        return target

    yield copy

    for target, before in copies:
        assert snapshot(target) == before, f"{target} was modified"


# A message from `trlc --brief`: file:line:column: trlc kind: message
BRIEF = re.compile(r"^(?P<file>.+?):(?P<line>\d+):\d+: trlc "
                   r"(?P<kind>check error|check warning|error|warning|issue): "
                   r"(?P<message>.*)$")


@pytest.fixture
def trlc_command_line():
    def run(directory):
        result = subprocess.run(
            [sys.executable, "-m", "trlc", "--brief", str(directory)],
            capture_output=True, text=True)
        return [(m["file"], int(m["line"]), m["kind"], m["message"])
                for m in map(BRIEF.match, result.stdout.splitlines()) if m]
    return run


@pytest.fixture
def reported():
    def view(project):
        return [(d.file, d.line, d.kind.value,
                 d.message + (f" [{d.category}]" if d.category else ""))
                for d in project.diagnostics]
    return view
