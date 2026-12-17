"""Records whose checks stopped early (Record_Checks_Stopped; activity
diagram 3; test plan, section 4.2: the attaching decision table's fatal
column). The check_results project has a failed fatal check (Unlucky), a
check that evaluates to null (Unflagged) and a check with a null operand
(Unbounded), each with a later check that would fail if it ran."""

from dataclasses import replace

import pytest

from trlc_gui.model.loader import ProjectLoader, mark_checks_stopped
from trlc_gui.model.project import (Diagnostic, DiagnosticKind, Field,
                                    Record, TextValue)


def test_a_fatal_or_null_check_stops_that_records_checks(project):
    # lobster-trace: TRLC_GUI.Record_Checks_Stopped
    loaded = ProjectLoader().load(project("check_results"))
    stopped = {fqn for fqn, record in loaded.records.items()
               if record.checks_stopped}
    assert stopped == {"Checked.Unlucky", "Checked.Unflagged",
                       "Checked.Unbounded"}
    # Why it matters: the checks after that point really weren't run, so
    # their failures were never reported.
    messages = {d.record: d.message for d in loaded.diagnostics}
    assert messages["Checked.Unlucky"] == "value is unlucky"
    assert messages["Checked.Unflagged"].startswith("check ok ")
    assert messages["Checked.Unflagged"].endswith(" evaluates to null")
    assert "must not be null" in messages["Checked.Unbounded"]
    for never in ("value is thirteen", "flagged value is negative",
                  "bounded value is negative"):
        assert never not in messages.values()


def test_failed_checks_that_are_not_fatal_stop_nothing(project):
    # lobster-trace: TRLC_GUI.Record_Checks_Stopped
    # Large's error and Negative's warning: their later checks ran.
    loaded = ProjectLoader().load(project("check_results"))
    for fqn in ("Checked.Large", "Checked.Negative", "Checked.Fine",
                "Checked.Within"):
        assert not loaded.records[fqn].checks_stopped


def test_fatal_parse_errors_stop_no_record(project):
    # lobster-trace: TRLC_GUI.Record_Checks_Stopped
    # They are fatal, and attached to records by line, but they stop every
    # record's checks at once: Project.checks says so, not the records.
    loaded = ProjectLoader().load(project("parse_errors"))
    assert any(d.fatal and d.record for d in loaded.diagnostics)
    assert not any(record.checks_stopped
                   for record in loaded.records.values())


def record(fqn):
    return Record(fqn, fqn.split(".")[-1], "T", "P", ("S",), "/p/a.trlc", 7,
                  (Field("value", TextValue("1")),))


def diagnostic(record=None, fatal=True, kind=DiagnosticKind.CHECK_ERROR):
    return Diagnostic("/p/a.trlc", 1, kind, "m", fatal=fatal, record=record)


RECORDS = {"P.A": record("P.A"), "P.B": record("P.B")}


@pytest.mark.parametrize("given, stopped", [
    # Tagged while checking, and fatal: a fatal check, or a null.
    (diagnostic("P.A"), {"P.A"}),
    (diagnostic("P.A", kind=DiagnosticKind.ERROR), {"P.A"}),
    # Tagged, not fatal: an ordinary failed check.
    (diagnostic("P.A", fatal=False), set()),
    # An internal error is tagged but not fatal: Project.checks covers it.
    (diagnostic("P.A", fatal=False, kind=DiagnosticKind.INTERNAL_ERROR),
     set()),
    # Not tagged: a parse error, fatal or not.
    (diagnostic(None), set()),
    # Tagged with a record whose snapshot failed: nothing to mark.
    (diagnostic("P.Gone"), set()),
])
def test_only_a_fatal_diagnostic_from_a_records_checks_stops_them(
        given, stopped):
    # lobster-trace: TRLC_GUI.Record_Checks_Stopped
    records = mark_checks_stopped([given], RECORDS)
    assert {fqn for fqn, r in records.items() if r.checks_stopped} == stopped
    assert set(records) == set(RECORDS)


def test_stopping_keeps_everything_else_of_the_record():
    # lobster-trace: TRLC_GUI.Record_Checks_Stopped
    records = mark_checks_stopped([diagnostic("P.A"), diagnostic("P.A")],
                                  RECORDS)
    assert records["P.A"] == replace(RECORDS["P.A"], checks_stopped=True)
    assert records["P.B"] is RECORDS["P.B"]
