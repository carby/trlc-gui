+++
id = "lobster-traceability"
title = "Implement and verify Requirements_Traceability"
bucket = "now"
rank = 5
filed = 2026-12-14
gate = "CI builds the LOBSTER report on every push, and removing a requirement's only test was seen to fail the job"
milestone = ["minimal"]
depends_on = ["continuous-integration", "python-project"]

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md"]
+++

Implement and verify `TRLC_GUI.Requirements_Traceability` (Must), from `requirements/process.trlc`:

> The CI job shall produce a traceability report that links every requirement to the tests that verify it, and shall fail if a requirement has no test and no recorded justification for being verified another way.

Why: Without it, the link from requirements to tests is a hand-kept table that nothing checks, so a requirement can lose its test unnoticed. The test plan chooses LOBSTER for the report (decision 2).

It is a development process requirement, like Continuous_Integration, and is what shows each requirement item is really done. Today the mapping is the table in section 5 of the test plan.

Not implemented yet. Decision 2 in the test plan says yes to LOBSTER after a short trial: confirm that `lobster-python --activity` picks up pytest-style test functions tagged `# lobster-trace: TRLC_GUI.<Name>`. Its docs name unittest, but it selects tests by function name. `bmw-lobster-tool-trlc` and `bmw-lobster-tool-python` go in the dev group. Requirement items closed before this lands keep their tags, so the report picks them up.

Verification method from the test plan, section 5: Inspection and Demonstration. Done when CI builds the report on every push and removing a requirement's only test was seen to fail the job.
