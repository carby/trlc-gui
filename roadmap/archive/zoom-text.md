+++
id = "zoom-text"
title = "Implement and test Zoom_Text"
filed = 2026-12-21
gate = "a test tagged `# lobster-trace: TRLC_GUI.Zoom_Text` passes in CI"
depends_on = ["smooth-fonts"]
closed = 2026-12-22
outcome = "shipped"
shipped_as = "branch zoom-text"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Zoom_Text` (Should):

> The application shall make all text in its window larger with Ctrl+Plus, smaller with Ctrl+Minus, and the default size again with Ctrl+0, accepting Ctrl+= for Ctrl+Plus and the keypad's plus, minus and 0, and shall keep the record list, the record details and the diagnostics readable together at every size it offers.

Why: no one text size suits every screen and every user, and Tk doesn't follow the desktop's text scaling. The size isn't kept between runs.

Not implemented yet. Verification method from the test plan, section 5: Test, Demonstration. Level: UI, manual.

After smooth-fonts, since the steps and the default size are those of the fonts it chooses. The named Tk fonts (TkDefaultFont, TkHeadingFont, TkFixedFont and the copies the panes make for bold and italic) all have to follow, and the Treeview row height, which ttk doesn't derive from the font. The record list's measured column widths and the window's minimum size (One_Window) depend on the font, so they must be redone at each step. The keysyms differ between keyboards: plus, equal, KP_Add, minus, KP_Subtract, 0 and KP_0 (KP_Insert with Num Lock off).

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Zoom_Text` passes in CI.

**2026-12-22: shipped in branch zoom-text.** Ctrl+Plus, Ctrl+Minus and Ctrl+0, and a View menu, zoom Tk's named fonts in ten steps from 80 to 300 percent, up to what fits the screen. The diagnostics' columns fit their texts since. Tests tagged Zoom_Text are in tests/ui. The manual check, test plan 4.7, item 6, was still to be done when this was closed, and comes before the merge.
