+++
id = "discover-files"
title = "Implement and test Discover_Files"
bucket = "now"
rank = 12
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Discover_Files` passes in CI"
milestone = ["minimal"]
depends_on = ["python-project"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Discover_Files` (Must):

> The application shall find all .rsl, .trlc and .trlc.md files in the chosen directory and its subdirectories at any depth, without assuming a particular folder name or layout, and shall skip bazel-* directories as the trlc command-line tool does by default.

Why: These are the files the trlc command-line tool loads from a directory, so the GUI shows the same records.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Unit.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Discover_Files` passes in CI.
