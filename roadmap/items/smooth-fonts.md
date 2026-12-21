+++
id = "smooth-fonts"
title = "Implement and test Smooth_Fonts"
bucket = "now"
rank = 1
filed = 2026-12-21
gate = "a test tagged `# lobster-trace: TRLC_GUI.Smooth_Fonts` passes in CI; the text is seen to be smooth and in fc-match sans-serif's font on plain Linux under X11 and under WSLg, recorded in the closing note; Python_With_Tk, Local_Build_And_Install, README.md and their tests agree with the chosen route"

[refs]
files = ["requirements/gui.trlc", "requirements/process.trlc"]
+++

Implement and verify `TRLC_GUI.Smooth_Fonts` (Must):

> On every supported platform, the application shall draw all its text anti-aliased, in the font that fontconfig gives for sans-serif (fc-match sans-serif), as other desktop applications on the same machine do.

Why: uv's own Python builds have a Tk without Xft, which draws only unsmoothed X core fonts (Helvetica 9 on Debian 13), while a Tk with Xft, like the one gitk uses, draws fontconfig's font smoothly (DejaVu Sans 10).

Not implemented yet. Verification method from the test plan, section 5: Test, Demonstration. Level: System, manual on X11 and under WSLg.

**What was found on 2026-12-21**, on Debian 13 under X11 with xmonad:
- uv's CPython 3.11.13 (Tk 8.6.14), 3.13.15 and 3.14.8 (Tk 9.0.4): no `::tk::pkgconfig`, TkDefaultFont `helvetica` or `nimbus sans l`, 52 core-font families. No uv build has Xft.
- The system Tk 8.6.16 (`wish`, gitk's): `fontsystem xft`, TkDefaultFont `DejaVu Sans` 10, 82 families.
- uv's `_tkinter` loads `libtk8.6.so` dynamically and finds uv's own copy through the interpreter's RPATH (`$ORIGIN/../lib`), so LD_LIBRARY_PATH can't replace it. Preloading the system libraries works: `LD_PRELOAD="/usr/lib/x86_64-linux-gnu/libtcl8.6.so /usr/lib/x86_64-linux-gnu/libtk8.6.so"` with `TCL_LIBRARY=/usr/share/tcltk/tcl8.6 TK_LIBRARY=/usr/share/tcltk/tk8.6` gave uv's 3.11 the system Tk 8.6.16 with Xft and DejaVu Sans 10.

**The route is still to choose**, and Python_With_Tk was rewritten on 2026-12-21 to allow either:
1. The distribution's Python with python3-tk. Plain, but its version follows the distribution (3.11 on Debian 12, 3.13 on Debian 13, 3.12 on Ubuntu 24.04), not the 3.11 that Python_Project, .python-version and Local_Build_And_Install name, and the tests would have to run on it too.
2. uv's Python 3.11 with the distribution's libtk8.6 loaded in its place by the trlc-gui launcher. Keeps one Python version, but LD_PRELOAD needs a re-exec before tkinter loads, the paths differ between distributions, and Tk 8.6.14 against 8.6.16 script libraries is untested.

Either way a system package is needed (python3-tk or libtk8.6), so README.md's install section and its known problems change. Until this item closes, tests/test_project.py's Python_With_Tk tests and Local_Build_And_Install's system test still check the old wording (uv's own Python, no system package).

UI tests that measure text (test plan, section 2) may need care: an Xft font's widths differ from the core fonts'.

Done when the implementation is merged, a test tagged `# lobster-trace: TRLC_GUI.Smooth_Fonts` passes in CI, and the manual check (test plan 4.7, item 6) has passed on plain Linux and under WSLg.
