+++
id = "python-with-tk"
title = "Implement and test Python_With_Tk"
bucket = "next"
rank = 1
filed = 2026-12-14
gate = "the review is recorded in the requirement's `verified_without_test` field, unless a static test traced to it covers the review"
depends_on = ["python-project"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Python_With_Tk` (Should):

> The project shall use a Python interpreter managed by uv, so that Tkinter is available without installing system packages.

Why: Some Linux distributions, such as Debian, ship Python without Tkinter and need a separate python3-tk package. uv's own Python builds always include Tk.

Not implemented yet. Verification method from the test plan, section 5: Inspection. Level: Review of `pyproject.toml` and `.python-version`.

Done when the implementation is merged and the review is recorded in the requirement's `verified_without_test` field, unless a static test traced to it covers the review.
