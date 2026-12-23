+++
id = "details-title-space"
title = "Increase the space below the details pane's title"
filed = 2026-12-21
gate = "the details pane shows clearly more space between the record's title and the Type line; a UI test checks the title tag's spacing below; scripts/check passes"
closed = 2026-12-23
outcome = "shipped"
shipped_as = "branch details-title-space"

[refs]
files = ["src/trlc_gui/ui/details_pane.py"]
+++

Cosmetic, not a new requirement: the user found the details pane's heading cramped on 2026-12-21 (screenshot of TRLC_GUI.Smooth_Fonts).

The title (the record's full name, bold at 1.3 times the default size) has `spacing3=4` (`details_pane.py`, the "title" tag), 4 pixels, before the Type, Name and File lines. Increase the space below the title rather than adding a blank line, so the gap can be sized on its own and copying the text gives no extra line. A size relative to the font, such as half a line of the default font, keeps it right after smooth-fonts changes the font and as zoom-text changes its size.

Done when the change is merged, its UI test passes in CI, and the new spacing has been seen in the running app.

**2026-12-23: shipped in branch details-title-space.** The space below the details' title is one line of the default font, as high as the blank line before the fields, instead of 4 pixels: spacing3 on the title tag, set in DetailsPane._size_fonts() at the start and at every zoom step. The user chose a whole line on 2026-12-23, from a picture of 4 pixels, half a line and a whole line; half a line was hard to tell from before. tests/ui/test_details_pane.py measures the tag and what is drawn, also for a title that wraps, and that copied text has no extra line. Seen to fail: 4 pixels again, and the space not following the zoom. At closing, the user's look at it in the running app was still to be done; it comes before the merge.
