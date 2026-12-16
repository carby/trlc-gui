"""Watch the shown project's files on disk (Prompt_Reload_On_Change).
Activity diagram 6; state diagram 2.

FileWatcher compares the disk with the stamps of the project on screen,
on its own daemon thread, so a scan never freezes the window, even in a
huge directory (Responsive_While_Loading). It uses discover_files(), as
the loader does, so it watches exactly the files trlc loads
(Discover_Files), and only reads them (Read_Only). No Tkinter here: App
reads changed() from the Tk main thread, every second.
"""

import threading
import time
import traceback

from trlc_gui.model.discovery import discover_files, stamp_files

# Seconds between scans, and the most a slow scan can stretch that to.
INTERVAL = 1.0
MAX_INTERVAL = 30.0
# A scan taking longer than this share of the interval doubles it.
SLOW = 0.1


def scan(directory):
    """The (mtime, size) of every file trlc would load from directory now.
    A missing or unreadable directory scans as no files, and an unreadable
    subdirectory is skipped: the loader already reports both."""
    try:
        paths = discover_files(directory)
    except OSError:
        return {}
    return stamp_files(paths)


class FileWatcher:
    """Tells App whether the files on disk differ from the shown project's.

    watch() and changed() run on the main thread, and are short: they
    only take the lock. The scanning is done by run() on the watcher's
    thread, outside the lock.
    """

    def __init__(self, scan=scan, clock=time.monotonic):
        """scan and clock are for tests: a fake disk, a fake time."""
        self.scan = scan
        self.clock = clock
        self.directory = None
        self.stamps = None  # None until the first watch(): nothing shown
        self.differs = None
        self.watch_count = 0
        self.interval = INTERVAL
        self.lock = threading.Lock()
        self.wake = threading.Event()

    def start(self):
        """Start the watcher thread. A daemon, so quitting never waits on
        it."""
        threading.Thread(target=self.run, name="watcher",
                         daemon=True).start()

    def watch(self, directory, stamps):
        """Compare the disk with these stamps from now on: those of the
        project just swapped in. changed() is None until they have been
        compared, which starts at once."""
        with self.lock:
            self.directory = directory
            self.stamps = dict(stamps)
            self.differs = None
            self.watch_count += 1
            self.interval = INTERVAL
        self.wake.set()

    def changed(self):
        """None until the disk has been compared with the stamps of the
        last watch(); then whether it differs. Once True, it stays True
        until the next watch()."""
        with self.lock:
            return self.differs

    def run(self):
        """The watcher thread: a step() each interval, or at once when
        watch() wakes it. An unexpected error in a step is a bug: its
        stack trace goes to stderr (Errors_To_Stderr), and watching goes
        on, so a stale view doesn't stop looking stale."""
        while True:
            with self.lock:
                interval = self.interval
            self.wake.wait(interval)
            self.wake.clear()
            try:
                self.step()
            except Exception as error:
                traceback.print_exception(error)

    def step(self):
        """Scan once, unless there is nothing to compare with, or a
        difference was found already: there is nothing more to find out
        until the user reloads."""
        with self.lock:
            if self.stamps is None or self.differs:
                return
            directory, stamps = self.directory, self.stamps
            count, interval = self.watch_count, self.interval
        began = self.clock()
        current = self.scan(directory)
        took = self.clock() - began
        with self.lock:
            if count != self.watch_count:
                # watch() came in during the scan: it was of the old
                # project's directory and stamps.
                return
            self.differs = current != stamps
            if took > SLOW * interval:
                # Such as trlc-gui started in $HOME: scan less often.
                self.interval = min(2 * interval, MAX_INTERVAL)
