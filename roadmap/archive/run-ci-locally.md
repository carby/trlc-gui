+++
id = "run-ci-locally"
title = "Implement and verify Run_CI_Locally"
filed = 2026-12-14
gate = "one command runs every automated test and every other check, the git hooks only call that command, and a run by hand was seen to give the same result as the CI run of the same commit"
milestone = ["minimal"]
depends_on = ["continuous-integration"]
closed = 2026-12-14
outcome = "shipped"
shipped_as = "branch run-ci-locally"

[refs]
files = ["requirements/process.trlc", "docs/test-plan.md"]
+++

Implement and verify `TRLC_GUI.Run_CI_Locally` (Must), from `requirements/process.trlc`:

> A developer shall be able to start every automated test, and every other check that the CI run performs, by hand with a single command that needs nothing from a CI service, and the CI run shall perform its checks through that same command.

Why: A failure should be found and fixed before committing, not after, so no test may depend on the CI environment. One command for both keeps the checks run by hand and the CI run from drifting apart, also once the CI run moves to a hosted service.

A development process requirement, derived from Continuous_Integration. It was built together with continuous-integration: the command came first, and the git hook is a thin wrapper around it. While everything is local, this keeps the hook honest; once a hosted merge gate arrives, it is what stops the hosted checks drifting from the local ones.

The command is `scripts/check`, a POSIX shell script, so it adds no runtime dependency (Minimal_Dependencies). It finds the repository root itself, so it runs from any directory. `.githooks/ci-gate` only prepares a clean worktree of the merge result and runs that tree's `scripts/check`; it runs no check of its own.

Verification method from the test plan, section 5: Inspection and Demonstration. Done when the gate has been seen to hold, both for a passing and for a failing commit.

**2026-12-14: shipped in branch run-ci-locally.** Inspected on 2026-12-14: scripts/check runs every check (trlc on requirements/, roadmap check, the whole pytest suite) and needs no CI service; prepare-commit-msg calls .githooks/ci-gate, which only sets up the worktree and calls scripts/check.

Demonstrated the same day in a throwaway clone with the hooks enabled. Failing: a merge bringing in a failing test was stopped by the gate with exit 1, and scripts/check run by hand on the same merge result (the merge left in progress, tree 9fbf2d7) also exited 1, with identical per-step results (requirements pass, roadmap pass, tests fail). Passing: a merge bringing in a passing test went through, and scripts/check run by hand on the merge commit (tree 7c264ec) exited 0 with identical results. A hand run from docs/gui/ via ../../scripts/check also passed.
