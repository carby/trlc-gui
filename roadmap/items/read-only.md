+++
id = "read-only"
title = "Implement and test Read_Only"
bucket = "now"
rank = 10
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Read_Only` passes in CI; the static check from the test plan passes in CI"
milestone = ["minimal"]
depends_on = ["python-project"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Read_Only` (Must):

> The application shall never modify any file in the project directory.

Not implemented yet. Verification method from the test plan, section 5: Test, Analysis. Level: Non-functional, static (no write-mode `open`).

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Read_Only` passes in CI; the static check from the test plan passes in CI.
