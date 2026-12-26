+++
id = "separate-agent-login"
title = "Give agents a GitHub login of their own"
bucket = "later"
rank = 7
filed = 2026-12-26
gate = "an agent can push branches and open pull requests, but is seen to be refused when it starts the merge gate, approves a pull request or changes the settings of the repository"
blocked_on = "whether it is worth setting up, and which kind of login: the user wants it eventually, but on 2026-12-26 it wasn't pressing"
depends_on = ["hosted-merge-gate"]

[refs]
files = ["requirements/process.trlc", "docs/process/roadmap-item-workflow.md"]
+++

Agents work on the computer of the owner with the login of the owner, so GitHub can't tell them apart. An agent can start the merge gate, approve a pull request, and change or suspend the protection of master. Only `docs/process/roadmap-item-workflow.md`, which has the agent ask first, stands in the way (`Owner_Starts_Gate`).

Why it matters: a mistake by an agent, or an instruction hidden in something it reads, has the full rights of the owner.

Two ways, to compare:
- **An account of its own** for agents, with write access only. Its pull requests can then be approved by the owner on GitHub, which the pull requests of the owner can't.
- **A limited token** of the owner's, without the rights to administer the repository or start the gate. Its pull requests still count as the owner's.

Either way, the login of the owner, both that of `gh` and the SSH key, has to be out of reach of the agents, or they can still use it.

Done when the gate is met, or the item is declined.
