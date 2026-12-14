+++
id = "continuous-integration"
title = "Implement and verify Continuous_Integration"
bucket = "now"
rank = 1
filed = 2026-12-14
gate = "a commit on master starts the CI run without being asked, and a commit that breaks each of the three checks in turn was seen to fail it"
milestone = ["minimal"]

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md"]
+++

Implement and verify `TRLC_GUI.Continuous_Integration` (Must), from `requirements/process.trlc`:

> Every commit that lands on the master branch shall be checked automatically, without the developer starting it, by a CI run that runs the TRLC checks on the requirements, the roadmap check and the automated tests, and the run shall fail if any of them fails.

Why: A requirement is only done when its test passes on the committed code, not only in someone's working tree. Checking automatically makes that visible, so a roadmap item can be closed on a green run. Where the run happens is left open: for now it is on the developer's own computer, and a hosted merge gate can take it over later.

It is a development process requirement, not a product one, so it lives in `process.trlc` rather than `gui.trlc` and appears in none of the design diagrams. It is first in Now because every other item closes on a green CI run.

Not implemented yet. For now the project lives only on this computer, with no remote and no CI service, so the CI run is started by git hooks on master: `post-commit` and `post-merge`, kept in the repository and enabled with `core.hooksPath` (test plan, section 7). It runs `trlc` on `requirements/`, `roadmap check` (at the version roadmap.toml pins) and `uv run pytest`. pytest fails when it finds no tests, so this needs part of python-project first or alongside it: the `src/` layout, the dev dependency group and a first `test_imports.py`. A hosted merge gate comes later and is not part of this item.

Verification method from the test plan, section 5: Inspection and Demonstration. Done when the gate has been seen to hold.
