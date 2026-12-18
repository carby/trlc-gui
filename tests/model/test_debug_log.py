"""Debug_Option, model level: what a load logs to the trlc_gui loggers.
Silent unless something turns DEBUG on, as cli does for --debug."""

import logging
import re

import pytest

from trlc_gui.model.background import BackgroundLoader, CollectorPause
from trlc_gui.model.loader import ProjectLoader

from test_background import FakeGC, held, poll_until_result  # noqa: F401


@pytest.fixture
def debug(caplog):
    caplog.set_level(logging.DEBUG, logger="trlc_gui")
    return caplog


def messages(caplog, logger):
    return [record.getMessage() for record in caplog.records
            if record.name == logger]


def test_a_load_logs_its_files_records_time_and_diagnostics(debug,
                                                           project):
    # lobster-trace: TRLC_GUI.Debug_Option
    directory = project("check_results").resolve()
    loaded = ProjectLoader().load(directory)
    logged = messages(debug, "trlc_gui.model.loader")
    assert logged[0] == f"loading {directory}"
    assert logged[1] == "found 2 files"
    assert logged[2:4] == [f"file {directory / 'items.trlc'}",
                           f"file {directory / 'model.rsl'}"]
    assert [m for m in logged if m.startswith("record ")] == [
        f"record {fqn}" for fqn in loaded.records]
    # Each diagnostic's location and kind, in the views' file names.
    assert [m for m in logged if m.startswith(("items.trlc", "model.rsl"))
            ] == [f"{d.shown_file(directory)}:{d.line}: {d.kind.value}:"
                  f" {d.message}" for d in loaded.diagnostics]
    assert "items.trlc:12: check error: " in "\n".join(logged)
    assert re.fullmatch(
        rf"loaded {re.escape(str(directory))} in \d+\.\d{{3}} s:"
        rf" {len(loaded.records)} records, {len(loaded.diagnostics)}"
        r" diagnostics, checks complete", logged[-1])


def test_a_diagnostic_without_a_line_is_logged_by_its_file(debug, tmp_path):
    # lobster-trace: TRLC_GUI.Debug_Option
    # The project directory itself, missing: no line, no files, no trlc.
    missing = tmp_path / "missing"
    ProjectLoader().load(missing)
    logged = messages(debug, "trlc_gui.model.loader")
    assert logged[1] == (f"{missing}: error: cannot read {missing}:"
                         " No such file or directory")
    assert re.fullmatch(r"loaded .* 0 records, 1 diagnostics,"
                        r" checks not run", logged[-1])


def test_nothing_is_logged_unless_debug_is_on(caplog, project,
                                             monkeypatch):
    # lobster-trace: TRLC_GUI.Debug_Option
    # Nor are the records and diagnostics walked for it: a large project
    # pays nothing without --debug.
    from trlc_gui.model import loader

    def walked(*args):
        raise AssertionError("log_load() ran without DEBUG on")

    monkeypatch.setattr(loader, "log_load", walked)
    caplog.set_level(logging.INFO, logger="trlc_gui")
    ProjectLoader().load(project("check_results"))
    assert caplog.records == []


def test_the_background_logs_each_start_and_each_dropped_load(debug, held):
    # lobster-trace: TRLC_GUI.Debug_Option
    # Latest_Load_Wins made visible: which loads ran, and which lost.
    background = BackgroundLoader(held, CollectorPause(FakeGC()))
    background.start("old")
    background.start("new")
    # The old load's result queued, its thread ended, before the new one
    # finishes: poll() drops it on the way.
    held.release("old")
    held.wait_done("old")
    held.thread_of["old"].join(30)
    held.release("new")
    poll_until_result(background)
    assert messages(debug, "trlc_gui.model.background") == [
        "load 1 started: old", "load 2 started: new",
        "load 1 dropped: load 2 is newer"]
