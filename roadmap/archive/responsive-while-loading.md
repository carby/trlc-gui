+++
id = "responsive-while-loading"
title = "Implement and test Responsive_While_Loading"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Responsive_While_Loading` passes in CI"
depends_on = ["use-trlc-api", "tkinter-gui", "one-window"]
closed = 2026-12-16
outcome = "shipped"
shipped_as = "branch responsive-while-loading"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Responsive_While_Loading` (Should):

> While a project is loading, the application shall stay responsive, handling user input within 100 ms, show that it is loading, and keep showing the previously loaded project until the new one is ready.

Why: Large projects can take seconds to load and check, and the user should be able to keep reading the old view in the meantime. 100 ms is about where a delay starts to feel sluggish, and a number makes the requirement testable.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Non-functional.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Responsive_While_Loading` passes in CI.

**2026-12-15, from select-directory:** `App.load()` is synchronous until this item, and ignores a load asked for while one runs, through `App.loading`. Remove that flag here: the newer load wins instead (state diagram 1, `Latest_Load_Wins`), through `loader.busy()` and the generation numbers.

**2026-12-16: shipped in branch responsive-while-loading.** Loads run in the background, with latest-load-wins shipped in the same branch by the user's decision. BackgroundLoader (src/trlc_gui/model/background.py) runs one daemon thread per load and hands a LoadResult back through a Queue; run() catches BaseException and always puts one result, so busy() can't stick. It makes its own ProjectLoader when given none, so cli passes BackgroundLoader() and no longer imports loader (package and component diagrams, test_imports updated). App.load() starts a load, shows "Loading DIR…" in the new StatusBar (banners.py, always packed, one line) and polls every 50 ms (POLL_MS) on the main thread; the shown project stays usable until swap_in. A failed load keeps it and says "Loading failed, see the terminal: ERROR" until the next load; so does an exception in swap_in, a bug, which still goes on to Tkinter. The interim App.loading flag, root.update() and tk busy are gone, ending the interim notes of select-directory, default-to-current-directory and reload. Tests: tests/model/test_background.py (daemon thread, poll never blocks, errors including BaseException); UI tests for loading, failure and the first load; tests/ui/test_responsiveness.py generates 5,000 records and holds the longest gap between 10 ms Tk timer ticks under 100 ms until the project starts being shown. Measured on 2026-12-16: gaps while loading 34-65 ms; showing the 5,000 records (swap_in filling the list in one go on the main thread) 41-49 ms, about 110-134 ms under coverage. By the user's decision that showing time is recorded here only, printed by every run and not held to the limit, reading "while a project is loading" as ending when the result arrives; chunking the list fill would be the remedy if a real project goes over outside coverage. UI test infrastructure changed: a real BackgroundLoader around a thread-safe ScriptedLoader that holds each directory's load until released, and wait_for_load() in conftest; test plan section 2's testability decision updated. Seen to fail on 2026-12-16: busy always false, only Exception caught, a non-daemon thread, a synchronous load, poll_load not rescheduling, status not cleared, error not shown, a second poll loop per load, loading not shown, a swap_in error leaving "Loading…". Found: on 2026-12-16 two existing layout tests (the minimum following the search and status bars, a divider drag) failed intermittently under WSLg on master and this branch alike while the window manager was slow; Xvfb isn't installed here. Also found, by the merge gate: a unit test left a held load running, whose wait gave up 30 s later and printed a trace into another test's stderr, failing test_errors in the gate's run only; every held load in the tests is now released at teardown, and the branch was rebuilt so no commit has the leak. Architecture review: one must-fix (the test plan still described fakes returning results on demand), applied; all should-fixes and nits applied, the F5 and timing ones as the user decided.
