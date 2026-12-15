+++
id = "default-to-current-directory"
title = "Implement and test Default_To_Current_Directory"
bucket = "now"
rank = 26
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Default_To_Current_Directory` passes in CI"
milestone = ["minimal"]
depends_on = ["command-line-launch", "discover-files"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Default_To_Current_Directory` (Must):

> When started without a directory argument, the application shall load the current working directory immediately, without asking the user to choose one.

Why: The usual workflow is to stand in a project and launch the GUI; the requirement files may be in a subfolder such as requirements/ or directly in the project root, and Discover_Files finds them either way.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: System, UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Default_To_Current_Directory` passes in CI.
