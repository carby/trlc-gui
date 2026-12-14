+++
id = "use-trlc-api"
title = "Implement and test Use_TRLC_API"
bucket = "now"
rank = 12
filed = 2026-12-14
gate = "the static check from the test plan passes in CI"
milestone = ["minimal"]
depends_on = ["python-project"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Use_TRLC_API` (Must):

> The application shall load and check files using the trlc Python package rather than its own parser.

Why: Guarantees the GUI agrees with the trlc command-line tool.

Not implemented yet. Verification method from the test plan, section 5: Analysis. Level: Static (import rules).

Done when the implementation is merged and the static check from the test plan passes in CI.
