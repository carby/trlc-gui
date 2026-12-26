+++
id = "hosted-merge-gate"
title = "Run the merge gate on GitHub"
bucket = "now"
rank = 1
filed = 2026-12-26
gate = "requirements say what the hosted gate does, and their tests pass; on carby/trlc-gui, a pull request with one failing commit is seen to be refused, also when its last commit passes, and one whose commits all pass to be merged; `scripts/setup-github --check` finds no difference with the checks required on master"

[refs]
files = ["requirements/process.trlc", "docs/process/activity-diagrams.md", "docs/process/use-cases.md", "docs/test-plan.md", "scripts/check", "scripts/setup-github", "README.md"]
+++

Run the whole merge gate in GitHub Actions, make its checks required on master, and simplify the local setup to match.

What is wrong: GitHub protects master since 2026-12-26 (`github-repo-setup`, archived) but runs no checks. Its merge button would skip the gate, so the owner merges with `scripts/merge` on their own computer and pushes past the protection.

Why it matters: a local gate can be got round, by the ways that diagram 1 in `docs/process/activity-diagrams.md` lists; each merge keeps the developer's computer busy; and a contributor's code runs there, with the owner's files and logins.

To decide in the design:
- **How every commit is checked** (`Test_Every_Master_Commit`), not only the last, without making pull requests slow.
- **Where the passed tests keys are kept.** The same diagram, "The same scheme on GitHub Actions", has a sketch.
- **What a branch that is behind master does.** `Rebase_Before_Merge` rebases it locally; the merged result has to be checked too.
- **Whose checks run**: the local gate runs master's script on the commits of a branch, so that a branch can't change its own gate.
- **What is left of the local gate**: `scripts/merge`, the hooks, the CI notes, and `Update_From_Remote`. `Run_CI_Locally` stays: one command for the checks, by hand and hosted.
- **The owner's exception** in the ruleset: whether it can be narrowed or go. For force pushes and deletion, the owner chose to keep it until there are more contributors.
- **How actions stay up to date.** They have to be pinned to a commit hash, and Dependabot gives no alerts for those, so perhaps its pull requests for new versions, for GitHub Actions only.

Not part of it: the other Python versions (`test-every-python-version`, which builds on this) and publishing to PyPI (`packaging-requirements`).

Done when the gate is met and the diagrams in `docs/process/`, the test plan and `README.md` describe the hosted gate.
