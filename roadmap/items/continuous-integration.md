+++
id = "continuous-integration"
title = "Implement and verify Continuous_Integration"
bucket = "now"
rank = 1
filed = 2026-12-14
gate = "a CI job runs `trlc` on requirements/, `roadmap check` and pytest on every push, and a deliberately broken run of each was seen to fail the job"
milestone = ["minimal"]

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md"]
+++

Implement and verify `TRLC_GUI.Continuous_Integration` (Must), from `requirements/process.trlc`:

> Every change pushed to the repository shall be checked automatically by a CI job that runs the TRLC checks on the requirements, the roadmap check and the automated tests, and the job shall fail if any of them fails.

Why: A requirement is only done when its test passes on every change, not only on one developer's machine. CI makes that visible, so a roadmap item can be closed on a green run.

It is a development process requirement, not a product one, so it lives in `process.trlc` rather than `gui.trlc` and appears in none of the design diagrams. It is first in Now because every other item closes on a green CI run.

Not implemented yet. The job runs `trlc` on `requirements/`, `roadmap check` (at the version roadmap.toml pins) and `uv run pytest` (test plan, section 7). pytest fails when it finds no tests, so this needs part of python-project first or alongside it: the `src/` layout, the dev dependency group and a first `test_imports.py`. The repository has no remote yet, so where CI runs is still to be chosen.

Verification method from the test plan, section 5: Inspection and Demonstration. Done when the job runs on every push and each of the three checks was seen to fail it once.
