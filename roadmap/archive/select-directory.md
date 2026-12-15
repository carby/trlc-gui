+++
id = "select-directory"
title = "Implement and test Select_Directory"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Select_Directory` passes in CI; the manual checklist step is written"
milestone = ["minimal"]
depends_on = ["tkinter-gui", "discover-files", "one-window"]
closed = 2026-12-15
outcome = "shipped"
shipped_as = "branch select-directory"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Select_Directory` (Must):

> The application shall let the user choose a project directory to load.

Not implemented yet. Verification method from the test plan, section 5: Test, Demonstration. Level: UI (dialog faked), manual.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Select_Directory` passes in CI; the manual checklist step is written.

**2026-12-15: shipped in branch select-directory.** App.choose_directory() asks with tkinter.filedialog.askdirectory (parent=root, mustexist=True), starting at the shown project's directory, or requested before the first project, and loads the answer; cancelling ("" or ()) changes nothing. Reached from a File menu in the window's menu bar, whose Open… shows Ctrl+O, and from Ctrl+O and Ctrl+Shift+O bound on root; the other shortcuts stay with standard-shortcuts. The menu was only a phrase in sequence diagram 1; the class diagram now has it. Since the interim synchronous load() calls update(), which can run a second Ctrl+O, App.loading makes load() and choose_directory() ignore requests during a load; marked interim, and responsive-while-loading's prose says to remove it there in favour of Latest_Load_Wins. Manual checklist step 1 opens a directory both ways and cancels once. Tests fake the dialog: choosing loads and lists the project, cancelling changes nothing, Ctrl+O in both cases and the menu ask, the dialog's start before any project and after a failed load, no nested load or dialog, the menu bar holds File. Architecture review: no must-fix; all findings applied; Alt+F and F10 left for keyboard-navigation to check. Seen to fail on 2026-12-15: a cancel that loads, no upper-case Ctrl+O, a menu doing nothing, no menu bar, nested loads or dialogs, loading stuck, no or a wrong start directory.
