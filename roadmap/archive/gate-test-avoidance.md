+++
id = "gate-test-avoidance"
title = "Run the types of tests at the same time in scripts/check"
filed = 2026-12-27
gate = "scripts/check runs its types of tests at the same time, on the developer's machine and on GitHub, with the same tests and results as one after the other, and a test that fails in any of them is still seen to fail the check"
depends_on = ["squash-before-push"]
closed = 2026-12-30
outcome = "shipped"
shipped_as = "parallel types of tests in scripts/check"

[refs]
files = ["scripts/check", ".github/workflows/gate.yml", "docs/process/merge-gate.md"]
+++

Implement in `scripts/check` that the types of tests run at the same time instead of one after the other.

What is wrong: every change waits for the check three times: on the developer's machine, when it is pushed, and in the merge gate. The user finds it far too slow. Measured on 2026-12-29, the whole check took 4.5 minutes on the developer's machine and 2.2 on GitHub, nearly all of it tests: 116 and 62 s for the process tests, 137 and 56 s for the application's, 11 and 6 s for the responsiveness test.

The first half is done: since 2026-12-29 a change skips the tests that it can't affect (`Skip_Unaffected_Tests`), such as all of them for a change to documents only. The user chose that first, and runs in parallel by type of test next, rather than a time to reach.

Known before the design, from a trial on 2026-12-29 on the developer's machine, with 8 cores:

- All tests in seven parts at once, and then the responsiveness test, took 129 s instead of 263, with every test passing and the same coverage.
- `tests/ui/test_responsiveness.py` measures time, so it has to stay alone.
- Each part with windows needs an Xvfb of its own, or the parts take the focus from each other. Xvfb restarts whenever its last window closes, unless it is given `-noreset`, which took a new window from about 230 to 130 ms.
- Coverage has to be combined from the parts.
- `tests/process/test_hosted_gate.py` alone uses 163 s of processor time, nearly all to start Python for the script and its stand-in `gh`, so the processor is the limit once the parts run at once.

Taken out on 2026-12-29: letting the gate reuse the pull request's check.

Done when the gate is met.

**2026-12-30: shipped in parallel types of tests in scripts/check.** `scripts/check` runs one type of tests for each directory of `tests/`, all at the same time, after the responsiveness test alone.

- **The same tests and results**: three full runs on GitHub, in `carby/gate-trial`, and the runs on the developer's machine passed with the same tests and the same coverage.
- **A failing test is seen in any type**: with one broken test in each of the five, on GitHub and on the developer's machine, the check failed and named all five, and every type still finished.
- **A run that is stopped**: a hanging test was named in the log of a cancelled run on GitHub, and Ctrl-C left nothing running.
