"""Contain_TRLC_Failures: when trlc fails unexpectedly, the load still ends
normally, keeps what was loaded, reports one internal error with its stack
trace, and prints that stack trace to standard error (test plan, section
4.4: fault injection)."""

import pytest
from trlc.errors import Location, TRLC_Error

from trlc_gui.model import loader
from trlc_gui.model.loader import ProjectLoader, TrlcInternalError
from trlc_gui.model.project import DiagnosticKind

LAYOUT_RECORDS = {"Layout.Top", "Layout.B", "Layout.A", "Layout.Deep"}
MINIMAL_RECORDS = {"Minimal.Parent", "Minimal.Child"}



def raises(kind, *args):
    def fail(sm):
        raise kind(*args)
    return fail


def ice_loc(sm):
    sm.mh.ice_loc(Location("model.rsl", 2), "trlc lost its way")


# What trlc can do instead of returning: report an internal error through
# ice_loc(), which ends in sys.exit(1), fail an assert, or raise anything.
FAILURES = {
    "ice_loc": ice_loc,
    "sys.exit": raises(SystemExit, 1),
    "assert": raises(AssertionError, "bad state"),
    "exception": raises(KeyError, "missing"),
}
MESSAGES = {
    "ice_loc": "trlc lost its way",
    "sys.exit": "internal trlc error: SystemExit: 1",
    "assert": "internal trlc error: AssertionError: bad state",
    "exception": "internal trlc error: KeyError: 'missing'",
}
RAISED = {
    "ice_loc": "TrlcInternalError: trlc lost its way",
    "sys.exit": "SystemExit: 1",
    "assert": "AssertionError: bad state",
    "exception": "KeyError: 'missing'",
}


def internal_errors(project):
    return [d for d in project.diagnostics
            if d.kind == DiagnosticKind.INTERNAL_ERROR]


@pytest.mark.parametrize("failure", FAILURES)
def test_a_failure_while_checking_keeps_what_was_parsed(
        project, monkeypatch, capsys, failure):
    # lobster-trace: TRLC_GUI.Contain_TRLC_Failures
    # trlc fails in its last phase, the checks, after every record was
    # parsed: the load returns, with every record, and one internal error.
    directory = project("minimal")
    monkeypatch.setattr(loader.Source_Manager, "perform_checks",
                        FAILURES[failure])
    loaded = ProjectLoader().load(directory)

    assert set(loaded.records) == MINIMAL_RECORDS
    [error] = loaded.diagnostics
    assert error.kind == DiagnosticKind.INTERNAL_ERROR
    assert error.message == MESSAGES[failure]
    assert error.traceback.rstrip().endswith(RAISED[failure])
    # The same stack trace on standard error, and nothing on stdout.
    out, err = capsys.readouterr()
    assert out == ""
    assert err == error.traceback


def test_ice_loc_is_reported_where_trlc_says(project, monkeypatch):
    # lobster-trace: TRLC_GUI.Contain_TRLC_Failures
    monkeypatch.setattr(loader.Source_Manager, "perform_checks",
                        FAILURES["ice_loc"])
    [error] = ProjectLoader().load(project("minimal")).diagnostics
    assert (error.file, error.line) == ("model.rsl", 2)
    assert error.explanation.startswith("please report this to ")


def test_other_failures_are_reported_on_the_directory(project, monkeypatch):
    # lobster-trace: TRLC_GUI.Contain_TRLC_Failures
    # No location comes with them, so they name the project directory.
    directory = project("minimal")
    monkeypatch.setattr(loader.Source_Manager, "perform_checks",
                        FAILURES["sys.exit"])
    [error] = ProjectLoader().load(directory).diagnostics
    assert (error.file, error.line) == (str(directory), None)


@pytest.mark.parametrize("failure", FAILURES)
def test_a_failure_while_registering_loses_only_that_file(
        project, monkeypatch, capsys, failure):
    # lobster-trace: TRLC_GUI.Contain_TRLC_Failures
    # Each file is registered in its own guard: the others still load,
    # and process() still runs.
    directory = project("layout")
    failing = directory / "another" / "b.trlc"
    register_file = loader.Source_Manager.register_file

    def register(sm, file_name, *args, **kwargs):
        if file_name == str(failing):
            FAILURES[failure](sm)
        return register_file(sm, file_name, *args, **kwargs)

    monkeypatch.setattr(loader.Source_Manager, "register_file", register)
    loaded = ProjectLoader().load(directory)

    assert set(loaded.records) == LAYOUT_RECORDS - {"Layout.B"}
    [error] = internal_errors(loaded)
    assert error.message == MESSAGES[failure]
    if failure != "ice_loc":
        assert error.file == str(failing)
    assert error.traceback.rstrip().endswith(RAISED[failure])
    out, err = capsys.readouterr()
    assert out == ""
    assert err == error.traceback


def test_every_file_failing_still_ends_the_load(project, monkeypatch):
    # lobster-trace: TRLC_GUI.Contain_TRLC_Failures
    def register(sm, file_name, *args, **kwargs):
        raise SystemExit(1)

    monkeypatch.setattr(loader.Source_Manager, "register_file", register)
    loaded = ProjectLoader().load(project("minimal"))
    assert loaded.records == {}
    assert len(internal_errors(loaded)) == 2


def test_trlc_error_recovery_does_not_swallow_an_internal_error():
    # lobster-trace: TRLC_GUI.Contain_TRLC_Failures
    # trlc catches TRLC_Error to recover from errors in the files; an
    # internal error must get past those handlers to the loader's guard.
    assert not issubclass(TrlcInternalError, TRLC_Error)
