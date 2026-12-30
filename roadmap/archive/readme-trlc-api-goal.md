+++
id = "readme-trlc-api-goal"
title = "Say in README.md that trlc-gui aims to use only trlc's API, and isn't there yet"
filed = 2026-12-30
gate = "README.md has the section, reviewed against Getting_Started_Guide, and the decision on Rust is recorded"
closed = 2026-12-30
outcome = "shipped"
shipped_as = "branch readme-trlc-api-goal"
reason = "as-planned"

[refs]
files = ["README.md", "requirements/process.trlc", "docs/trlc-upstream-wishlist.md"]
+++

Extend README.md's section "Why Python and Tkinter" with why no other language was practical, the goal of using only trlc's API, and how far trlc-gui is from it.

What is missing: the section says that trlc-gui uses trlc's Python package, which sounds as if its API gave everything the GUI needs. It doesn't, yet.

What it should say, briefly:
- **Why Python**: it is the only practical language at the moment. trlc can be used as a Python package or as a command, and the command doesn't give all the data that the GUI shows: where each record is in the files, all the sections it is in, and which problems belong to it are missing (`Use_TRLC_API`). Rust, with egui for the window, was an option, but was blocked by this: to get the missing data, it would have needed its own TRLC parser, which could disagree with trlc.
- **Why Tkinter**: given Python, it is the simplest choice. It comes with Python, so trlc is the only dependency (`Tkinter_GUI`, `Minimal_Dependencies`).
- **The goal**: trlc-gui gets all its data through trlc's API, and nothing else.
- **Where it is today**: the API doesn't say which record a problem belongs to, where a record ends, or whether the checks ran to the end. For these, trlc-gui relies on trlc's internals, including a changed copy of the loop that runs the checks.
- **What that means until then**: a new version of trlc can break it, so trlc-gui stays on trlc 4.x, and a test fails if the copied loop no longer matches trlc's.
- **The way there**: `docs/trlc-upstream-wishlist.md` lists each gap. When trlc closes one, trlc-gui drops its workaround.

`Getting_Started_Guide` asks only for the reasons today, so it gets the goal and the present state too, with its row in the test plan. To be agreed with the user first.

Also record in `roadmap/decisions.md` that Rust with egui was blocked because trlc's command doesn't give all the data, not rejected for good: if the data yielded by the trlc CLI is more complete one day, the question can be opened again.

This item only tells users. Proposing the gaps to the trlc project is not part of it.

Done when the gate is met.

**2026-12-30: shipped in branch readme-trlc-api-goal, as planned.** README.md, "Why Python and Tkinter", says why no other language was practical, that the aim is to use only the API of trlc, what still needs its internals, and that Rust with egui is an option for the future, if the data yielded by the trlc CLI is more complete. `Getting_Started_Guide` asks for the aim and what still needs the internals, the rationale of `Use_TRLC_API` gives the same reason, and the decision on Rust is in `roadmap/decisions.md`. The user reviewed the section on 2026-12-30. The row in the test plan needed no change: it has README.md reviewed against the requirement.
