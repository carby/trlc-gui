+++
id = "reload"
title = "Implement and test Reload"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Reload` passes in CI"
depends_on = ["select-directory"]
closed = 2026-12-16
outcome = "shipped"
shipped_as = "branch reload"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Reload` (Should):

> The application shall let the user reload the current directory to pick up changes made to the files.

Why: Requirements are edited in a text editor while the GUI is open.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Reload` passes in CI.

**2026-12-16: shipped in branch reload.** App.reload() loads the shown project's directory, or requested before the first project arrives (so F5 retries a failed first load), and does nothing with neither. File › Reload shows F5 as its accelerator, and <F5> is bound on root, ahead of standard-shortcuts as Ctrl+O was; F5 has no letter, so no upper-case variant. reload() goes through load(), so the interim loading flag ignores a reload during a load. Until keep-state-on-reload, a reload clears the selection; the search text stays, as on every swap_in. Tests in tests/ui/test_app.py: a real reload of a copy the test edits (a record added, one removed, a new diagnostic), made with shutil rather than the project fixture, which fails a test that changes its copy; Read_Only is checked by snapshot from after the edit, with the edited file's time set back first because file times here are coarser than nanoseconds and a touch in the same tick went unseen. Also F5 and the menu, the shown directory loaded rather than one whose load failed since, the retry before the first project, nothing when nothing was asked for, no nested load. Docs: class, activity, state, sequence and use-case diagrams name File › Reload; test plan 4.3 splits Reload from Keep_State_On_Reload. For later items: standard-shortcuts should still test F5 under its own tag; prompt-reload-on-change's StaleBanner button calls App.reload(); responsive-while-loading removes the loading guard in load() and reload() needs no change; keep-state-on-reload owns the selection across a reload. Architecture review: no must-fix; all should-fixes and nits applied. Seen to fail on 2026-12-16: reloading requested instead of the shown directory, no retry before the first project, no F5, a menu entry doing nothing, loading None, a nested load, and the app touching a project file during reload.
