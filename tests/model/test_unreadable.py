"""Unreadable_Files: a path that can't be read becomes an error diagnostic
naming it, and everything else still loads (test plan, section 4.4)."""

import os
import shutil
from contextlib import contextmanager

import pytest

from conftest import PROJECTS
from trlc_gui.model import loader
from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.project import DiagnosticKind

LAYOUT_RECORDS = {"Layout.Top", "Layout.B", "Layout.A", "Layout.Deep"}

# chmod 000 doesn't stop root from reading (test plan, section 4.4).
needs_permissions = pytest.mark.skipif(
    os.geteuid() == 0, reason="root can read files whatever their mode")


@contextmanager
def unreadable(path):
    mode = path.stat().st_mode
    path.chmod(0)
    try:
        yield
    finally:
        # Restored, so the project fixture sees the copy unchanged.
        path.chmod(mode)


def cannot_read(project, path):
    """The diagnostics, which must be the one error naming path."""
    assert [(d.file, d.line, d.kind) for d in project.diagnostics] == [
        (str(path), None, DiagnosticKind.ERROR)]
    assert project.diagnostics[0].message.startswith(f"cannot read {path}: ")


def test_missing_directory(tmp_path, monkeypatch):
    # lobster-trace: TRLC_GUI.Unreadable_Files
    # trlc doesn't run at all, so its checks can't count as run on no files.
    def no_trlc(*args, **kwargs):
        raise AssertionError("trlc ran for a missing directory")

    monkeypatch.setattr(loader, "Source_Manager", no_trlc)
    missing = tmp_path / "missing"
    loaded = ProjectLoader().load(missing)
    cannot_read(loaded, missing)
    assert loaded.records == {} and loaded.stamps == {}


def test_directory_that_is_a_file(tmp_path):
    # lobster-trace: TRLC_GUI.Unreadable_Files
    file = tmp_path / "file.trlc"
    file.write_text("package File\n")
    loaded = ProjectLoader().load(file)
    cannot_read(loaded, file)
    assert loaded.records == {}


@needs_permissions
def test_unreadable_directory(project):
    # lobster-trace: TRLC_GUI.Unreadable_Files
    directory = project("layout")
    with unreadable(directory):
        loaded = ProjectLoader().load(directory)
    cannot_read(loaded, directory)
    assert loaded.records == {}


@needs_permissions
def test_unreadable_subdirectory(project):
    # lobster-trace: TRLC_GUI.Unreadable_Files
    directory = project("layout")
    with unreadable(directory / "nested"):
        loaded = ProjectLoader().load(directory)
    cannot_read(loaded, directory / "nested")
    assert set(loaded.records) == {"Layout.Top", "Layout.B"}


@needs_permissions
def test_unreadable_file(project):
    # lobster-trace: TRLC_GUI.Unreadable_Files
    directory = project("layout")
    with unreadable(directory / "another" / "b.trlc"):
        loaded = ProjectLoader().load(directory)
    cannot_read(loaded, directory / "another" / "b.trlc")
    assert set(loaded.records) == LAYOUT_RECORDS - {"Layout.B"}


def test_file_deleted_after_discovery(tmp_path, monkeypatch):
    # lobster-trace: TRLC_GUI.Unreadable_Files
    # Not the project fixture: this test deletes a file on purpose.
    directory = tmp_path / "layout"
    shutil.copytree(PROJECTS / "layout", directory, symlinks=True)
    vanishing = directory / "another" / "b.trlc"
    register_file = loader.Source_Manager.register_file

    def delete_first(sm, file_name, *args, **kwargs):
        if file_name == str(vanishing):
            vanishing.unlink()
        return register_file(sm, file_name, *args, **kwargs)

    monkeypatch.setattr(loader.Source_Manager, "register_file", delete_first)
    loaded = ProjectLoader().load(directory)
    cannot_read(loaded, vanishing)
    assert set(loaded.records) == LAYOUT_RECORDS - {"Layout.B"}


def test_trlc_assert_on_a_file_that_exists_is_not_unreadable(project,
                                                             monkeypatch):
    # lobster-trace: TRLC_GUI.Unreadable_Files
    # Only a file that is really gone counts as unreadable. Any other failed
    # assert is trlc's own: an internal error (Contain_TRLC_Failures), not
    # disguised as "cannot read".
    def failing_assert(sm, file_name, *args, **kwargs):
        raise AssertionError("trlc's own assert")

    monkeypatch.setattr(loader.Source_Manager, "register_file",
                        failing_assert)
    loaded = ProjectLoader().load(project("minimal"))
    assert {d.kind for d in loaded.diagnostics} == {
        DiagnosticKind.INTERNAL_ERROR}
    assert not any("cannot read" in d.message for d in loaded.diagnostics)
