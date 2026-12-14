+++
id = "architecture-review-fixes"
title = "Fix the findings of the first architecture review"
filed = 2026-12-14
gate = "each finding fixed in its own commit, or kept open with a reason in the closing note; the CI run measures branch coverage and fails below 98%"
milestone = ["minimal"]
depends_on = ["unreadable-files"]
closed = 2026-12-14
outcome = "shipped"
shipped_as = "branch review-fixes"
reason = "as-planned"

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

**2026-12-14: shipped in branch review-fixes, as planned.** All 18 findings fixed on 2026-12-14, each in its own commit on branch review-fixes, in the item's order: 1 hooks and check command run as committed on master (scripts/run-hook-from-master, installed by scripts/setup-hooks inside the git directory); this also closes a hole the review missed, a branch making scripts/check always pass. 2 scripts/check exits 2 when the machine lacks uv, a display or xvfb-run, or the pinned roadmap CLI, and the gate then records nothing. 3 the gate records the merge's parents, and the ref guard and merge-note hook compare them. 4 the gate exits at once on INT, TERM or HUP and prunes stale worktrees. 5 every known way round the local gate is documented. 6 the class diagram resolves references by name lookup in the records. 7 the loader returns at a directory error without running trlc. 8 the diagrams guard each trlc call on its own. 9 the loader resolves the project directory (its test traces to Fresh_State_On_Open, which therefore counts as tested before its item closes). 10 trlc<5. 11 the lint_issues project, and every trlc kind with category, explanation and fatal. 12 each planned test project is in its item's done-when. 13 the import test's limits are in its docstring. 14 the UI-test skip text, plus TRLC_GUI_CI=1 exported by scripts/check for the coming display skip marker. 15 package-diagrams.md source tree and packaging. 16 test plan decision 3. 17 load diagrams: handler first, narrow assert. 18 process diagrams: note reuse, master's check command, exit 2, platform line. Code_Coverage was added and implemented with it: coverage.py with branch coverage of trlc_gui, a coverage step in scripts/check failing below 98%, now at 100% after two tests for untested branches; untested code was seen to fail the run at 91.03%. The gate fixes 1 to 4 were each demonstrated in a throwaway clone: a branch replacing both hooks, and one making scripts/check always pass, were stopped; a missing Xvfb stopped the merge without a note and git commit retried it; a hand-built merge with the gated tree but other parents was refused after an aborted commit; an interrupt mid-check stopped the merge and left no worktree or temporary files. After this merges, each clone needs scripts/setup-hooks run again.
