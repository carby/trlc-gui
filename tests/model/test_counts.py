"""Project.counts(): each record's errors and warnings
(Diagnostic_Counts_In_List; activity diagram 3; test plan, section 4.1:
equivalence partitioning by diagnostic kind)."""

import dataclasses
from pathlib import Path

import pytest

from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.project import (ERROR_KINDS, WARNING_KINDS, ChecksStatus,
                                    Diagnostic, DiagnosticKind, Project,
                                    Record)


def record(fqn):
    return Record(fqn, fqn.split(".")[-1], "T", "P", (), "/p/a.trlc", 1)


def diagnostic(kind, record="P.A"):
    return Diagnostic("/p/a.trlc", 1, kind, "m", record=record)


def project_of(*diagnostics):
    return Project(Path("/p"), {"P.A": record("P.A"), "P.B": record("P.B")},
                   diagnostics, {}, ChecksStatus.COMPLETE, None)


@pytest.mark.parametrize("kind, counts", [
    (DiagnosticKind.ERROR, (1, 0)),
    (DiagnosticKind.CHECK_ERROR, (1, 0)),
    (DiagnosticKind.INTERNAL_ERROR, (1, 0)),
    (DiagnosticKind.WARNING, (0, 1)),
    (DiagnosticKind.CHECK_WARNING, (0, 1)),
    # From trlc's linter: a warning, as the trlc command-line tool says.
    (DiagnosticKind.ISSUE, (0, 1)),
])
def test_each_kind_counts_as_an_error_or_a_warning(kind, counts):
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    assert project_of(diagnostic(kind)).counts("P.A") == counts


def test_every_kind_is_an_error_or_a_warning_and_never_both():
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    # So a kind added later can't go uncounted.
    assert ERROR_KINDS | WARNING_KINDS == set(DiagnosticKind)
    assert not ERROR_KINDS & WARNING_KINDS


def test_counts_add_up_per_record():
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    loaded = project_of(*(diagnostic(kind) for kind in DiagnosticKind),
                        diagnostic(DiagnosticKind.ERROR),
                        diagnostic(DiagnosticKind.WARNING, record="P.B"))
    assert loaded.counts("P.A") == (4, 3)
    assert loaded.counts("P.B") == (0, 1)


def test_a_record_with_none_and_unattached_diagnostics_count_nothing():
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    loaded = project_of(diagnostic(DiagnosticKind.ERROR, record=None))
    assert loaded.counts("P.A") == loaded.counts("P.B") == (0, 0)
    # Nor a name the project doesn't have.
    assert loaded.counts("P.Gone") == (0, 0)


def test_the_counts_are_part_of_the_immutable_project():
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    loaded = project_of(diagnostic(DiagnosticKind.ERROR))
    with pytest.raises(TypeError):
        loaded._counts["P.A"] = (0, 0)
    # Derived, not a field: not compared, nor shown.
    assert "_counts" not in {f.name for f in dataclasses.fields(Project)}
    assert "_counts" not in repr(loaded)


def test_a_loaded_projects_counts_follow_its_diagnostics(project):
    # lobster-trace: TRLC_GUI.Diagnostic_Counts_In_List
    # Check diagnostics, tagged by trlc, and parse errors attached by line.
    checks = ProjectLoader().load(project("check_results"))
    assert {fqn: checks.counts(fqn) for fqn in checks.records} == {
        "Checked.Fine": (0, 0), "Checked.Negative": (0, 1),
        "Checked.Large": (1, 0), "Checked.Unlucky": (1, 0),
        "Checked.Unbounded": (1, 0), "Checked.Unflagged": (1, 0),
        "Checked.Within": (0, 0)}
    broken = ProjectLoader().load(project("parse_errors"))
    assert {fqn: broken.counts(fqn) for fqn in broken.records} == {
        "Broken.Good": (0, 0), "Broken.Bad": (1, 0),
        "Broken.Missing": (1, 0), "Broken.Wide": (1, 0),
        "Broken.After": (1, 0), "Broken.Brace": (1, 0),
        "Broken.Last": (0, 0)}
