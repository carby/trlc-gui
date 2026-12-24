+++
id = "skip-unaffected-tests"
title = "Skip the tests in the merge gate when a commit can't affect them"
bucket = "now"
rank = 1
filed = 2026-12-24
gate = "tests tagged `# lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests` pass in CI, and a docs-only commit is seen to merge without a test run"

[refs]
files = ["requirements/process.trlc", "scripts/check", ".githooks/ci-gate", "docs/test-plan.md", "docs/process/activity-diagrams.md", "docs/process/use-cases.md"]
+++

Implement and verify `TRLC_GUI_Process.Skip_Unaffected_Tests` (Should).

What is wrong: the merge gate runs the full test suite on every commit a merge brings in, also on one that changes only documents, requirements or the roadmap, which no test reads.

Why it matters: a run takes a minute or two for each commit. Of the 265 commits on master that weren't merges on 2026-12-24, 124 changed only `docs`, `lobster`, `requirements`, `roadmap` and `CLAUDE.md`. The checks that do read those, `trlc`, `roadmap check` and `scripts/traceability.py`, took 4 seconds together, so they always run.

Checked on 2026-12-24: all 745 tests passed in a clone without those paths, except that `roadmap/roadmap.toml` was kept, since `tests/test_check_script.py` reads it. `README.md` is read by tests too, so it isn't skippable.

For the design to settle:
- `ci-gate` trusts a note only if it names the current master as the source of the check command. The first commit of a branch has master's tip as its parent, whose note names an older master, so compare the check command itself, not the commit it came from.
- How `scripts/check` is told to leave out the tests and coverage, while a run by hand still runs everything.
- What the note says: which commit's tests were run, also through a chain of skipped commits, and that commit's platform.
- A parent with no note, as after `git pull --ff-only`, gives nothing to take over, so the tests run.

Done when the gate does this, the diagrams in `docs/process/` show it, and the verification in the test plan, section 5, has been carried out.
