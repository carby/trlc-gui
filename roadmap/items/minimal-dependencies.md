+++
id = "minimal-dependencies"
title = "Implement and test Minimal_Dependencies"
bucket = "now"
rank = 3
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Minimal_Dependencies` passes in CI; the static check from the test plan passes in CI"
milestone = ["minimal"]
depends_on = ["python-project"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Minimal_Dependencies` (Must):

> The application shall have no runtime dependencies other than the Python standard library, the trlc package and the packages trlc requires.

Why: Keeps installation fast and small, and leaves fewer things that can break or need updating.

Not implemented yet. Verification method from the test plan, section 5: Test, Analysis. Level: Static: the wheel's `Requires-Dist` is only `trlc`.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Minimal_Dependencies` passes in CI; the static check from the test plan passes in CI.
