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


PROJECTS_WITH_DIAGNOSTICS = ["check_results", "parse_errors", "lint_issues"]


@pytest.mark.parametrize("name", ["minimal", *PROJECTS_WITH_DIAGNOSTICS])
def test_reports_what_the_trlc_command_line_tool_reports(project, capsys,
                                                         name):
    # lobster-trace: TRLC_GUI.Use_TRLC_API
    directory = project(name)
    loaded = ProjectLoader().load(directory)
    # Collected, not printed: trlc's handler would print to stdout.
    assert capsys.readouterr().out == ""
    assert reported(loaded) == trlc_command_line(directory)


# What `trlc --brief` doesn't show: each diagnostic's kind, category,
# explanation and whether it was fatal, in the order trlc reported them.
EXPECTED = {
    "check_results": [
        (DiagnosticKind.CHECK_ERROR, None, None, False),
        (DiagnosticKind.CHECK_WARNING, None, None, False),
    ],
    "parse_errors": [
        (DiagnosticKind.ERROR, None, None, True),
        (DiagnosticKind.ERROR, None, None, True),
    ],
    "lint_issues": [
        (DiagnosticKind.WARNING, None,
         "remove this redundant import statement, the package is already"
         " imported", False),
        (DiagnosticKind.ISSUE, "abstract_leaf_types", None, False),
        (DiagnosticKind.ISSUE, "unused_imports",
         "Consider deleting this import statement if not needed.", False),
        (DiagnosticKind.ISSUE, "unused_imports",
         "Consider deleting this import statement if not needed.", False),
    ],
}


@pytest.mark.parametrize("name", PROJECTS_WITH_DIAGNOSTICS)
def test_keeps_kind_category_explanation_and_fatal(project, name):
    # lobster-trace: TRLC_GUI.Use_TRLC_API
    # Together these produce every kind trlc has: error, warning, issue,
    # check error and check warning.
    loaded = ProjectLoader().load(project(name))
    assert [(d.kind, d.category, d.explanation, d.fatal)
            for d in loaded.diagnostics] == EXPECTED[name]


def test_every_trlc_kind_is_produced():
    # lobster-trace: TRLC_GUI.Use_TRLC_API
    produced = {kind for rows in EXPECTED.values() for kind, *_ in rows}
    assert produced == set(DiagnosticKind) - {DiagnosticKind.INTERNAL_ERROR}


def test_keeps_the_records_it_could_parse(project):
    # lobster-trace: TRLC_GUI.Use_TRLC_API
    # trlc's error recovery parsed on past the errors.
    broken = ProjectLoader().load(project("parse_errors"))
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

    for name in ("minimal", *PROJECTS_WITH_DIAGNOSTICS):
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
