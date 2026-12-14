+++
id = "discover-files"
title = "Implement and test Discover_Files"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Discover_Files` passes in CI"
milestone = ["minimal"]
depends_on = ["python-project"]
closed = 2026-12-14
outcome = "shipped"
shipped_as = "branch discover-files"
reason = "as-planned"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Discover_Files` (Must):

> The application shall find all .rsl, .trlc and .trlc.md files in the chosen directory and its subdirectories at any depth, without assuming a particular folder name or layout, and shall skip bazel-* directories as the trlc command-line tool does by default.

Why: These are the files the trlc command-line tool loads from a directory, so the GUI shows the same records.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Unit.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Discover_Files` passes in CI.

**2026-12-14: shipped in branch discover-files, as planned.** src/trlc_gui/model/discovery.py as designed in the class diagrams: discover_files(directory, on_error) and stamp_files(paths), EXCLUDED_DIRS = ^bazel-.*$. It mirrors trlc's register_directory: os.walk with directories and files sorted, a directory's own files before its subdirectories, symlinked directories not followed, bazel-* directories skipped at any depth by name, and the .rsl, .trlc and .trlc.md files kept. Unlike trlc, the root is checked first (OSError if it is missing, a file or unreadable), and an unreadable subdirectory goes to on_error while the walk goes on. tests/model/test_discovery.py, every test tagged # lobster-trace: TRLC_GUI.Discover_Files, uses the new tests/projects/layout project and includes a test that compares the result with trlc's own register_directory walk. Unreadable directories are injected by patching os.scandir, since chmod has no effect when the suite runs as root, as in a container. On 2026-12-14 each rule was broken in turn (no bazel skip, followlinks=True, reversed subdirectory order, .trlc.md missed, root not checked, on_error not called) and each failed at least one test; the order check needed a second subdirectory, another/, added to the layout project. The item was moved above use-trlc-api first, since the loader finds its files with discover_files().
