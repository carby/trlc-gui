+++
id = "record-list-column-gap"
title = "Fix the gap right of the record list's columns"
filed = 2026-12-21
gate = "a UI test, seen to fail before the fix, checks that after a load and after the window grows the record list's columns fill its width; it passes in CI"
closed = 2026-12-22
outcome = "shipped"
shipped_as = "branch record-list-column-gap"

[refs]
files = ["src/trlc_gui/ui/record_tree.py"]
+++

Bug, against the record list's own design (`record_tree.py`: "The name column takes the extra width"), not a new requirement.

**Seen on 2026-12-21**, on plain Debian 13 under xmonad (screenshot taken then): the Record and Type headings ended at about two thirds of the list's width, with an empty strip before the scrollbar. The diagnostics pane's columns filled their width.

**Reproduced under Xvfb**, with the requirements/ project, measuring the Treeview's width against the sum of its displayed columns' widths:

| Step | Tree | Columns | Gap |
|---|---|---|---|
| Empty window, 1000x700 | 475 | 473 | 2 |
| After the load | 475 | 438 | 37 |
| Window 2000x900 | 808 | 438 | 370 |
| Window 500x400 | 269 | 267 | 2 |
| Window 2000x900 again | 769 | 767 | 2 |

The gap opens when `show()` narrows the Type column to fit its texts: the `#0` column, the only one with `stretch`, doesn't take the freed width, and then doesn't grow with the window. It closes only once the window has been narrower than the columns. That fits ttk's Treeview, which shares out only a change in the widget's own width among the stretchable columns, and doesn't react to a column's width being set; to be confirmed. xmonad gives a new window its full size at once, so the gap stayed.

A likely fix: after `show()` sets the column widths, give `#0` what the others leave of the Treeview's width. The test can trace `Record_List`, and also needs the narrow-list case: `NAME_MIN_WIDTH` and the capped Type and Problems columns must still hold.

Done when the fix is merged and that test passes in CI.

**2026-12-22: shipped in branch record-list-column-gap.** The likely cause above was wrong: ttk does share out the width again after a column's width is set. But configuring displaycolumns records the difference between the columns and the list as space to keep (RecomputeSlack in Tk's ttkTreeview.c), and show() did that after setting the widths. It now does it before them, and Tk fills the list by itself, so the name column's width isn't computed here. The same order caused a second symptom, not seen when this was filed: for a project with a Problems column the columns came out wider than the list, and that column ran off its right edge. Left as it was: a project shown before the window is first mapped, in a list narrower than its columns, keeps the names too wide until the next resize; not seen at the window's default size.

**2026-12-22: correction.** The case left as it was doesn't end at the next resize: the names stay too wide until the list has been wide enough for all its columns, or is rebuilt by a load or a search. Found in the review of the branch.
