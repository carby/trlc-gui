+++
id = "keyboard-navigation"
title = "Implement and test Keyboard_Navigation"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Keyboard_Navigation` passes in CI; the manual checklist step is written"
depends_on = ["record-details", "show-diagnostics"]
closed = 2026-12-18
outcome = "shipped"
shipped_as = "branch keyboard-navigation"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Keyboard_Navigation` (Should):

> The application shall let the user reach every function and move through the record list, record details and diagnostics using only the keyboard.

Why: Browsing many requirements is faster without switching to the mouse, and it keeps the tool accessible.

Not implemented yet. Verification method from the test plan, section 5: Test, Demonstration. Level: UI, manual.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Keyboard_Navigation` passes in CI; the manual checklist step is written.

**2026-12-18: shipped in branch keyboard-navigation.** Tab and Shift+Tab step through the details' links (boxed, scrolled into view) and on to the next or previous widget; Enter and keypad Enter follow the current link, which also serves Standard_Shortcuts' Enter. RecordTree and DiagnosticsPane always keep a focus row, so the arrow keys work as soon as the list is tabbed into, after a jump and after a reload; ttk ignores them otherwise. F10 and Alt+F reach the File menu, tested. The manual checklist's step 2 now lists the keyboard-only walk. Architecture review: no must-fix; all should-fixes applied: the first arrow key in the diagnostics selects the first one rather than skipping it; the current link is forgotten only when another widget takes the focus, not the window losing it or a menu; the ChecksBanner has a Show error button, so its function is reachable by Tab and Space; the insert mark follows the current link, so the arrow keys and Page Down scroll on from it; Control+Tab leaves the details past every link (it matches <<NextWindow>>, which wins over its own binding, so the handler reads the Control bit). Nits applied: a focus ring on the details, the inactive selection colour for the current link, Alt+F then O tested end to end. Simplified on the way: the Treeviews' FocusIn bindings were redundant with show(), and dropped. Seen to fail on 2026-12-18: no focus row after show() in either list, select() keeping the old focus row, show() or FocusOut keeping the link, Shift+Tab from none to the first link, no scroll, no raise, no keypad Enter, no box.
