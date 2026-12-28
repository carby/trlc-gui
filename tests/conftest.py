"""Shared fixtures.

project: a copy of a test project from tests/projects/, which fails the
test if anything in it changed by the end (Read_Only, test plan section 6).
trlc_command_line: what the trlc command-line tool reports for a directory.
reported: the same view of a loaded Project, to compare with it.
tk_root: a real Tk root window for a UI test, which needs a display.
wait_for_load(app): run Tk until app's load is in and shown.
expected_python(): the interpreter the tests should be running on.
README_PREPARE and the other README_ constants: the README's commands, and
the headings that the application's messages name.
PYPI_COMMANDS: the commands that install trlc-gui from PyPI.
collection_resumed: after the whole run, gc is on and nothing more frozen.
FakeWatcher: stands in for FileWatcher in UI tests.
"""

import gc
import hashlib
import os
import re
import shutil
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

# pytester lets a test run other tests, to check the fixtures themselves.
pytest_plugins = ["pytester"]

ROOT = Path(__file__).resolve().parent.parent
PROJECTS = Path(__file__).resolve().parent / "projects"

# The README's command lines, as written there, whatever Python runs the
# tests. "." stands for the clone.
README_PREPARE = "uv python upgrade 3.13"
README_INSTALL = "uv tool install --managed-python --python 3.13 ."
README_INSTALL_SYSTEM = (
    'uv tool install --no-managed-python --python "$(command -v python3)" .')
README_UPGRADE = "uv tool upgrade --reinstall trlc-gui"
README_UNINSTALL = "uv tool uninstall trlc-gui"

# The README's headings that the application's messages name. The process
# tests hold README.md to them, and the application's tests the messages.
README_INSTALL_SECTION = "Install, update and uninstall"
README_PROBLEMS_SECTION = "Known problems"

# The command lines of process activity diagram 7, as given there: for each
# way of installing the latest release from PyPI. README.md is to give them
# once there is a release.
PYPI_COMMANDS = {
    "pip": {
        "install": "pip install trlc-gui",
        "update": "pip install --upgrade trlc-gui",
        "uninstall": "pip uninstall trlc-gui",
    },
    "uv pip": {
        "install": "uv pip install trlc-gui",
        "update": "uv pip install --upgrade trlc-gui",
        "uninstall": "uv pip uninstall trlc-gui",
    },
    "uv tool": {
        "install": ('uv tool install --no-managed-python'
                    ' --python "$(command -v python3)" trlc-gui'),
        "update": "uv tool upgrade trlc-gui",
        "uninstall": "uv tool uninstall trlc-gui",
    },
}


def expected_python(root=ROOT):
    """The Python the run should be on: the one scripts/check names in
    TRLC_GUI_PYTHON, or else the one root's .python-version names, as for a
    test run by hand. A version there is found as scripts/check finds it."""
    named = os.environ.get("TRLC_GUI_PYTHON")
    if named:
        return named
    pinned = (root / ".python-version").read_text().strip()
    if "/" in pinned:
        return str(root / pinned)
    return subprocess.run(
        ["uv", "python", "find", "--system", "--managed-python", pinned],
        cwd=root, check=True, capture_output=True, text=True).stdout.strip()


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


@pytest.fixture(scope="session", autouse=True)
def collection_resumed():
    """Once every load thread has ended, CollectorPause must have turned
    the garbage collector back on and unfrozen everything. Checked after
    the whole run, not each test: a Latest_Load_Wins test may leave a
    superseded load running past its end. CPython 3.12 starts with frozen
    objects of its own, so the end is compared with the start."""
    frozen = gc.get_freeze_count()
    yield
    for thread in threading.enumerate():
        if thread.name.startswith("load-"):
            thread.join(60)
    assert gc.isenabled(), "a load left the garbage collector off"
    assert gc.get_freeze_count() <= frozen, "a load left objects frozen"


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


@pytest.fixture
def tk_root():
    """A real Tk root window, destroyed after the test.

    Without a display, a test run by hand is skipped. Inside the CI run,
    where scripts/check sets TRLC_GUI_CI=1 and provides Xvfb, it fails
    instead: LOBSTER reads only the trace tags, so a skipped UI test would
    still count as covering its requirement (test plan, section 2).
    """
    # Imported here, so the tests that need no Tk still run without it.
    import tkinter

    try:
        root = tkinter.Tk()
    except tkinter.TclError as error:
        if os.environ.get("TRLC_GUI_CI") == "1":
            pytest.fail(f"no display in the CI run: {error}", pytrace=False)
        pytest.skip(f"needs a display: {error}")
    yield root
    try:
        root.destroy()
    except tkinter.TclError:
        pass  # the test destroyed it already, as quitting the App does


def wait_for_load(app, timeout=30):
    """Run Tk, as its main loop would, until app has no load running and
    has stopped polling for one: the project, or the error, is shown."""
    deadline = time.monotonic() + timeout
    # Once first, for a load still waiting to start, as App.run's is.
    app.root.update()
    while app.loader.busy() or app.poll_job is not None:
        assert time.monotonic() < deadline, "the load didn't finish"
        time.sleep(0.005)
        app.root.update()


class FakeWatcher:
    """Stands in for FileWatcher (test plan, decision 6): notes what it is
    told to watch, and answers changed() with answer, which watch() sets
    back to None ("not compared yet"), as FileWatcher does."""

    def __init__(self):
        self.started = False
        self.watched = []
        self.answer = None

    def start(self):
        self.started = True

    def watch(self, directory, stamps):
        self.watched.append((directory, dict(stamps)))
        self.answer = None

    def changed(self):
        return self.answer
