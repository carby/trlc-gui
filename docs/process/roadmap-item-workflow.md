# Working on a roadmap item

How an item in [`roadmap/items/`](../../roadmap/items/) goes from the queue
to master. It's written for a lead agent, the session the user talks to,
which hands reviews and implementation to other agents.

Three things are produced in turn: the architecture change, the plan, and
the diff. Each is reviewed by another agent, then approved by the user,
before the next one starts.

```mermaid
flowchart TD
    start((" ")):::initial --> req("1. read the item and<br/>its requirement")
    req --> arch("2. change the architecture<br/>in docs/")
    arch --> archrev("architect agent<br/>reviews the diff")
    archrev --> ok1{"user approves the<br/>architecture?"}
    ok1 -->|"[no]"| arch
    ok1 -->|"[yes]"| plan("3. plan implementation<br/>and verification")
    plan --> planrev("agents that suit the change<br/>review the plan")
    planrev --> ok2{"user approves<br/>the plan?"}
    ok2 -->|"[no]"| plan
    ok2 -->|"[yes]"| impl("4. cheaper agents implement it,<br/>in parallel where they can")
    impl --> diffrev("5. another agent<br/>reviews the diff")
    diffrev --> ok3{"user approves<br/>the diff?"}
    ok3 -->|"[no]"| impl
    ok3 -->|"[yes]"| gate("6. push the approved commit, open the pull request;<br/>a cheaper agent runs scripts/merge")
    gate --> passed{"gate passed?"}
    passed -->|"[no]"| impl
    passed -->|"[yes]"| done(((" "))):::final

    classDef initial fill:#000,stroke:#000
    classDef final fill:#000,stroke:#000
```

## 1. Read the requirement

Read the item, then the requirement it names in
[`requirements/`](../../requirements/), with its rationale and the
requirements it is derived from. Work on a new branch.

Some items, such as bugs, have no requirement of their own. Work from the
design or the requirement that the item says is broken. If the requirement
itself is unclear or needs to change, ask the user before going on.

## 2. Change the architecture

Read the diagrams the item touches, in [`docs/gui/`](../gui/) for the
application or in this directory for the development process. Change them to
show the design after the item is done. No code yet.

1. An **architect** agent reviews the diff of `docs/` against the
   requirement and the rest of the design.
2. The **user** approves it.

If the item needs no architecture change, say so and why in the plan, so
that the plan's reviewers and the user can disagree.

## 3. Plan the implementation and verification

The plan says:

- **Implementation**: which modules change and how, split into tasks. Name
  the files each task owns, and which tasks can run in parallel.
- **Verification**: the tests to write, following the
  [test plan](../test-plan.md): the level (section 2), the design technique
  (section 3), the conditions to add to section 4, and the requirement's row
  in section 5. Include any manual check.
- **Done**: how the item's `gate` will be met.

Implementers start without the conversation, so the plan has to be enough
on its own.

1. One or more agents **that suit the change** review the plan:

   | The change is about | Reviewer |
   |---|---|
   | Module boundaries, threads, data flow, use of trlc | Architect |
   | Workflows, `scripts/`, packaging, installation | DevOps |
   | Widgets, layout, Tk behaviour | Front-end |
   | What the user sees, wording, keyboard use | UX |
   | Mostly tests, or hard to verify | Test |

   Use several when the change crosses areas, and another role when none of
   these fits.
2. The **user** approves it.

## 4. Implement

Hand the approved plan to agents on a cheaper model than the lead's. Run
several in parallel when their tasks don't touch the same files, each in its
own git worktree, and bring their work together on the item's branch.

- An implementer that finds the plan or the architecture wrong stops and
  reports it. The lead takes a changed design back to step 2, and a changed
  plan back to step 3.
- The commits made on the way stay local, and needn't pass every check: they
  are squashed before the first push, by `scripts/squash-and-push`.
- The lead closes the roadmap item on the same branch, and runs
  `scripts/check` before the review.

## 5. Review the diff

1. An agent **that didn't write the code** reviews the whole branch against
   the requirement, the architecture and the plan. Choose it as in step 3.
2. The lead runs `scripts/squash-and-push --no-push -F <message>`
   ([diagram](merge-gate.md#7-squash-check-and-push-a-branch)). It makes the
   branch **one commit on top of the newest master** and runs `scripts/check` on
   it. The message lists all that the change does.
3. The **user** approves that commit, its message included.

## 6. Merge

1. The lead runs `scripts/squash-and-push`, which pushes the approved commit, and
   opens a pull request with the message as its title and description. The gate
   makes those the message on master.
2. The check pipeline passes on GitHub.
3. An agent on a cheaper model runs `scripts/merge <number>` and reports the
   result. It doesn't fix failures or work around the gate.

The user's approval of the diff covers these three, if the lead has said so
when asking, and what is pushed is what was approved. To show the user the
diff on GitHub, the lead can open the pull request before step 5.

When asking, the lead also names the part of the version that the change should
raise, by the rules in [`merge-gate.md`](merge-gate.md), section 3. The gate
works it out itself and says it in its first comment on the pull request, which
`scripts/merge` shows. If the two differ, the agent tells the lead at once, and
the lead stops the run and asks the user.

**Approving a merge that changes what users install also approves publishing
it** ([`delivery.md`](delivery.md)): `src/`, `LICENSE`, or the project's metadata or
build system in `pyproject.toml`. A version on PyPI can be withdrawn but not
replaced. The lead says so when asking, and names the version to expect.

- **Busy**: the agent waits until the other merge is done and tries again.
- **Behind master**, or **several commits**: the lead runs
  `scripts/squash-and-push` again, and starts again.
  If that gives no conflicts, it needs no new approval.
- **Failed checks**, or a conflict: back to the lead. If fixing it changes the
  diff, the new diff goes through step 5 again.

## Reviews and approvals

- **Reviewers start fresh.** Give them the requirement, the diff or the plan,
  and what to look for, not the lead's own opinion of it. They report
  findings and change nothing.
- **The lead handles the findings before asking the user**, and has a large
  rework reviewed again.
- **The user is curious, not only a gatekeeper.** When asking for approval,
  explain what changes and why, what the reviewer found, what was done about
  it, and anything still disputed.
- **Only the user approves.** A reviewer's approval doesn't replace it, and
  approval of one step doesn't cover the next. Wait for the answer.
