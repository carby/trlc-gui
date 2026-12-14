"""Unit tests for trlc_gui.model.discovery (test plan, section 4.1)."""

import errno
import os
from pathlib import Path

import pytest
from trlc.errors import Message_Handler
from trlc.trlc import Source_Manager

from trlc_gui.model.discovery import (EXCLUDED_DIRS, discover_files,
                                      stamp_files)

# The layout project, in the order trlc registers it: a directory's own
# files first, then its subdirectories, each sorted.
LAYOUT = [
    "doc.trlc.md",
    "top.rsl",
    "top.trlc",
    "another/b.trlc",
    "nested/a.trlc",
    "nested/deeper/deep.trlc",
]


def relative(paths, directory):
    return [str(Path(p).relative_to(directory)) for p in paths]


def test_finds_project_files_at_any_depth_in_trlc_order(project):
    # lobster-trace: TRLC_GUI.Discover_Files
    # Also leaves out other files (notes.md, old.trlc.bak, a file named
    # trlc), bazel-* directories at any depth, and the symlinked directory.
    directory = project("layout")
    assert relative(discover_files(directory), directory) == LAYOUT


def test_finds_the_same_files_as_trlc(project):
    # lobster-trace: TRLC_GUI.Discover_Files
    # trlc's own directory walk, as its command-line tool sets it up, with
    # register_file recording instead of parsing.
    class Recorder(Source_Manager):
        def __init__(self):
            super().__init__(Message_Handler())
            self.exclude_patterns.append(EXCLUDED_DIRS)
            self.registered = []

        def register_file(self, file_name, file_content=None, primary=True):
            self.registered.append(file_name)
            return True

    directory = project("layout")
    trlc = Recorder()
    trlc.register_directory(str(directory))
    assert [str(p) for p in discover_files(directory)] == trlc.registered


def test_symlinked_directory_is_not_followed(project):
    # lobster-trace: TRLC_GUI.Discover_Files
    directory = project("layout")
    assert (directory / "linked").is_symlink()
    assert not any(p.relative_to(directory).parts[0] == "linked"
                   for p in discover_files(directory))


@pytest.mark.parametrize("name, skipped", [
    ("bazel-out", True),
    ("bazel-", True),
    ("bazel", False),
    ("my-bazel-out", False),
    ("Bazel-out", False),
])
def test_bazel_directories_are_skipped_by_name(tmp_path, name, skipped):
    # lobster-trace: TRLC_GUI.Discover_Files
    (tmp_path / "sub" / name).mkdir(parents=True)
    (tmp_path / "sub" / name / "x.trlc").write_text("package X\n")
    assert (discover_files(tmp_path) == []) == skipped


@pytest.mark.parametrize("name, found", [
    ("a.rsl", True),
    ("a.trlc", True),
    ("a.trlc.md", True),
    (".trlc", True),
    ("a.md", False),
    ("a.trlc.bak", False),
    ("trlc", False),
    ("a.TRLC", False),
    ("a.rsl~", False),
])
def test_file_extensions(tmp_path, name, found):
    # lobster-trace: TRLC_GUI.Discover_Files
    (tmp_path / name).write_text("")
    assert (discover_files(tmp_path) == [tmp_path / name]) == found


def test_root_that_is_missing_or_a_file_raises(tmp_path):
    # lobster-trace: TRLC_GUI.Discover_Files
    with pytest.raises(FileNotFoundError):
        discover_files(tmp_path / "missing")
    (tmp_path / "file.trlc").write_text("")
    with pytest.raises(NotADirectoryError):
        discover_files(tmp_path / "file.trlc")


def unreadable(monkeypatch, *paths):
    """Make os.scandir fail on paths, as it does without read permission.

    chmod can't do this when the tests run as root, as in a container.
    """
    real = os.scandir
    denied = {str(p) for p in paths}

    def scandir(path="."):
        if str(path) in denied:
            raise PermissionError(errno.EACCES, "Permission denied", str(path))
        return real(path)

    monkeypatch.setattr(os, "scandir", scandir)


def test_unreadable_root_raises(tmp_path, monkeypatch):
    # lobster-trace: TRLC_GUI.Discover_Files
    unreadable(monkeypatch, tmp_path)
    with pytest.raises(PermissionError):
        discover_files(tmp_path)


def test_unreadable_subdirectory_is_reported_and_skipped(project, monkeypatch):
    # lobster-trace: TRLC_GUI.Discover_Files
    directory = project("layout")
    unreadable(monkeypatch, directory / "nested")
    errors = []
    found = discover_files(directory,
                           on_error=lambda p, e: errors.append((p, e)))
    assert relative(found, directory) == [
        "doc.trlc.md", "top.rsl", "top.trlc", "another/b.trlc"]
    assert [(p, type(e)) for p, e in errors] == [
        (directory / "nested", PermissionError)]


def test_stamps_skip_a_file_deleted_after_discovery(tmp_path):
    # lobster-trace: TRLC_GUI.Discover_Files
    (tmp_path / "a.trlc").write_text("package A\n")
    (tmp_path / "b.trlc").write_text("package B\n")
    paths = discover_files(tmp_path)
    (tmp_path / "a.trlc").unlink()
    stamps = stamp_files(paths)
    info = (tmp_path / "b.trlc").stat()
    assert stamps == {tmp_path / "b.trlc": (info.st_mtime_ns, info.st_size)}


def test_unreadable_subdirectory_without_on_error_is_skipped(project,
                                                            monkeypatch):
    # lobster-trace: TRLC_GUI.Discover_Files
    directory = project("layout")
    unreadable(monkeypatch, directory / "nested")
    assert relative(discover_files(directory), directory) == [
        "doc.trlc.md", "top.rsl", "top.trlc", "another/b.trlc"]
