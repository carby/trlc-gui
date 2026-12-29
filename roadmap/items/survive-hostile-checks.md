+++
id = "survive-hostile-checks"
title = "Keep the window usable when a project's checks never finish"
bucket = "next"
rank = 2
filed = 2026-12-29
gate = "with a project whose check is matches(s, \"(a+)+$\") on a string that makes it backtrack, and with one that computes 7 ** 9999999999, the window keeps handling input, and the user can open another project without killing the application; the time to load a normal project is measured before and after, and the user finds it acceptable"

[refs]
files = ["src/trlc_gui/model/loader.py", "src/trlc_gui/model/background.py", "docs/trlc-upstream-wishlist.md"]
+++

A very small project can freeze the window until the process is killed. `Responsive_While_Loading` promises that input is handled within 100 ms during a load.

Found by a security review on 2026-12-29, and confirmed by running it: a check with `matches(s, "(a+)+$")` on 40 `a`s and a `!`, one with `7 ** 9999999999`, and one with `2 ** 99999999999`. In each case the UI thread's timers never ran again. The project needn't be hostile: a careless regular expression is enough.

Why: trlc evaluates each of these as one operation in Python's `re` or integer code, which holds the global interpreter lock throughout. The load has its own thread, but the UI can't run beside it, and a thread can't be stopped.

Suggested, to be settled in the architecture step: load in a separate process, which can be stopped when a newer load starts or the user asks. A limit on its time and memory would also contain very large files, which trlc reads whole: a sparse 200 GB file gave a `MemoryError` under a 4 GB limit, and without a limit is expected to use up the memory.

To consider:
- `Latest_Load_Wins`'s rationale says that a running load can't be cancelled. That would change.
- The `Project` snapshot would have to be copied between processes, which costs time on large projects.
- Limits on powers and regular expressions belong in trlc: perhaps an entry in `docs/trlc-upstream-wishlist.md`.

Done when the gate is met.
