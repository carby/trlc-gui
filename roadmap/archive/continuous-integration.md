+++
id = "continuous-integration"
title = "Implement and verify Continuous_Integration"
filed = 2026-12-14
gate = "a merge into master starts the CI run without being asked, and a merge that breaks each of the three checks in turn was seen to fail it"
milestone = ["minimal"]
closed = 2026-12-14
outcome = "shipped"
shipped_as = "branch continuous-integration"
reason = "changed"

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md"]
+++

Implement and verify `TRLC_GUI.Continuous_Integration` (Must), from `requirements/process.trlc`:

> Every commit that lands on the master branch shall be checked automatically, without the developer starting it, by a CI run that runs the TRLC checks on the requirements, the roadmap check and the automated tests, and the run shall fail if any of them fails.

Why: A requirement is only done when its test passes on the committed code, not only in someone's working tree. Checking automatically makes that visible, so a roadmap item can be closed on a green run. Where the run happens is left open: for now it is on the developer's own computer, and a hosted service can take it over later.

It is a development process requirement, not a product one, so it lives in `process.trlc` rather than `gui.trlc` and appears in none of the design diagrams. It is first in Now because every other item closes on a green CI run.

For now the project lives only on this computer, with no remote and no CI service, so the CI run is started by a git hook before a merge into master: `prepare-commit-msg`, kept in `.githooks/` and enabled with `git config core.hooksPath .githooks` (test plan, section 7; activity diagram 1 in docs/process/activity-diagrams.md). It runs `scripts/check` on a clean worktree of the merge result: `trlc` on `requirements/`, `roadmap check` (at the version roadmap.toml pins) and `uv run pytest`. pytest fails when it finds no tests, so this took part of python-project too: `[build-system]`, the dev dependency group, the `src/trlc_gui` package and a first `tests/test_imports.py`. Refusing direct commits and checking each brought-in commit are merge-gate's and test-every-master-commit's parts; a hosted merge gate comes later and is not part of any of them.

Verification method from the test plan, section 5: Inspection and Demonstration. Done when the gate has been seen to hold.

**2026-12-14: shipped in branch continuous-integration, changed from the plan.** Shipped as scripts/check and .githooks/ci-gate, run from the prepare-commit-msg hook rather than pre-merge-commit and pre-commit as planned: git 2.39 runs pre-merge-commit before it writes MERGE_HEAD, so that hook can't tell a merge from a direct commit, and --no-verify skips both. prepare-commit-msg sees MERGE_HEAD, also runs when git commit concludes a conflicted merge, and isn't skipped by --no-verify.

Demonstrated on 2026-12-14 in a throwaway clone with core.hooksPath set: merging this branch into master ran the CI run and passed (requirements, roadmap, tests). Three branches that each broke one check (an invalid enum value in process.trlc, a duplicate rank in the roadmap, a failing test) were each stopped with exit 1, the failing step named, and master left unchanged. A merge that stopped on a conflict was stopped again when git commit concluded it with a failing resolution, also with --no-verify, and went through once the resolution passed. Every temporary worktree was removed.
