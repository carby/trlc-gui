"""Whether trlc ran the user-defined checks, and what stopped them
(Checks_Not_Run; activity diagram 2; test plan, section 4.2: the checks
status decision table, and the pin to trlc)."""

import inspect

import pytest
from trlc import ast
from trlc.trlc import Source_Manager

from trlc_gui.model.loader import (CollectingMessageHandler, ProjectLoader,
                                   TrackingSourceManager)
from trlc_gui.model.project import ChecksStatus, DiagnosticKind

# trlc 4.0.0's Source_Manager.perform_checks(), which
# TrackingSourceManager.perform_checks() copies. When trlc changes it,
# this fails first: copy the change, then update this text.
CHECKS_LOOP = '''\
    def perform_checks(self) -> bool:
        # lobster-trace: LRM.Order_Of_Evaluation_Unordered
        ok = True
        for package in self.stab.values(ast.Package):
            for obj in package.symbols.values(ast.Record_Object):
                try:
                    if not obj.perform_checks(self.mh, self.stab):
                        ok = False
                except TRLC_Error:
                    ok = False

        return ok
'''


def test_the_copied_checks_loop_matches_trlc():
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    assert inspect.getsource(Source_Manager.perform_checks) == CHECKS_LOOP


def test_checks_that_ran_are_complete(project):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    # check_results: the checks ran, and found problems.
    loaded = ProjectLoader().load(project("check_results"))
    assert loaded.checks is ChecksStatus.COMPLETE
    assert loaded.checks_skipped_by is None
    # Each check diagnostic is tagged with its record by trlc's loop.
    assert [d.record for d in loaded.diagnostics] == [
        "Checked.Large", "Checked.Negative", "Checked.Unbounded",
        "Checked.Unflagged", "Checked.Unlucky"]


@pytest.mark.parametrize("name, file, line, message", [
    # An error in the model.
    ("model_error", "model.rsl", 4, "unknown symbol Integr"),
    # An error in a requirement file: the first of several.
    ("parse_errors", "items.trlc", 9,
     "expected integer literal, encountered string literal instead"),
])
def test_an_error_before_the_checks_means_they_were_not_run(
        project, name, file, line, message):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    loaded = ProjectLoader().load(project(name))
    cause = loaded.checks_skipped_by
    assert loaded.checks is ChecksStatus.NOT_RUN
    assert (cause.file.endswith(file), cause.line, cause.message) == (
        True, line, message)
    assert cause in loaded.diagnostics  # the attached one, as listed


def test_an_unresolved_reference_means_they_were_not_run(tmp_path):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    (tmp_path / "model.rsl").write_text(
        "package P\ntype Item {\n  parent optional Item\n}\n")
    (tmp_path / "items.trlc").write_text(
        "package P\nItem A {\n  parent = Missing\n}\n")
    loaded = ProjectLoader().load(tmp_path)
    assert loaded.checks is ChecksStatus.NOT_RUN
    assert loaded.checks_skipped_by.line == 3
    assert "Missing" in loaded.checks_skipped_by.message


def test_a_missing_directory_means_they_were_not_run(tmp_path):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    loaded = ProjectLoader().load(tmp_path / "gone")
    assert loaded.checks is ChecksStatus.NOT_RUN
    assert loaded.checks_skipped_by == loaded.diagnostics[0]
    assert loaded.checks_skipped_by.message.startswith("cannot read ")


def test_an_unreadable_file_is_not_named_as_the_cause(project, monkeypatch):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    # The loader's own error comes first, but trlc's model error is what
    # stopped the checks.
    register_file = Source_Manager.register_file

    def register(sm, name):
        if name.endswith("items.trlc"):
            raise PermissionError(13, "Permission denied")
        return register_file(sm, name)

    monkeypatch.setattr(Source_Manager, "register_file", register)
    loaded = ProjectLoader().load(project("model_error"))
    assert loaded.diagnostics[0].message.startswith("cannot read ")
    assert loaded.checks is ChecksStatus.NOT_RUN
    assert loaded.checks_skipped_by.message == "unknown symbol Integr"


def test_an_internal_error_inside_the_checks_stops_them(project,
                                                       monkeypatch,
                                                       capsys):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    # Large's checks report its check error, then fail, which ends the
    # loop: STOPPED, named by that internal error. Neither the check error
    # nor an internal error from before the checks is the cause.
    directory = project("check_results")
    (directory / "extra.trlc").write_text("package Checked\n")
    perform_checks = ast.Record_Object.perform_checks
    register_file = Source_Manager.register_file

    def failing(obj, mh, stab):
        result = perform_checks(obj, mh, stab)
        if obj.name == "Large":
            raise KeyError("missing")
        return result

    def register(sm, name):
        if name.endswith("extra.trlc"):
            raise KeyError("while registering")
        return register_file(sm, name)

    monkeypatch.setattr(ast.Record_Object, "perform_checks", failing)
    monkeypatch.setattr(Source_Manager, "register_file", register)
    loaded = ProjectLoader().load(directory)
    (directory / "extra.trlc").unlink()
    assert loaded.checks is ChecksStatus.STOPPED
    kinds = [d.kind for d in loaded.diagnostics]
    assert kinds.count(DiagnosticKind.INTERNAL_ERROR) == 2
    assert DiagnosticKind.CHECK_ERROR in kinds
    cause = loaded.checks_skipped_by
    assert cause.kind is DiagnosticKind.INTERNAL_ERROR
    assert cause.message == "internal trlc error: KeyError: 'missing'"


def test_no_internal_error_after_the_checks_started_names_none(project,
                                                              monkeypatch):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    # Can't happen with trlc as it is; then the banner names no cause.
    def unfinished(sm):
        sm.checks_started = True
        return True

    monkeypatch.setattr(TrackingSourceManager, "perform_checks", unfinished)
    loaded = ProjectLoader().load(project("minimal"))
    assert loaded.checks is ChecksStatus.STOPPED
    assert loaded.checks_skipped_by is None


def test_the_record_is_forgotten_once_the_checks_end(project, monkeypatch,
                                                     capsys):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    # An internal error that ends the loop is reported after it, and is
    # tagged with no record by the loop.
    def failing(obj, mh, stab):
        raise KeyError("missing")

    current = []
    internal_error = CollectingMessageHandler.internal_error

    def spy(mh, *args, **kwargs):
        current.append(mh.current_record)
        return internal_error(mh, *args, **kwargs)

    monkeypatch.setattr(ast.Record_Object, "perform_checks", failing)
    monkeypatch.setattr(CollectingMessageHandler, "internal_error", spy)
    ProjectLoader().load(project("minimal"))
    assert current == [None]


def test_a_fatal_check_ends_only_its_own_records_checks(tmp_path):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    # trlc raises TRLC_Error for a failed fatal check; the loop goes on to
    # the next record, so the checks still complete.
    (tmp_path / "model.rsl").write_text(
        "package P\ntype Item {\n  value Integer\n}\n"
        "checks Item {\n  value > 0, fatal \"must be positive\"\n"
        "  value > 5, warning \"small\"\n}\n")
    (tmp_path / "items.trlc").write_text(
        "package P\nItem A {\n  value = 0\n}\nItem B {\n  value = 1\n}\n")
    loaded = ProjectLoader().load(tmp_path)
    assert loaded.checks is ChecksStatus.COMPLETE
    assert [(d.record, d.kind, d.message) for d in loaded.diagnostics] == [
        ("P.A", DiagnosticKind.CHECK_ERROR, "must be positive"),
        ("P.B", DiagnosticKind.CHECK_WARNING, "small"),
    ]


def test_an_internal_error_while_processing_means_not_run(project,
                                                          monkeypatch,
                                                          capsys):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    # trlc fails while parsing: process() ends before the checks.
    from trlc.parser import Parser

    def failing(parser, *args, **kwargs):
        raise KeyError("while parsing")

    monkeypatch.setattr(Parser, "parse_trlc_file", failing)
    loaded = ProjectLoader().load(project("minimal"))
    assert loaded.checks is ChecksStatus.NOT_RUN
    assert loaded.checks_skipped_by.kind is DiagnosticKind.INTERNAL_ERROR
    assert "while parsing" in loaded.checks_skipped_by.message


def test_an_error_after_processing_is_never_the_cause(project, monkeypatch,
                                                     capsys):
    # lobster-trace: TRLC_GUI.Checks_Not_Run
    # The snapshot's internal errors come after process(): they didn't
    # stop the checks, so an unfinished loop with none of its own names
    # no cause.
    def unfinished(sm):
        sm.checks_started = True
        return True

    def failing(obj):
        raise KeyError("while copying")

    monkeypatch.setattr(TrackingSourceManager, "perform_checks", unfinished)
    monkeypatch.setattr(ProjectLoader, "snapshot_record",
                        staticmethod(failing))
    loaded = ProjectLoader().load(project("minimal"))
    assert loaded.checks is ChecksStatus.STOPPED
    assert any(d.kind is DiagnosticKind.INTERNAL_ERROR
               for d in loaded.diagnostics)
    assert loaded.checks_skipped_by is None
