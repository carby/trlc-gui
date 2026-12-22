+++
id = "fast-forward-from-upstream"
title = "Let master fast-forward to upstream without re-running CI"
filed = 2026-12-22
gate = "in a throwaway clone, a master behind its upstream is seen to move to exactly upstream's commit with no CI run and no merge commit; a fast-forward to a local branch, a direct commit and an update of a diverged master are seen to be refused; the requirements, test plan and process diagrams describe it, and scripts/check passes"
closed = 2026-12-22
outcome = "shipped"
shipped_as = "branch fast-forward-from-upstream"

[refs]
files = [".githooks/reference-transaction", ".githooks/ci-gate", "scripts/setup-hooks", "requirements/process.trlc", "docs/test-plan.md", "docs/process/activity-diagrams.md", "docs/process/use-cases.md"]
+++

A bug in the merge gate: there is no supported way to bring a clone's master up to date with the remote's. It affects `TRLC_GUI.Merge_Gate` and `TRLC_GUI.Test_Every_Master_Commit`, in `requirements/process.trlc`.

What is wrong: the gate was designed when the project had no remote, so it treats every forward move of master as a branch being merged. When upstream's master is simply ahead of the local one:

- A fast-forward is refused. `.githooks/reference-transaction` only lets master move forward to a merge commit that `ci-gate` has just passed.
- `scripts/setup-hooks` sets `branch.master.mergeOptions --no-ff`, so `git pull` makes a merge commit instead. `ci-gate` then runs `scripts/check` on every commit it brings in. If it passes, the extra merge commit makes the local master diverge from upstream's.
- The CI notes don't help. Git doesn't fetch or push `refs/notes/ci` by default. Even with the notes at hand, `current_note` in `ci-gate` only accepts one made with the check command of the *local* master's tip, and commits that upstream merged later name a later master.

Seen on 2026-12-22: master at 758412a was 28 commits behind upstream's 6bf99d0 and an ancestor of it. Only 3 of the 28 had a CI note in the clone, and only 10 had one on the remote, whose notes stop at 226238f. The local master was replaced by hand instead: it was renamed, and a new master was created at upstream's, which the ref hook allows. Renaming a branch also moves its settings, so the new master lost `mergeOptions --no-ff` until `scripts/setup-hooks` is run again.

Why it matters: this happens on every update from upstream, on code the gate already checked when it was merged there. The runs cost a lot of time and find nothing new, and the only ways out are to go round the gate, which teaches people to do so.

Done looks like:

- One documented command brings master up to upstream's when the local master is an ancestor of it. Master ends at exactly upstream's commit, with no merge commit and no CI runs.
- Everything else is guarded as now: a local branch still can't be fast-forwarded into master, and direct commits are still refused.
- If the local master has commits upstream lacks, the command stops, changes nothing and says so.
- `Merge_Gate` and `Test_Every_Master_Commit` say what is allowed, and `docs/test-plan.md` (section 7, which says there is no remote), `docs/process/activity-diagrams.md` (diagram 1) and `docs/process/use-cases.md` (diagram 1, which says merging a branch is the only way a change reaches master) match.

Open point for the plan: what makes an upstream commit trusted.

- **It is on the remote's master**, as last fetched. Simple, but nothing stops an unchecked commit from being pushed there, and a remote-tracking ref can be changed locally.
- **It has a passing CI note from upstream.** Stronger, but then `refs/notes/ci` has to be pushed and fetched along with master, and merged when two clones both added notes. The notes missing on the remote today would have to be filled in.

Verification method: Inspection and Demonstration, in throwaway clones with a stand-in remote, never on the real master.

**2026-12-22: shipped in branch fast-forward-from-upstream.** Master is updated with git pull --ff-only, under a new requirement, Update_From_Remote, rather than only amendments to the two this item names. The open point was settled by the user: the remote's master is trusted as last fetched, if it advanced only by merges; CI notes aren't shared. The rule is in .githooks/ci-upstream, with unit tests. Beyond the item: a merge into master is refused while master is behind the remote's, since a branch started from the remote's newer master would otherwise bring its commits through the gate again.

Demonstrated on 2026-12-22 in throwaway clones with a stand-in remote, the branch's hooks and a stub check that counts its runs, git 2.39.5; 18 cases, all as expected. A master two merges behind moved to exactly the remote's tip with no run and no merge commit, also from a subdirectory, from a linked worktree and with pull.rebase on. Refused: a fast-forward to a local branch, to origin/feature and to a commit short of the tip, a direct commit, a plain git pull and any merge while behind. A diverged master stopped with nothing changed, and the README's way back worked. A direct commit on the remote's master was refused by name, came in through the gated merge, and other clones then updated over it; one that failed its run was refused. A clone with the older hooks refuses its first update, and needs git -c core.hooksPath=/dev/null pull --ff-only once.
