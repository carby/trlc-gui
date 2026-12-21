+++
id = "zoom-text"
title = "Implement and test Zoom_Text"
bucket = "now"
rank = 4
filed = 2026-12-21
gate = "a test tagged `# lobster-trace: TRLC_GUI.Zoom_Text` passes in CI"
depends_on = ["smooth-fonts"]

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Zoom_Text` (Should):

> The application shall make all text in its window larger with Ctrl+Plus, smaller with Ctrl+Minus, and the default size again with Ctrl+0, accepting Ctrl+= for Ctrl+Plus and the keypad's plus, minus and 0, and shall keep the record list, the record details and the diagnostics readable together at every size it offers.

Why: no one text size suits every screen and every user, and Tk doesn't follow the desktop's text scaling. The size isn't kept between runs.

Not implemented yet. Verification method from the test plan, section 5: Test, Demonstration. Level: UI, manual.

After smooth-fonts, since the steps and the default size are those of the fonts it chooses. The named Tk fonts (TkDefaultFont, TkHeadingFont, TkFixedFont and the copies the panes make for bold and italic) all have to follow, and the Treeview row height, which ttk doesn't derive from the font. The record list's measured column widths and the window's minimum size (One_Window) depend on the font, so they must be redone at each step. The keysyms differ between keyboards: plus, equal, KP_Add, minus, KP_Subtract, 0 and KP_0 (KP_Insert with Num Lock off).

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Zoom_Text` passes in CI.
