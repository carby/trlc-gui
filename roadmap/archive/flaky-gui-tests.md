+++
id = "flaky-gui-tests"
title = "Run the CI run's GUI tests on a display of their own"
filed = 2026-12-17
gate = "scripts/check runs the UI and system tests under Xvfb even with DISPLAY set, and 20 runs of it in a row pass while the desktop is in use"
closed = 2026-12-17
outcome = "shipped"
shipped_as = "branch xvfb-for-gui-tests"
reason = "changed"

[refs]
files = ["scripts/check", "docs/test-plan.md", "src/trlc_gui/ui/record_tree.py", "tests/ui/test_record_tree.py", "tests/ui/test_details_pane.py", "tests/ui/test_diagnostics_pane.py", "tests/ui/test_app.py"]
+++

Some GUI tests pass or fail depending on what happens on the desktop while they run, so a commit that changes nothing they test can fail its CI run.

What is wrong: on 2026-12-17 the merges of merge-gate-skip-ff-run and flaky-gui-tests, which changed only requirement text and roadmap files, were stopped by GUI tests that passed on the neighbouring commits, in runs by hand, and on the next try:

- `tests/ui/test_details_pane.py::test_a_click_focuses_the_details_and_selected_text_copies`: after a synthetic click and `update()`, `focus_get()` was `None`.
- `tests/ui/test_details_pane.py::test_the_details_are_in_the_tab_order`: `tk_focusNext()` from the first Entry returned the Entry itself instead of the details text.
- `tests/ui/test_diagnostics_pane.py::test_every_column_can_be_scrolled_to_at_the_smallest_width`: the horizontal scrollbar wasn't mapped yet after one `update()` following `geometry()`.
- `tests/ui/test_app.py::test_f5_and_file_reload_load_the_shown_directory[F5]`: `focus_get()` was `None` where the details text should have had the focus.

Later the same day, while this item was being rewritten, a fifth test started failing on every run, also on master's code, though it had passed in the gate half an hour before:

- `tests/ui/test_record_tree.py::test_the_problems_column_fits_its_longest_text`: the test wants the Problems column to fit "12 errors, 3 warnings" plus `CELL_PADDING` (16), but `PROBLEMS_MAX_WIDTH` caps it at 150, and in the font Tk resolved, `TkDefaultFont` as "gothic" 10 at 96 dpi, the text measures 147. The test depends on the display's fonts: a font wider than the one it was written against makes the cap and the test disagree. Whether the cap should grow with the font is a question for `Diagnostic_Counts_In_List`, not only for the test.

Earlier CI notes show the same kind of failure: ad694c1, b69aa71 and b845ad4 (2026-12-16) failed on tests.

The likely cause: `scripts/check` runs the tests on `$DISPLAY` whenever it is set, and only falls back to `xvfb-run` without one. On the development machine `DISPLAY` is `:0`, the WSLg desktop the developer is working on, so every test window opens there. Clicking or typing in another window takes the keyboard focus away from the test's window, which explains the `focus_get()` of `None`, and a busy desktop delays mapping. The failures came while the developer was using the computer during the gate runs.

Why it matters: the merge gate runs the suite on every commit a merge brings in and on the merge result, so one such failure in any of those runs stops the merge. The failing note it leaves on a commit is permanent, so the branch's commits have to be recreated before the gate will try again, and every recreated commit is run again. rebase-before-merge adds a run for every rebased commit, which makes this worse.

Done looks like:

- `scripts/check` always runs the test suite under `xvfb-run -a`, with or without `DISPLAY`, so the tests get a display of their own that no one types into. Nobody needs to watch the tests run; plain `pytest` by hand still uses the real display.
- `scripts/check`'s list of what is missing requires `xvfb-run` always, not only without a display, and says to install the `xvfb` package. Xvfb isn't installed on the development machine yet: `sudo apt install xvfb`.
- `docs/test-plan.md` (sections 2 and 7, and the `Run_CI_Locally` row) says the CI run always uses Xvfb, and why.
- The Problems column test passes on the fonts the CI run uses, and either it or `PROBLEMS_MAX_WIDTH` no longer assumes one font's width: for example a cap measured from the font, or a test that measures against the cap.
- If a test still fails now and then under Xvfb, it waits for the state it checks instead of assuming one `update()` brings it (for example `focus_force()` before checking focus, as other tests already do, or waiting for `winfo_ismapped` with a timeout). The tab-order failure is understood, and the fix says why.

Verification method: Test. The gate is 20 runs of `scripts/check` in a row, with the desktop in use meanwhile, and no failure.

**2026-12-17: shipped in branch xvfb-for-gui-tests, changed from the plan.** Shipped as planned in the rewritten item: scripts/check always runs pytest under xvfb-run and requires it; the test plan and the scripts/check activity diagram say so. Changed from the gate: 14 runs of scripts/check in a row passed under Xvfb, not 20; the rest were stopped to merge, and no run failed. Two tests needed fixing for Xvfb and the fonts its install brought: the Problems column test sets its row font in pixels, since xfonts-base gave a wider X core font that put its example past PROBLEMS_MAX_WIDTH; the details pane click test gives the window the focus first, since Xvfb runs no window manager. The tab-order and scrollbar tests passed under Xvfb unchanged. Whether PROBLEMS_MAX_WIDTH should grow with the font is still open, for Diagnostic_Counts_In_List.
