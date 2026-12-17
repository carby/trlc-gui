+++
id = "flaky-gui-tests"
title = "Make the timing-dependent GUI tests stable"
bucket = "now"
rank = 1
filed = 2026-12-17
gate = "20 runs of pytest tests/ui on a loaded machine pass with no failure"

[refs]
files = ["tests/ui/test_details_pane.py", "tests/ui/test_diagnostics_pane.py"]
+++

Some GUI tests pass or fail depending on timing, so a commit that changes nothing they test can fail its CI run.

What is wrong: on 2026-12-17 the merge of branch merge-gate-skip-ff-run, which changed only requirement text and roadmap files, was stopped by GUI tests that passed on the neighbouring commits and in three runs by hand:

- `tests/ui/test_details_pane.py::test_a_click_focuses_the_details_and_selected_text_copies`: after a synthetic click and `update()`, `focus_get()` was `None`. The test assumes the window has the keyboard focus, which the window manager may not have given it yet.
- `tests/ui/test_details_pane.py::test_the_details_are_in_the_tab_order`: `tk_focusNext()` from the first Entry returned the Entry itself instead of the details text.
- `tests/ui/test_diagnostics_pane.py::test_every_column_can_be_scrolled_to_at_the_smallest_width`: the horizontal scrollbar wasn't mapped yet after one `update()` following `geometry()`.

The machine was slow during that merge: most runs took about 6 minutes against 2:40 for the first. Earlier CI notes show the same kind of failure: ad694c1, b69aa71 and b845ad4 (2026-12-16) failed on tests.

Why it matters: the merge gate runs the suite on every commit a merge brings in and on the merge result, so one flaky test failing in any of those runs stops the merge. The failing note it leaves on a commit is permanent, so the branch's commits have to be recreated before the gate will try again, and every recreated commit is run again. rebase-before-merge adds a run for every rebased commit, which makes this worse.

Done looks like:

- These three tests, and any other GUI test that depends on the window manager's timing (focus, mapping, geometry), wait for the state they check instead of assuming one `update()` brings it, or set it up so they don't depend on it (for example `focus_force()` before checking focus, as other tests already do, or waiting for `<Map>`/`winfo_ismapped` with a timeout).
- The tab-order test is understood: why `tk_focusNext()` skipped the details text, and the fix says so.
- The UI tests pass repeatedly under load, for example 20 runs of `pytest tests/ui` while the machine is busy, with no failure.

Verification method: Test. The gate is that loaded run.
