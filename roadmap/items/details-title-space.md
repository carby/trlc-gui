+++
id = "details-title-space"
title = "Increase the space below the details pane's title"
bucket = "now"
rank = 6
filed = 2026-12-21
gate = "the details pane shows clearly more space between the record's title and the Type line; a UI test checks the title tag's spacing below; scripts/check passes"

[refs]
files = ["src/trlc_gui/ui/details_pane.py"]
+++

Cosmetic, not a new requirement: the user found the details pane's heading cramped on 2026-12-21 (screenshot of TRLC_GUI.Smooth_Fonts).

The title (the record's full name, bold at 1.3 times the default size) has `spacing3=4` (`details_pane.py`, the "title" tag), 4 pixels, before the Type, Name and File lines. Increase the space below the title rather than adding a blank line, so the gap can be sized on its own and copying the text gives no extra line. A size relative to the font, such as half a line of the default font, keeps it right after smooth-fonts changes the font and as zoom-text changes its size.

Done when the change is merged, its UI test passes in CI, and the new spacing has been seen in the running app.
