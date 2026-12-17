"""FileWatcher: compares the disk with the shown project's stamps on its
own thread (Prompt_Reload_On_Change; activity diagram 6, state diagram 2;
test plan, section 4.1). No display needed: it has no Tkinter."""

import shutil
import time
from pathlib import Path

import pytest
from conftest import PROJECTS, snapshot

from trlc_gui.model import watcher as watcher_module
from trlc_gui.model.loader import ProjectLoader
from trlc_gui.model.watcher import (INTERVAL, MAX_INTERVAL, FileWatcher,
                                    scan)

A = Path("/p/a.trlc")
B = Path("/p/b.trlc")
STAMPS = {A: (100, 10), B: (200, 20)}


class Disk:
    """A fake disk for the watcher: scan() returns files, and notes each
    call. during, if set, runs in the middle of a scan. The clock moves
    on by took seconds during each scan."""

    def __init__(self, files=None, took=0.0):
        self.files = dict(STAMPS if files is None else files)
        self.took = took
        self.now = 0.0
        self.scans = []
        self.during = None

    def scan(self, directory):
        self.scans.append(directory)
        if self.during:
            self.during()
        self.now += self.took
        return dict(self.files)

    def clock(self):
        return self.now


@pytest.fixture
def disk():
    return Disk()


@pytest.fixture
def watcher(disk):
    return FileWatcher(scan=disk.scan, clock=disk.clock)


def test_nothing_to_compare_before_the_first_watch(watcher, disk):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    # Not watching: no project yet. No scan runs.
    watcher.step()
    assert watcher.changed() is None and disk.scans == []


def test_after_watch_it_is_none_until_compared(watcher, disk):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    watcher.watch(Path("/p"), STAMPS)
    assert watcher.changed() is None
    watcher.step()
    assert disk.scans == [Path("/p")] and watcher.changed() is False


@pytest.mark.parametrize("change", [
    {**STAMPS, Path("/p/c.trlc"): (300, 30)},  # added
    {A: STAMPS[A]},  # deleted
    {A: (100, 11), B: STAMPS[B]},  # size changed
    {A: (101, 10), B: STAMPS[B]},  # mtime changed, same size
    {},  # the directory is gone
])
def test_each_kind_of_change_is_a_difference(watcher, disk, change):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    watcher.watch(Path("/p"), STAMPS)
    disk.files = change
    watcher.step()
    assert watcher.changed() is True


def test_files_appearing_in_a_missing_directory_are_a_difference(watcher,
                                                                 disk):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    # A project loaded from a missing directory has no stamps.
    watcher.watch(Path("/p"), {})
    disk.files = {}
    watcher.step()
    assert watcher.changed() is False
    disk.files = STAMPS
    watcher.step()
    assert watcher.changed() is True


def test_once_different_it_stays_so_without_scanning_until_watch(watcher,
                                                                 disk):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    watcher.watch(Path("/p"), STAMPS)
    disk.files = {}
    watcher.step()
    disk.files = STAMPS
    for _ in range(3):
        watcher.step()
    assert watcher.changed() is True and len(disk.scans) == 1
    # A reload: watch() starts over.
    watcher.watch(Path("/p"), STAMPS)
    assert watcher.changed() is None
    watcher.step()
    assert watcher.changed() is False


def test_a_change_after_a_match_is_found(watcher, disk):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    watcher.watch(Path("/p"), STAMPS)
    watcher.step()
    disk.files = {A: STAMPS[A]}
    watcher.step()
    assert watcher.changed() is True


def test_a_scan_overlapping_watch_is_thrown_away(watcher, disk):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    # The scan was of the old project: its result must not count against
    # the new one.
    watcher.watch(Path("/old"), {})
    disk.during = lambda: watcher.watch(Path("/p"), STAMPS)
    disk.files = {}
    watcher.step()
    assert watcher.changed() is None
    disk.during = None
    disk.files = STAMPS
    watcher.step()
    assert disk.scans == [Path("/old"), Path("/p")]
    assert watcher.changed() is False


@pytest.mark.parametrize("took, interval", [
    (0.1, INTERVAL),  # exactly 10%: not slow
    (0.1001, 2 * INTERVAL),  # just over
])
def test_a_slow_scan_doubles_the_interval(disk, took, interval):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    disk.took = took
    watcher = FileWatcher(scan=disk.scan, clock=disk.clock)
    watcher.watch(Path("/p"), STAMPS)
    watcher.step()
    assert watcher.interval == interval


def test_the_interval_stops_at_30_s_and_watch_resets_it(disk):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    disk.took = 100.0
    watcher = FileWatcher(scan=disk.scan, clock=disk.clock)
    watcher.watch(Path("/p"), STAMPS)
    for _ in range(10):
        watcher.step()
    assert watcher.interval == MAX_INTERVAL
    watcher.watch(Path("/p"), STAMPS)
    assert watcher.interval == INTERVAL


def test_scan_sees_what_the_loader_stamped(project):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    # lobster-trace: TRLC_GUI.Discover_Files
    # The same files, by the same rules: an unchanged project matches.
    loaded = ProjectLoader().load(project("layout"))
    assert loaded.stamps and scan(loaded.directory) == dict(loaded.stamps)


def test_scan_of_a_missing_directory_is_empty(tmp_path):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    assert scan(tmp_path / "missing") == {}


def test_scan_of_a_directory_it_cannot_read_is_empty(tmp_path):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    # Any OSError, such as a file where the directory was.
    (tmp_path / "file").write_text("")
    assert scan(tmp_path / "file") == {}


def test_the_thread_notices_an_edit_and_only_reads(tmp_path, monkeypatch):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    # lobster-trace: TRLC_GUI.Read_Only
    # The real thread on real files: watch() wakes it at once, and an
    # edit is seen within a few seconds. The watcher itself changes
    # nothing on disk. With a minute's interval, only the wake-up can
    # answer within the test's 15 s.
    monkeypatch.setattr(watcher_module, "INTERVAL", 60.0)
    directory = tmp_path / "copy"
    shutil.copytree(PROJECTS / "minimal", directory, symlinks=True)
    loaded = ProjectLoader().load(directory)
    watcher = FileWatcher()
    watcher.start()
    watcher.watch(loaded.directory, loaded.stamps)

    def wait_for(expected):
        deadline = time.monotonic() + 15
        while watcher.changed() is not expected:
            assert time.monotonic() < deadline, f"never {expected}"
            time.sleep(0.01)

    before = snapshot(directory)
    wait_for(False)
    assert snapshot(directory) == before
    (directory / "more.trlc").write_text("package Minimal\n")
    # A reload's watch() wakes it again; it then compares at once.
    watcher.watch(loaded.directory, loaded.stamps)
    wait_for(True)
    # differs stays True: the thread is idle from here on.


def test_an_error_in_a_scan_is_printed_and_watching_goes_on(
        tmp_path, monkeypatch, capsys):
    # lobster-trace: TRLC_GUI.Prompt_Reload_On_Change
    # lobster-trace: TRLC_GUI.Errors_To_Stderr
    # A bug in one pass mustn't end the thread: a stale view would stop
    # looking stale.
    monkeypatch.setattr(watcher_module, "INTERVAL", 0.05)
    failures = [RuntimeError("scan broke")]

    def flaky(directory):
        if failures:
            raise failures.pop()
        return dict(STAMPS)

    watcher = FileWatcher(scan=flaky)
    watcher.start()
    watcher.watch(Path("/p"), STAMPS)
    deadline = time.monotonic() + 15
    while watcher.changed() is None:
        assert time.monotonic() < deadline, "watching stopped"
        time.sleep(0.01)
    assert watcher.changed() is False
    err = capsys.readouterr().err
    assert "Traceback" in err and "RuntimeError: scan broke" in err
    # Idle from here on: differs is True against no stamps.
    watcher.watch(Path("/p"), {})
