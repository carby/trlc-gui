"""Partial_Results: when trlc reports errors, the loader still returns the
diagnostics and whatever it could load, and never raises (test plan,
sections 4.2 and 4.4)."""

import pytest

from test_loader import reported, trlc_command_line
from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.project import DiagnosticKind

# Each of these makes trlc report errors in a different phase: a model
# (.rsl) error, requirement (.trlc) parse errors, failed checks.
PROJECTS_WITH_ERRORS = {
    "model_errors": {"Modelled.One"},
    "parse_errors": {"Broken.Good", "Broken.Bad", "Broken.Missing"},
    "check_results": {"Checked.Fine", "Checked.Negative", "Checked.Large"},
}


@pytest.mark.parametrize("name", PROJECTS_WITH_ERRORS)
def test_errors_still_give_the_diagnostics_and_the_records(project, name):
    # lobster-trace: TRLC_GUI.Partial_Results
    directory = project(name)
    loaded = ProjectLoader().load(directory)
    kinds = {d.kind for d in loaded.diagnostics}
    assert kinds & {DiagnosticKind.ERROR, DiagnosticKind.CHECK_ERROR}
    # Every diagnostic trlc reports, and every record it parsed, even the
    # ones with errors in them.
    assert reported(loaded) == trlc_command_line(directory)
    assert set(loaded.records) == PROJECTS_WITH_ERRORS[name]


def test_a_record_that_cannot_be_copied_is_left_out(project, monkeypatch,
                                                    capsys):
    # lobster-trace: TRLC_GUI.Partial_Results
    # Fault injection (test plan 4.4): one record's snapshot fails. That
    # record is missing, an INTERNAL_ERROR says why, and the rest loads.
    directory = project("check_results")
    snapshot_record = ProjectLoader.snapshot_record

    def failing(obj):
        if obj.name == "Negative":
            raise ValueError("unexpected value")
        return snapshot_record(obj)

    monkeypatch.setattr(ProjectLoader, "snapshot_record",
                        staticmethod(failing))
    loaded = ProjectLoader().load(directory)

    assert set(loaded.records) == {"Checked.Fine", "Checked.Large"}
    # trlc's own diagnostics are all still there, the internal error last.
    *trlc_reported, internal = loaded.diagnostics
    assert reported(loaded)[:-1] == trlc_command_line(directory)
    assert internal.kind == DiagnosticKind.INTERNAL_ERROR
    assert internal.file == str(directory / "items.trlc")
    assert internal.line == 7
    assert internal.message == ("cannot show record Negative: "
                                "ValueError: unexpected value")
    assert internal.record is None
    assert "ValueError: unexpected value" in internal.traceback
    assert "in failing" in internal.traceback
    # The stack trace goes to standard error too, and nothing to stdout.
    out, err = capsys.readouterr()
    assert out == ""
    assert err == internal.traceback


def test_every_record_failing_still_gives_the_diagnostics(project,
                                                          monkeypatch):
    # lobster-trace: TRLC_GUI.Partial_Results
    directory = project("parse_errors")

    def failing(obj):
        raise AttributeError("no such attribute")

    monkeypatch.setattr(ProjectLoader, "snapshot_record",
                        staticmethod(failing))
    loaded = ProjectLoader().load(directory)

    assert loaded.records == {}
    # trlc's diagnostics, then one internal error for each of the 3 records.
    assert reported(loaded)[:-3] == trlc_command_line(directory)
    assert [d.kind for d in loaded.diagnostics][-3:] \
        == [DiagnosticKind.INTERNAL_ERROR] * 3
