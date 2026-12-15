+++
id = "prompt-reload-on-change"
title = "Implement and test Prompt_Reload_On_Change"
bucket = "next"
rank = 8
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Prompt_Reload_On_Change` passes in CI; the manual checklist step is written"
depends_on = ["reload", "discover-files"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Prompt_Reload_On_Change` (Should):

> When a .rsl, .trlc or .trlc.md file in the loaded directory is added, changed or deleted on disk, the application shall show a reload button that stays visible until the user reloads, shall not let the user dismiss it, and shall not reload until the user asks.

Why: Keeps the view from silently going stale while files are edited elsewhere, without resetting the user's selection or scroll position unexpectedly. The button cannot be dismissed, so a stale view always looks stale.

Not implemented yet. Verification method from the test plan, section 5: Test, Demonstration. Level: Unit (watcher), UI, manual.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Prompt_Reload_On_Change` passes in CI; the manual checklist step is written.

**2026-12-15, from checks-not-run:** `ChecksBanner` packs itself into `App.banners` when first shown. Give `StaleBanner` a fixed place beside it, with `pack(before=...)` or grid rows, so the two banners' order doesn't depend on which showed first.
