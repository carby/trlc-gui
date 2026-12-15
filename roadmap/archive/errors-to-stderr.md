+++
id = "errors-to-stderr"
title = "Implement and test Errors_To_Stderr"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Errors_To_Stderr` passes in CI"
milestone = ["minimal"]
depends_on = ["tkinter-gui", "one-window"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch errors-to-stderr"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Errors_To_Stderr` (Must):

> The application shall print the stack trace of every unexpected error in its own code to standard error, and shall keep running if the error happened while handling an event.

Why: The application is started from a terminal, so standard error is where the user looks, and desktop sessions that start it under systemd send it to the journal. Continuing is the GUI toolkit's default and is safe because the application never modifies files.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Fault injection.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Errors_To_Stderr` passes in CI.

**2026-12-15: shipped in branch errors-to-stderr.** No production code: Tkinter's default Tk.report_callback_exception prints a callback's stack trace to sys.stderr and keeps the main loop running, and Python prints an error raised before the loop and exits with status 1. Every callback kind goes through CallWrapper to report_callback_exception (bind, menu command, trace_add, after, after_idle, wm protocol). tests/ui/test_errors.py pins that App and cli leave both alone: App doesn't override report_callback_exception; a fault in an event binding, a key binding, a menu command, a variable trace and a timer is printed in the real main loop and the next event runs; a trlc-gui subprocess prints a failing File › Open… through the real stderr and keeps running; App() raising at startup ends with status 1 and the trace. Polling loops that reschedule first come with their items. Manual checklist step 4 says how to cause an error for the journal. Architecture review: no must-fix; two test timing races fixed (chained timers; open after the first load), doc notes applied. Seen to fail on 2026-12-15: errors swallowed, quitting on an error, printing only a message, and cli hiding a startup error.
