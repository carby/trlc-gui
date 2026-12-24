+++
id = "ci-gate-killed-check"
title = "A check that is killed is recorded as a failure of the commit"
filed = 2026-12-24
closed = 2026-12-24
outcome = "shipped"
shipped_as = "branch skip-unaffected-tests"

[refs]
files = [".githooks/ci-gate"]
+++

What is wrong: `.githooks/ci-gate` records any exit status of `scripts/check` other than 0 and 2 as `fail`. That includes a check that was killed, for example with status 137 when memory runs out. Found in the CI review of `skip-unaffected-tests`, on 2026-12-24.

Why it matters: the gate reuses a failed note, so every later merge of the commit is refused until someone removes the note, though nothing is wrong with the commit.

Done when only exit status 1 is recorded as a failure, and any other than 0 stops the merge without a note, as status 2 does today, so a retry runs the commit again.

**2026-12-24: shipped in branch skip-unaffected-tests.** Done together with skip-unaffected-tests, whose review found that a killed check could also erase a recorded failure, so that an older pass counted again.
