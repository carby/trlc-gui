+++
id = "gate-test-avoidance"
title = "Make the check faster, and avoid tests that tell nothing new"
bucket = "now"
rank = 6
filed = 2026-12-27
gate = "the time of scripts/check and of a gate run is measured before and after, on GitHub and on the developer's machine, and the user finds it fast enough; a change that breaks something is still seen to be refused"
depends_on = ["squash-before-push"]

[refs]
files = ["scripts/check", ".github/workflows/gate.yml", "docs/process/merge-gate.md"]
+++

Make `scripts/check` faster, and don't run tests that can't tell anything new.

What is wrong: every change waits for the check three times: on the developer's machine, when it is pushed, and in the merge gate. Measured on 2026-12-27:

- On GitHub, `scripts/check` took 78 of the 110 seconds of pull request 5's gate run: the process tests 23 s, the application's tests 43 s, the responsiveness test 5 s. The check job took 86 to 120 s in the first four merges.
- On the developer's machine the same tests took 46, 100 and 8 s.

The user finds it far too slow, the check itself as well as the gate. Ways to choose between in the design, in this order:

1. **Make the check itself faster**: find the slowest tests and fixtures, and run groups of tests that don't depend on each other at the same time. `tests/ui/test_responsiveness.py` measures time, so it has to stay alone.
2. **Skip the tests that a change can't affect**, such as the application's tests for a change to the process files only. The retired gate in the clones did this: see `skip-unaffected-tests` and `separate-process-tests` in the archive.
3. **Let the gate reuse the pull request check** if that passed on exactly the same commit, unless the change touches what that check trusts, such as `scripts/check` or the workflows, which the pull request can weaken.

`Hosted_Merge_Gate` has the gate run every check, and `docs/process/merge-gate.md` has the decision not to skip tests that passed before, so 2 and 3 need changed requirements, to be agreed with the user first. `Gate_Isolation` still has to hold.

Done when the gate is met.
