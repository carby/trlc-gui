+++
id = "python-with-tk"
title = "Implement and test Python_With_Tk"
filed = 2026-12-14
gate = "the review is recorded in the requirement's `verified_without_test` field, unless a static test traced to it covers the review"
depends_on = ["python-project"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch python-with-tk"
reason = "changed"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Python_With_Tk` (Should):

> The project shall use a Python interpreter managed by uv, so that Tkinter is available without installing system packages.

Why: Some Linux distributions, such as Debian, ship Python without Tkinter and need a separate python3-tk package. uv's own Python builds always include Tk.

Not implemented yet. Verification method from the test plan, section 5: Inspection. Level: Review of `pyproject.toml` and `.python-version`.

Done when the implementation is merged and the review is recorded in the requirement's `verified_without_test` field, unless a static test traced to it covers the review.

**2026-12-15: shipped in branch python-with-tk, changed from the plan.** pyproject.toml already set [tool.uv] python-preference = "only-managed", so no code changed. Changed from the plan: instead of a verified_without_test entry, tests/test_project.py checks the setting and that the tests run on one of uv's own Pythons, with tkinter, traced to TRLC_GUI.Python_With_Tk. The tests were seen to fail with python-preference set to managed, system or only-system, and on a venv of the system Python 3.11, which has no tkinter. Scope: this covers the project's own environment, where the tests and the CI run happen. uv tool install ignores [tool.uv], so an end user's install has the guarantee only with --managed-python, which docs/gui/package-diagrams.md now names; nothing yet checks it or explains a missing tkinter to the user.
