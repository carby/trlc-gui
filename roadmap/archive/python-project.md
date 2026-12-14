+++
id = "python-project"
title = "Implement and test Python_Project"
filed = 2026-12-14
gate = "the review is recorded with a `# lobster-exclude:` justification"
milestone = ["minimal"]
closed = 2026-12-14
outcome = "shipped"
shipped_as = "branch python-project"
reason = "changed"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Python_Project` (Must):

> The application shall be a Python 3.11 project whose dependencies are managed with uv.

Not implemented yet. Verification method from the test plan, section 5: Inspection. Level: Review of `pyproject.toml` and `.python-version`.

Done when the implementation is merged and the review is recorded with a `# lobster-exclude:` justification.

**2026-12-14: shipped in branch python-project, changed from the plan.** Inspected on 2026-12-14: .python-version pins 3.11, pyproject.toml has requires-python >=3.11, the uv_build backend and a dev dependency group, and uv.lock is committed; the CI run uses uv run --locked, which fails on a stale lock. The project already met the requirement, so no code changed. Changed from the plan: instead of a # lobster-exclude: justification, tests/test_project.py checks the reviewable parts and carries # lobster-trace: TRLC_GUI.Python_Project. In lobster-python, # lobster-exclude: marks a function as needing no trace; it does not mark a requirement as covered, so the test plan's wording needs checking when lobster-traceability is done. The test was seen to fail with .python-version set to 3.12.
