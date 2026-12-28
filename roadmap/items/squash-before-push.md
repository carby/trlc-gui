+++
id = "squash-before-push"
title = "Squash a branch before it is pushed, and have the gate hold it to that"
bucket = "now"
rank = 5
filed = 2026-12-27
gate = "the command is seen to push one checked commit and leave the working branch alone, and to push nothing when a check fails or master conflicts; and the merge gate is seen to refuse a pull request of two commits"
depends_on = ["hosted-merge-gate"]

[refs]
files = ["scripts/hosted-gate", "docs/process/merge-gate.md", "docs/process/roadmap-item-workflow.md", "README.md"]
+++

Have a command squash a branch into one commit and check that commit before it is pushed, and have the merge gate refuse a pull request of several commits.

What is wrong: since the gate in each clone was retired, "squash the branch into one commit before pushing it" is only a rule in `CLAUDE.md`, `README.md` and `docs/process/roadmap-item-workflow.md`. A branch of several commits can be pushed by mistake: the check pipeline then checks only the newest, and the gate squashed them all the same, until `Single_Commit_Branch`.

Why it matters: the user wants every commit that gets to GitHub to have been checked, and the local check to run on exactly the commit that is pushed.

Decided by the user on 2026-12-27, both parts:
- **A command**, for example `scripts/propose`. It leaves the working branch and its commits alone, makes one commit of it on top of the newest master in a throwaway branch and folder, runs `scripts/check` on that commit, and pushes it as the branch of the pull request only if everything passes. On a conflict with master it stops and says so. After a review, it is run again from the same working branch.
- **The gate refuses a pull request of more than one commit**, before it runs any check, and says to squash first. This is what enforces it, since anyone can push without the command. It holds for contributors too.

Rejected: a git hook that refuses the push, since every clone would have to turn it on; and leaving the squash to the gate alone, which checks no commit but the newest before it.

Both need a requirement in `requirements/process.trlc`, with a row in the test plan, to be agreed with the user first. The gate's part changes `docs/process/merge-gate.md`.

The gate's part is done (`Single_Commit_Branch`). Left: a pull request of two commits is seen to be refused in carby/gate-trial, and the command.

Done when the gate is met.
