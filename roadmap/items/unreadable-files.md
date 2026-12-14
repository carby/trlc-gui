+++
id = "unreadable-files"
title = "Implement and test Unreadable_Files"
bucket = "now"
rank = 13
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Unreadable_Files` passes in CI"
milestone = ["minimal"]
depends_on = ["discover-files"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Unreadable_Files` (Must):

> If the project directory, a subdirectory or a file in it cannot be read, the application shall report an error diagnostic naming the path, and shall still load every file it can read.

Why: A missing directory, a permission problem or a file deleted during a load must not stop the load or crash the application.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Unit, integration.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Unreadable_Files` passes in CI.
