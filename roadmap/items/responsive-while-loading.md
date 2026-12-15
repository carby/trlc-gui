+++
id = "responsive-while-loading"
title = "Implement and test Responsive_While_Loading"
bucket = "next"
rank = 6
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Responsive_While_Loading` passes in CI"
depends_on = ["use-trlc-api", "tkinter-gui", "one-window"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Responsive_While_Loading` (Should):

> While a project is loading, the application shall stay responsive, handling user input within 100 ms, show that it is loading, and keep showing the previously loaded project until the new one is ready.

Why: Large projects can take seconds to load and check, and the user should be able to keep reading the old view in the meantime. 100 ms is about where a delay starts to feel sluggish, and a number makes the requirement testable.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Non-functional.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Responsive_While_Loading` passes in CI.

**2026-12-15, from select-directory:** `App.load()` is synchronous until this item, and ignores a load asked for while one runs, through `App.loading`. Remove that flag here: the newer load wins instead (state diagram 1, `Latest_Load_Wins`), through `loader.busy()` and the generation numbers.
