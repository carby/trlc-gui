+++
id = "prompt-reload-on-change"
title = "Implement and test Prompt_Reload_On_Change"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Prompt_Reload_On_Change` passes in CI; the manual checklist step is written"
depends_on = ["reload", "discover-files"]
closed = 2026-12-16
outcome = "shipped"
shipped_as = "branch prompt-reload-on-change"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Prompt_Reload_On_Change` (Should):

> When a .rsl, .trlc or .trlc.md file in the loaded directory is added, changed or deleted on disk, the application shall show a reload button that stays visible until the user reloads, shall not let the user dismiss it, and shall not reload until the user asks.

Why: Keeps the view from silently going stale while files are edited elsewhere, without resetting the user's selection or scroll position unexpectedly. The button cannot be dismissed, so a stale view always looks stale.

Not implemented yet. Verification method from the test plan, section 5: Test, Demonstration. Level: Unit (watcher), UI, manual.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Prompt_Reload_On_Change` passes in CI; the manual checklist step is written.

**2026-12-15, from checks-not-run:** `ChecksBanner` packs itself into `App.banners` when first shown. Give `StaleBanner` a fixed place beside it, with `pack(before=...)` or grid rows, so the two banners' order doesn't depend on which showed first.

**2026-12-16: shipped in branch prompt-reload-on-change.** FileWatcher (src/trlc_gui/model/watcher.py) compares the disk with the shown project's stamps on its own daemon thread, with discover_files() and stamp_files() as the loader uses, so it watches exactly the files trlc loads and only reads them. watch() resets the interval to 1 s and wakes the thread at once; a scan overlapping watch() is thrown away; once a difference is seen, differs stays True and scanning stops until the next watch(); a scan taking over 10% of the interval doubles it, up to 30 s; a missing or unreadable directory scans as no files; an unexpected error in a scan is printed and watching goes on. App.run() starts it and poll_files(), every second; swap_in() hides the banner at once for another directory, then, before any view, calls watch() and sets checking. StaleBanner (banners.py): "Files changed on disk since this project was loaded." and a Reload button calling App.reload(); no way to dismiss it; nothing reloads by itself. Decided here: only the first answer after a swap (App.checking) can hide the banner, since test plan 4.3 says a False while stale must change nothing and state diagram 2 has no exit from Stale but a swap; it behaves as the diagram. Banner order, answering checks-not-run's note: StaleBanner packs itself before the first pack slave of the banners frame and ChecksBanner packs itself last, so the stale banner is always above, whichever showed first. App lifts the banners frame so Tab keeps the search field first and puts the Reload button after the diagnostics; keyboard-navigation should re-check this. cli passes FileWatcher(). FakeWatcher moved to tests/conftest.py. Tests: tests/model/test_watcher.py (fake disk and clock: each kind of difference, missing and unreadable directories, overlap, backoff at exactly and just over 10%, the cap and reset, scan equals the loader's stamps, the real thread woken by watch() under a 60 s interval, Read_Only, an error in a scan); UI tests for every transition of state diagram 2, the order, tab order, no reload by itself, not dismissable, the button, a failed load, a view failing in swap_in, and one with the real watcher and loader on an edited copy. Manual checklist step 3 written out. Known limits of comparing (mtime_ns, size): an edit keeping the size within one mtime tick is missed (coarse filesystems such as FAT, some SMB shares, maybe WSL's /mnt/c); stamps are taken before trlc reads the files, so an edit during a load shows the banner even if the view is current (conservative by design); the watched directory is the one resolved at load, so a re-pointed directory symlink goes unnoticed until it is opened again; a change shows within about 2 s, up to about 31 s after backoff in a huge tree. The watcher's thread is never stopped; the real-thread tests leave theirs idle. For keep-state-on-reload: its same-directory branch of swap_in must keep the banner and checking logic, and another directory must still hide the banner at once (fresh-state-on-open). Seen to fail on 2026-12-16: scanning on once different, an overlapping scan kept, backoff at exactly 10%, no 30 s cap, watch() keeping the slow interval, watch() not waking the thread, only a missing directory handled, a later False hiding the banner, another directory keeping it, swap_in not telling the watcher or telling it after the views, run() not starting it, the banner packed last, the Reload button first in the tab order, the thread dying on an error. Architecture review: no must-fix; all should-fixes and nits applied.
