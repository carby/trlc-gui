+++
id = "architecture-review-fixes"
title = "Fix the findings of the first architecture review"
bucket = "now"
rank = 14
filed = 2026-12-14
gate = "each finding fixed in its own commit, or kept open with a reason in the closing note; the CI run measures branch coverage and fails below 98%"
milestone = ["minimal"]
depends_on = ["unreadable-files"]

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md"]
+++

On 2026-12-14 a software architect reviewed everything built so far against the reference architecture in docs/gui and docs/process and the test plan. The high findings were reproduced before this item was filed. Each fix lands in its own commit.

It also covers `TRLC_GUI.Code_Coverage`, added the same day because of the review: Implement and verify `TRLC_GUI.Code_Coverage` (Must), from `requirements/process.trlc`:

> The CI run shall measure the branch coverage of the application's code by the automated tests, and shall fail if it is below 98%.

**Process**
1. High: a branch can switch off its own gate. `core.hooksPath` is relative, so a merge runs the hooks from the branch's working tree; a branch replacing both `ci-gate` and `reference-transaction` merged a failing test with no check (reproduced). Run the hooks as committed on master.
2. Medium: a failure of the environment (no network for npx, no Xvfb, uv failing) is noted as the commit's failure and reused forever. Tell the two apart, and document how to retry.
3. Low: the ref guard trusts a leftover `ci-merge-result` from an aborted commit; also check which branch was gated.
4. Low: interrupts and hang-ups don't stop the gate cleanly, and a killed check leaves stale worktrees.
5. Low: undocumented ways round the gate: anyone can write a pass note by hand.

**Loader and design**
6. High (design): trlc doesn't resolve references when a file fails to parse, so a forward reference has no target (reproduced). Decide `resolved` by looking the name up in the loaded records, in the class diagram, before record-details.
7. Medium: a missing directory still runs trlc with no files, which checks-not-run would report as COMPLETE; return early, and make the diagrams agree.
8. Medium (design): one BaseException guard around all of trlc's work would skip every file after an internal error; guard each register_file and process() on its own in the diagrams.
9. Low: decide where a project directory is normalised, so the same directory isn't two projects.
10. Low: trlc has no upper version bound, though the design copies trlc code; add `<5`.

**Tests**
11. Medium: trlc's warning and issue kinds are never produced by a test; add the lint_issues project and a warning case, and compare explanation and fatal too.
12. Low: the test projects the plan lists but no item owns go into their items' "done when".
13. Low: the import-rule test's limits (any stdlib module, no dynamic imports) belong in its docstring.

**Docs**
14. UI tests without a display: package-diagrams.md and one test plan line say skipped, the CI run never skips.
15. package-diagrams.md: no `[build-system]` "today", and the source tree is out of date.
16. Test plan decision 3 (a verification field "later") is outdated by `verified_without_test`, and exit criterion 4 ("no fixed percentage") by Code_Coverage.
17. Activity and sequence diagrams still say any AssertionError while registering means "cannot read", and create the message handler after discovery.
18. Process activity diagrams leave out the platform line, the no-display failure, a commit without scripts/check, and the reuse of a fail note.

Done when each finding is fixed in its own commit, or kept open with a reason in the closing note, and the CI run measures branch coverage and fails below 98%.
