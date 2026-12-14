"""Read_Only: the application never modifies a file in the project directory.

The static test reads the package's code and refuses every way it could
write to the file system: open() in a writing mode, and the os, shutil and
pathlib calls that write, move, delete or create files. Integration tests
check the behaviour too, through the project fixture in conftest.py.

The static test can't tell a Path from a str, so it doesn't refuse
.replace(), which both have; a test project's checksum still catches it.
"""

import ast
import os
import shutil
from pathlib import Path

from conftest import PROJECTS, snapshot

SOURCE = Path(__file__).resolve().parent.parent / "src" / "trlc_gui"

# Calls that change the file system, refused as module functions.
MODULE_CALLS = {
    "os": {"remove", "unlink", "rename", "renames", "replace", "rmdir",
           "removedirs", "mkdir", "makedirs", "chmod", "lchmod", "chown",
           "lchown", "utime", "truncate", "link", "symlink", "mkfifo",
           "mknod", "open"},
    "shutil": {"copy", "copy2", "copyfile", "copymode", "copystat",
               "copytree", "move", "rmtree", "chown"},
}

# Methods of pathlib.Path that change the file system. replace is left out,
# since str has it too.
PATH_METHODS = {"write_text", "write_bytes", "unlink", "rename", "touch",
                "mkdir", "rmdir", "chmod", "lchmod", "symlink_to",
                "hardlink_to"}

WRITING_MODES = set("wax+")


def mode_of(call, position):
    """The mode an open call uses, or None for a mode that isn't a literal."""
    for keyword in call.keywords:
        if keyword.arg == "mode":
            node = keyword.value
            break
    else:
        if len(call.args) <= position:
            return "r"
        node = call.args[position]
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def writes(call):
    """Why this call could write to the file system, or None."""
    function = call.func
    if isinstance(function, ast.Name) and function.id == "open":
        mode = mode_of(call, 1)
    elif isinstance(function, ast.Attribute):
        owner = function.value
        if (isinstance(owner, ast.Name)
                and function.attr in MODULE_CALLS.get(owner.id, ())):
            return f"{owner.id}.{function.attr}()"
        if function.attr in PATH_METHODS:
            return f".{function.attr}()"
        if function.attr != "open":
            return None
        # io.open(file, mode) or path.open(mode)
        is_io = isinstance(owner, ast.Name) and owner.id == "io"
        mode = mode_of(call, 1 if is_io else 0)
    else:
        return None
    if mode is None:
        return "open() with a mode that isn't a literal"
    if WRITING_MODES & set(mode):
        return f"open() in mode {mode!r}"
    return None


def writing_calls(source, name="<source>"):
    found = []
    for node in ast.walk(ast.parse(source, name)):
        if isinstance(node, ast.Call):
            reason = writes(node)
            if reason:
                found.append(f"{name}:{node.lineno}: {reason}")
    return found


def test_code_never_writes_files():
    # lobster-trace: TRLC_GUI.Read_Only
    found = []
    for path in sorted(SOURCE.rglob("*.py")):
        found += writing_calls(path.read_text(), str(path))
    assert found == []


def test_static_check_recognises_writes():
    # lobster-trace: TRLC_GUI.Read_Only
    refused = [
        'open(p, "w")', 'open(p, "a")', 'open(p, "r+")', 'open(p, "xb")',
        'open(p, mode="wb")', "open(p, m)", 'io.open(p, "w")',
        'path.open("w")', "path.write_text(s)", "path.unlink()",
        "path.touch()", "os.remove(p)", "os.rename(a, b)", "os.open(p, f)",
        "shutil.rmtree(p)", "shutil.move(a, b)",
    ]
    allowed = [
        "open(p)", 'open(p, "r")', 'open(p, "rb")', 'open(p, mode="rt")',
        "path.open()", 'path.open("rb")', "path.read_text()",
        "os.scandir(p)", "os.stat(p)", "shutil.which(n)", 's.replace("a", "b")',
    ]
    assert [c for c in refused if not writing_calls(c)] == []
    assert [c for c in allowed if writing_calls(c)] == []


def test_project_fixture_catches_changes(tmp_path):
    # lobster-trace: TRLC_GUI.Read_Only
    # The project fixture is how integration tests check Read_Only, so it
    # must notice every kind of change.
    def changed(change):
        directory = tmp_path / f"case{len(list(tmp_path.iterdir()))}"
        (directory / "sub").mkdir(parents=True)
        (directory / "a.trlc").write_text("content")
        before = snapshot(directory)
        change(directory)
        return snapshot(directory) != before

    assert changed(lambda d: (d / "a.trlc").write_text("other"))
    assert changed(lambda d: os.utime(d / "a.trlc", ns=(0, 0)))
    assert changed(lambda d: (d / "new.trlc").write_text(""))
    assert changed(lambda d: (d / "a.trlc").unlink())
    assert changed(lambda d: (d / "sub").rmdir())
    assert changed(lambda d: (d / "a.trlc").chmod(0o600))
    assert not changed(lambda d: (d / "a.trlc").read_text())



def test_project_fixture_fails_a_test_that_modifies_the_project(pytester):
    # lobster-trace: TRLC_GUI.Read_Only
    pytester.makeconftest(Path(__file__).with_name("conftest.py").read_text())
    shutil.copytree(PROJECTS, pytester.path / "projects")
    pytester.makepyfile("""
        def test_reads(project):
            (project("minimal") / "model.rsl").read_text()

        def test_writes(project):
            (project("minimal") / "model.rsl").write_text("changed")
    """)
    result = pytester.runpytest()
    result.assert_outcomes(passed=2, errors=1)
    result.stdout.fnmatch_lines(["*ERROR at teardown of test_writes*",
                                 "*minimal was modified*"])
