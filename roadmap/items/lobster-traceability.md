+++
id = "lobster-traceability"
title = "Trace every requirement to its tests with LOBSTER"
bucket = "now"
rank = 2
filed = 2026-12-14
gate = "CI produces a LOBSTER report that lists every requirement without a test, and fails on one"
milestone = ["minimal"]
depends_on = ["python-project"]

[refs]
files = ["docs/test-plan.md"]
+++

Not a requirement, but the tool that shows each requirement item is really done. Today the mapping from requirements to tests is a hand-kept table in section 5 of the test plan, which nothing checks.

Decision 2 in the test plan says yes to LOBSTER after a short trial: confirm that `lobster-python --activity` picks up pytest-style test functions tagged `# lobster-trace: TRLC_GUI.<Name>`. Its docs name unittest, but it selects tests by function name.

Done when `bmw-lobster-tool-trlc` and `bmw-lobster-tool-python` are in the dev group, CI builds the report, and the report fails the job for a requirement that has no test and no `# lobster-exclude:` justification. Requirement items closed before this lands keep their tags, so the report picks them up.
