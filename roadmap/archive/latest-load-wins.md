+++
id = "latest-load-wins"
title = "Implement and test Latest_Load_Wins"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Latest_Load_Wins` passes in CI"
depends_on = ["responsive-while-loading"]
closed = 2026-12-16
outcome = "shipped"
shipped_as = "branch responsive-while-loading"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Latest_Load_Wins` (Should):

> If the user asks to load or reload while a load is running, the application shall start the new load at once and discard the result of the earlier one.

Why: A running load cannot be cancelled, and the user should always end up seeing what they asked for last, such as a file saved during a long load.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Unit.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Latest_Load_Wins` passes in CI.

**2026-12-16: shipped in branch responsive-while-loading.** Shipped with responsive-while-loading, by the user's decision. BackgroundLoader.start() gives each load a generation and starts it at once on its own daemon thread, beside any older one, which can't be cancelled and runs to completion; poll() returns only the newest generation's result and drops the rest, and busy() is true until that result has been returned. A superseded result that comes in after the newest one waits in the queue until the next load's first poll(). The generation counters are touched only on the main thread. App: Ctrl+O and reload during a load start at once; the directory dialog opens during a load, starting at the shown directory, and timers, so poll_load and swap_in, still run while it is open. By the user's decision, F5 during a load restarts the load in flight (requested) rather than reloading the directory on screen, so F5 during an Open no longer drops the Open; after a failed load nothing runs and F5 reloads the shown directory. Tests: tests/model/test_background.py starts three loads and finishes them in all six orders, the newest included, and checks a second load runs while the first is held; UI tests cover choosing a directory during a load with the older load ending last, two reloads running at once, and F5 during an Open. For later items: keep-state-on-reload reads the state at swap time, not at load start; prompt-reload-on-change: starting or dropping a load never touches the watcher, only swap_in does. Seen to fail on 2026-12-16: older results not dropped, F5 reloading the shown directory during a load, F5 always reloading requested. Architecture review: see responsive-while-loading.
