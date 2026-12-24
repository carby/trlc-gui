+++
id = "skip-unaffected-tests"
title = "Skip the tests in the merge gate when a commit can't affect them"
filed = 2026-12-24
gate = "tests tagged `# lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests` pass in CI, and in a throwaway clone a docs-only commit is seen to merge without a test run"
closed = 2026-12-24
outcome = "shipped"
shipped_as = "branch skip-unaffected-tests"

[refs]
files = ["requirements/process.trlc", "scripts/check", "scripts/unread-paths", ".githooks/ci-gate", ".githooks/ci-notes", "docs/test-plan.md", "docs/process/activity-diagrams.md", "docs/process/use-cases.md"]
+++

Implement and verify `TRLC_GUI_Process.Skip_Unaffected_Tests` (Should).

What is wrong: the merge gate runs the full test suite on every commit a merge brings in, also on one that changes only documents, requirements or the roadmap, which no test reads.

Why it matters: a run takes a minute or two for each commit. Of the 265 commits on master that weren't merges on 2026-12-24, 124 changed only `docs`, `lobster`, `requirements`, `roadmap` and `CLAUDE.md`. The checks that do read those, `trlc`, `roadmap check` and `scripts/traceability.py`, took 4 seconds together, so they always run.

Checked on 2026-12-24: all 745 tests passed in a clone without those paths, except that `roadmap/roadmap.toml` was kept, since `tests/process/test_check_script.py` reads it. `README.md` is read by tests too, so it isn't skippable.

The design, in `docs/process/activity-diagrams.md`, diagrams 1 and 2, looks for a passed run with the same key, made of git's hashes of the top-level entries. It has to carry over to GitHub Actions, where the repository moves next: the section under diagram 1 says how. What to build there belongs to that move, not to this item.

The merge that lands this is checked by the old gate, and the first commit after it runs in full, so the demonstration needs a throwaway clone whose master already has the new gate.

Done when the gate does this, the diagrams in `docs/process/` show it, and the verification in the test plan, section 5, has been carried out.

**2026-12-24: shipped in branch skip-unaffected-tests.** Shipped as a tests key per commit, looked up in the CI notes, rather than a comparison with the parent commit, so that it can move to GitHub Actions. In a throwaway clone, a merge of two commits that change only docs took 11 seconds, against 143 for one commit whose tests ran. The tests of anything but the application moved to tests/process/ in the same branch, so that they could get a key of their own later.
