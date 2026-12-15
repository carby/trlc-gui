+++
id = "show-diagnostics"
title = "Implement and test Show_Diagnostics"
bucket = "now"
rank = 3
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Show_Diagnostics` passes in CI"
milestone = ["minimal"]
depends_on = ["use-trlc-api", "tkinter-gui", "one-window"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Show_Diagnostics` (Must):

> The application shall show every error, warning and lint issue that TRLC reports, with its file, line and message, and with its lint category where it has one.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Integration, UI.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Show_Diagnostics` passes in CI. The test project `parse_errors` has errors at each record range boundary (test plan, section 6), and its tests use it.
