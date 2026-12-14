+++
id = "supported-platforms"
title = "Implement and test Supported_Platforms"
bucket = "now"
rank = 7
filed = 2026-12-14
depends_on = ["continuous-integration"]
gate = "a test tagged `# lobster-trace: TRLC_GUI.Supported_Platforms` passes in CI; the review is recorded with a `# lobster-exclude:` justification"
milestone = ["minimal"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Supported_Platforms` (Must):

> The application shall run on Linux, including Linux under WSL on Windows.

Why: These are the platforms in use. Native Windows and macOS are not supported until a requirement adds them, so tests and paths only need to cover Linux.

Not implemented yet. Verification method from the test plan, section 5: Test, Inspection. Level: All automated tests run on Linux and under WSL.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Supported_Platforms` passes in CI; the review is recorded with a `# lobster-exclude:` justification.
