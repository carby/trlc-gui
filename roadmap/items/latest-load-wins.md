+++
id = "latest-load-wins"
title = "Implement and test Latest_Load_Wins"
bucket = "next"
rank = 7
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Latest_Load_Wins` passes in CI"
depends_on = ["responsive-while-loading"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Latest_Load_Wins` (Should):

> If the user asks to load or reload while a load is running, the application shall start the new load at once and discard the result of the earlier one.

Why: A running load cannot be cancelled, and the user should always end up seeing what they asked for last, such as a file saved during a long load.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Unit.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Latest_Load_Wins` passes in CI.
