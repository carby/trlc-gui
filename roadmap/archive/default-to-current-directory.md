+++
id = "default-to-current-directory"
title = "Implement and test Default_To_Current_Directory"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Default_To_Current_Directory` passes in CI"
milestone = ["minimal"]
depends_on = ["command-line-launch", "discover-files"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch default-to-current-directory"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Default_To_Current_Directory` (Must):

> When started without a directory argument, the application shall load the current working directory immediately, without asking the user to choose one.

Why: The usual workflow is to stand in a project and launch the GUI; the requirement files may be in a subfolder such as requirements/ or directly in the project root, and Discover_Files finds them either way.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: System, UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Default_To_Current_Directory` passes in CI.

**2026-12-15: shipped in branch default-to-current-directory.** trlc-gui with no argument loads the current working directory, with no dialog. cli.main() reads Path.cwd() before Tk() (a deleted current directory: one line on stderr, status 1, no window), creates a ProjectLoader (imported late, so --help loads neither Tkinter nor trlc) and calls App.run(directory), which schedules load() with after_idle and runs the main loop. By the user's decision, until responsive-while-loading the load is synchronous in the UI thread: App.load() sets requested, calls root.update() so the window is drawn first, holds the window with tk busy (watch cursor over every widget, clicks held) and releases it even when the load raises; an exception goes to Tkinter's handler. The package diagram and import rules now let cli import the loader and the watcher it creates (late), resolving a contradiction with the class diagrams, which had cli create them; the interim cli-to-loader edge is drawn. Tests: cli.main() in a chdir'd layout project lists exactly its records and opens no dialog or other window (the system-level check, per test plan 4.5); App.run() loads from Tk's real main loop, after an Expose, busy while loading and not after; a failing load leaves the window usable. Architecture review: no must-fix; all should-fixes applied, except that wait_visibility() was replaced by update(), since tkwait visibility can wait forever on a window already visible. Seen to fail on 2026-12-15: loading another directory or none, run not loading, loading before the main loop, an error swallowed, no busy state, busy kept on failure, requested not set, no deleted-cwd check. Seen to survive: removing the update() before the load, since on this machine the window system's draw request always arrives before Tk goes idle, so the blank window it guards against can't be produced in a test here.
