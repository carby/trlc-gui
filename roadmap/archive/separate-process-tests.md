+++
id = "separate-process-tests"
title = "Skip the process tests and the application's tests separately in the merge gate"
filed = 2026-12-25
gate = "tests tagged `# lobster-trace: TRLC_GUI_Process.Skip_Tests_By_Group` pass in CI, and in a throwaway clone a commit that changes only src is seen to skip the process tests, and one that changes only scripts to run them and skip the application's"
closed = 2026-12-25
outcome = "shipped"
shipped_as = "branch separate-process-tests"
reason = "changed"

[refs]
files = ["requirements/process.trlc", "scripts/check", ".githooks/ci-gate", ".githooks/ci-notes", "docs/process/activity-diagrams.md", "docs/process/use-cases.md", "docs/test-plan.md", "CLAUDE.md"]
+++

Implement and verify `TRLC_GUI_Process.Skip_Tests_By_Group` (Should).

What is wrong: the merge gate runs all tests or none. A change in `src` also runs the tests in `tests/process/`, which check the gate, the scripts and `README.md`, and a change to a script also runs the tests of the application.

Why it matters: the process tests take about 34 seconds and the application's about 105. Of the 282 commits on master that were not merges on 2026-12-25, 89 changed, apart from documents, only `src` and its tests, and 36 only the scripts, the hooks, `README.md` or their tests.

It builds on `skip-unaffected-tests` (archived), whose key covers the whole suite, and which moved the process tests to a folder of their own. The scheme still has to carry over to GitHub Actions, which comes next.

Known before the design:
- The tests of the application that read `README.md` have to stop doing so: `test_the_readme_has_the_sections_the_messages_name` in `tests/test_cli.py`, and the wheel build in `tests/system/test_install.py`.
- A CI note holds one key and one result of the tests; it needs one of each per group.
- `scripts/unread-paths` is one list of top-level paths; the groups differ in what they read, also below `tests/`.

Done when the gate does this, the diagrams in `docs/process/` show it, and the verification in the test plan, section 5, has been carried out.

**2026-12-25: shipped in branch separate-process-tests, changed from the plan.** Verified on 2026-12-25 in a throwaway clone whose master had this gate, after one full run (187 s). A commit that changed only `src` skipped the process tests (109 s), one that changed only `scripts/check` the application's tests (79 s), and one that changed only `docs` both (6 s). A process test that reads `src` and an application's test that reads `README.md` were refused, the former also with its commit reworded.

What changed from the plan, after the review of the code: the gate also fails a group whose tests change the checkout, since the application's tests could otherwise pass on files that aren't the commit's, and the check command prints all results again at its end, where no test's output can replace them. The process tests take longer than before, about 75 seconds instead of 34, for some 110 new tests of the gate.
