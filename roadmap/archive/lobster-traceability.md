+++
id = "lobster-traceability"
title = "Implement and verify Requirements_Traceability"
filed = 2026-12-14
gate = "the CI run builds the LOBSTER report, and removing a requirement's only test was seen to fail the run"
milestone = ["minimal"]
depends_on = ["continuous-integration", "python-project"]
closed = 2026-12-14
outcome = "shipped"
shipped_as = "branch lobster-traceability"
reason = "changed"

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md"]
+++

Implement and verify `TRLC_GUI.Requirements_Traceability` (Must), from `requirements/process.trlc`:

> The CI run shall produce a traceability report that links every requirement to the tests that verify it, and shall fail if a requirement has no test and no recorded justification for being verified another way.

Why: Without it, the link from requirements to tests is a hand-kept table that nothing checks, so a requirement can lose its test unnoticed. The test plan chooses LOBSTER for the report (decision 2).

It is a development process requirement, like Continuous_Integration, and is what shows each requirement item is really done. Today the mapping is the table in section 5 of the test plan.

Not implemented yet. Decision 2 in the test plan says yes to LOBSTER after a short trial: confirm that `lobster-python --activity` picks up pytest-style test functions tagged `# lobster-trace: TRLC_GUI.<Name>`. Its docs name unittest, but it selects tests by function name. `bmw-lobster-tool-trlc` and `bmw-lobster-tool-python` go in the dev group, and the report is one more step of the Run_CI_Locally command. Requirement items closed before this lands keep their tags, so the report picks them up.

Verification method from the test plan, section 5: Inspection and Demonstration. Done when the gate has been seen to hold.

**2026-12-14: shipped in branch lobster-traceability, changed from the plan.** Inspected on 2026-12-14: scripts/check runs scripts/traceability.py as its fourth step. It runs lobster-trlc (lobster/trlc.yaml), lobster-python --activity on tests/ and lobster-report (lobster/report.yaml), writes build/lobster/report.lobster and report.html, and fails for a requirement with no test, no verified_without_test and no open roadmap item, or for a test that traces to nothing or to an unknown requirement. Changed from the plan: (1) a requirement whose roadmap item is open is pending, not a failure, since a strict report would fail every merge until all 43 requirements are done; the user chose this. (2) Justifications are a new verified_without_test field in model.rsl, set on the five process requirements, because # lobster-exclude: in a test only excuses that test; the test plan said otherwise and is corrected. (3) Trace tags go inside the test function; tests/test_project.py was moved accordingly. Demonstrated the same day in throwaway clones: removing Python_Project's only test traces, a test tracing to nothing, a trace to a misspelled requirement, deleting the open read-only item, and removing a verified_without_test each made the check exit 1 naming the cause. With the hooks on, a merge into master that removed Python_Project's traces was stopped by the gate on the traceability step, and master didn't move. Result now: 1 requirement tested, 5 verified without a test, 37 pending.
