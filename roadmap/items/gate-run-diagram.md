+++
id = "gate-run-diagram"
title = "Draw the path of a change on the merge gate's run page"
bucket = "later"
rank = 8
filed = 2026-12-27
gate = "a merged, a refused and a failed pull request are each seen drawn on their gate run's page, with working links"
blocked_on = "is GitHub's own graph of the gate's jobs, with clearer names, enough?"
depends_on = ["squash-before-push"]

[refs]
files = [".github/workflows/gate.yml", "scripts/hosted-gate", "docs/process/merge-gate.md"]
+++

Have the merge gate draw the whole path of a change on the summary page of its run, as a Mermaid diagram.

What is wrong: GitHub draws the jobs of one run as a graph, but nothing that spans runs. The Actions page is a flat list, where the pull request check and the gate's run of the same pull request can't be seen to belong together.

What it could show, for one pull request: the push, the pull request check, the gate's admission, its check, the merge and the commit on master; what passed, what was refused and why; and links to the pull request check's run, the pull request and the commit.

The job `report` in `.github/workflows/gate.yml` runs whatever happened, so it is the place for it: what a job writes to `GITHUB_STEP_SUMMARY` is shown on the run's page. Text from the pull request, such as its title, must not be able to change the diagram or the page (`Gate_Isolation`). Joining the two workflows into one run, only to get the graph, was ruled out: the gate runs from master, and the owner's review comes in between.

The user asked for this on 2026-12-27, as nice to have. It needs a requirement, to be agreed with the user first.

Done when the gate is met.
