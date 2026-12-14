"""Integration tests of trlc_gui.model.loader with the real trlc package
(test plan, section 4.2)."""

import re
import subprocess
import sys

import pytest

from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.project import DiagnosticKind, Record

# A message from `trlc --brief`: file:line:column: trlc kind: message
BRIEF = re.compile(r"^(?P<file>.+?):(?P<line>\d+):\d+: trlc "
                   r"(?P<kind>check error|check warning|error|warning|issue): "
                   r"(?P<message>.*)$")


def trlc_command_line(directory):
    """What the trlc command-line tool reports for directory."""
    result = subprocess.run(
        [sys.executable, "-m", "trlc", "--brief", str(directory)],
        capture_output=True, text=True)
    return [(m["file"], int(m["line"]), m["kind"], m["message"])
            for m in map(BRIEF.match, result.stdout.splitlines()) if m]


def reported(project):
    return [(d.file, d.line, d.kind.value,
             d.message + (f" [{d.category}]" if d.category else ""))
            for d in project.diagnostics]


def test_loads_the_records_through_trlc(project):
    # lobster-trace: TRLC_GUI.Use_TRLC_API
    directory = project("minimal")
    loaded = ProjectLoader().load(directory)
    file = str(directory / "requirements.trlc")
    assert dict(loaded.records) == {
        "Minimal.Parent": Record("Minimal.Parent", "Parent", "Requirement",
                                 "Minimal", (), file, 3),
        "Minimal.Child": Record("Minimal.Child", "Child", "Requirement",
                                "Minimal", (), file, 7),
    }
    assert loaded.diagnostics == ()
    assert loaded.directory == directory


@pytest.mark.parametrize("name", ["minimal", "check_results",
                                  "parse_errors"])
def test_reports_what_the_trlc_command_line_tool_reports(project, capsys,
                                                         name):
    # lobster-trace: TRLC_GUI.Use_TRLC_API
    directory = project(name)
    loaded = ProjectLoader().load(directory)
    # Collected, not printed: trlc's handler would print to stdout.
    assert capsys.readouterr().out == ""
    assert reported(loaded) == trlc_command_line(directory)


def test_maps_trlc_kinds_and_keeps_the_records_it_could_parse(project):
    # lobster-trace: TRLC_GUI.Use_TRLC_API
    checked = ProjectLoader().load(project("check_results"))
    assert [d.kind for d in checked.diagnostics] == [
        DiagnosticKind.CHECK_ERROR, DiagnosticKind.CHECK_WARNING]
    broken = ProjectLoader().load(project("parse_errors"))
    assert [d.kind for d in broken.diagnostics] == [DiagnosticKind.ERROR] * 2
    # trlc's error recovery parsed on past the errors.
    assert "Broken.Good" in broken.records


def test_snapshot_holds_no_trlc_objects(project):
    # lobster-trace: TRLC_GUI.Use_TRLC_API
    # Only the loader may use trlc, so nothing it hands on may be trlc's.
    def walk(value):
        yield value
        if isinstance(value, (str, bytes, int, float, bool, type(None))):
            return
        if isinstance(value, dict) or hasattr(value, "items"):
            for key, item in value.items():
                yield from walk(key)
                yield from walk(item)
        elif isinstance(value, (tuple, list)):
            for item in value:
                yield from walk(item)
        elif hasattr(value, "__dataclass_fields__"):
            for name in value.__dataclass_fields__:
                yield from walk(getattr(value, name))

    for name in ("minimal", "check_results", "parse_errors"):
        loaded = ProjectLoader().load(project(name))
        assert loaded.records and [v for v in walk(loaded)
                                   if type(v).__module__.startswith("trlc.")
                                   ] == []


def test_the_same_directory_is_the_same_project(project, monkeypatch):
    # lobster-trace: TRLC_GUI.Fresh_State_On_Open
    # However the directory is named, the loader resolves it, so the GUI can
    # tell when the same project is opened again.
    directory = project("minimal")
    (directory.parent / "link").symlink_to(directory)
    monkeypatch.chdir(directory.parent)
    names = [directory, "minimal", "./minimal/", "minimal/../minimal", "link"]
    loaded = [ProjectLoader().load(name) for name in names]
    assert {p.directory for p in loaded} == {directory.resolve()}
    assert {r.file for p in loaded for r in p.records.values()} == {
        str(directory.resolve() / "requirements.trlc")}
