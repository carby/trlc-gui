+++
id = "smooth-fonts"
title = "Implement and test Smooth_Fonts"
filed = 2026-12-21
updated = 2026-12-22
gate = "tests tagged `# lobster-trace:` with TRLC_GUI.Smooth_Fonts, TRLC_GUI.Missing_Tkinter_Hint and TRLC_GUI.Unsmoothed_Text_Hint pass in CI; the text is seen to be smooth and in fc-match sans-serif's font on plain Linux under X11 and under WSLg, recorded in the closing note; Python_Project, Python_With_Tk, Local_Build_And_Install, README.md, section 4.5 of the test plan and their tests agree with the chosen route"
closed = 2026-12-22
outcome = "shipped"
shipped_as = "branch smooth-fonts"

[refs]
files = ["requirements/gui.trlc", "requirements/process.trlc"]
+++

Implement and verify `TRLC_GUI.Smooth_Fonts` (Must):

> On every supported platform, when the Tk it runs on is built with Xft, the application shall draw all its text anti-aliased, in the font that fontconfig gives for sans-serif (fc-match sans-serif), as other desktop applications on the same machine do.

Why: uv's own Python builds had a Tk without Xft, which draws only unsmoothed X core fonts (Helvetica 9 on Debian 13), while a Tk with Xft, like the one gitk uses, draws fontconfig's font smoothly (DejaVu Sans 10).

**Implemented on 2026-12-22; only the look under WSLg is left.** Someone with a Windows machine installs trlc-gui there as README.md says and does test plan 4.7, item 6 (without the zoom, which isn't built). Then this item closes.

**Seen in fresh containers on 2026-12-22**, with README.md's commands as written and uv 0.14.0:

| | Debian 12 | Debian 13 | Ubuntu 24.04 | Ubuntu 26.04 |
|---|---|---|---|---|
| Python, Tk | 3.11.2, 8.6.13 | 3.13.5, 8.6.16 | 3.12.3, 8.6.14 | 3.14.4, 8.6.17 |
| Install, start, update, uninstall | works | works | works | works |
| Text in a screenshot, DejaVu Sans 10 | smooth | smooth | smooth | smooth |
| Wheel by pip in a venv, and by pipx | works | works | works | works |

- Each known problem gave the error README.md quotes, and its command fixed it, also after an upgrade from Debian 12 to 13. The jagged text only on an older uv build, 3.11.13.
- **uv's newest builds have Xft**: with uv 0.14.0, 3.11.18, 3.12.16, 3.13.18 and 3.14.11, all Tk 9.0.5. What this item says below about uv's builds holds for the older ones. The route stays for now; `uv-python-by-default` is about going back.

**What was found on 2026-12-21**, on Debian 13 under X11 with xmonad:
- uv's CPython 3.11.13 (Tk 8.6.14), 3.13.15 and 3.14.8 (Tk 9.0.4): no `::tk::pkgconfig`, TkDefaultFont `helvetica` or `nimbus sans l`, 52 core-font families. No uv build has Xft.
- The system Tk 8.6.16 (`wish`, gitk's): `fontsystem xft`, TkDefaultFont `DejaVu Sans` 10, 82 families.
- uv's `_tkinter` loads `libtk8.6.so` dynamically and finds uv's own copy through the interpreter's RPATH (`$ORIGIN/../lib`), so LD_LIBRARY_PATH can't replace it. Preloading the system libraries works: `LD_PRELOAD="/usr/lib/x86_64-linux-gnu/libtcl8.6.so /usr/lib/x86_64-linux-gnu/libtk8.6.so"` with `TCL_LIBRARY=/usr/share/tcltk/tcl8.6 TK_LIBRARY=/usr/share/tcltk/tk8.6` gave uv's 3.11 the system Tk 8.6.16 with Xft and DejaVu Sans 10.

**The route was chosen on 2026-12-22: 1, the distribution's Python.** Until then Python_With_Tk allowed either:
1. The distribution's Python with python3-tk. Plain, but its version follows the distribution (3.11 on Debian 12, 3.13 on Debian 13, 3.12 on Ubuntu 24.04), not the 3.11 that Python_Project, .python-version and Local_Build_And_Install name, and the tests would have to run on it too.
2. uv's Python 3.11 with the distribution's libtk8.6 loaded in its place by the trlc-gui launcher. Keeps one Python version, but LD_PRELOAD needs a re-exec before tkinter loads, the paths differ between distributions, and Tk 8.6.14 against 8.6.16 script libraries is untested.

**Trial on 2026-12-22**, on Debian 13 under Xvfb, both routes against the same commit:

| | uv's 3.11 | 1. Debian's 3.13.5 and python3-tk | 2. uv's 3.11, Debian's Tk preloaded |
|---|---|---|---|
| Tk, default font | 8.6.14, Helvetica 9 | 8.6.16 with Xft, DejaVu Sans 10 | as 1, the same to the pixel |
| UI tests | pass | 258 pass, unchanged | 258 pass, unchanged |

- `uv tool install --python /usr/bin/python3` of the clone, and pip in a venv of `/usr/bin/python3`, both gave smooth text. A plain `uv tool install` failed: it chose uv's free-threaded 3.14 (`installable-with-default-python`).
- With an Xft Tk, starting from a deleted directory makes fontconfig print errors to stderr; the window opens and loads as before. `test_an_absolute_directory_needs_no_current_directory` compares stderr exactly, so it fails.
- `tests/test_project.py` fails where it asks for 3.11 and a uv-managed Python, as expected.

**Found in the review of the requirements, 2026-12-22:**
- Detecting Xft: uv's CPython 3.14.10 (Tk 9.0.4) does have `::tk::pkgconfig`, and reports `x11`; the builds above have none. The check must handle both.
- A distribution upgrade that replaces python3 under an installed trlc-gui ends in `ModuleNotFoundError: No module named 'trlc_gui'`, before any of its code runs; `uv tool upgrade --reinstall trlc-gui` repaired it. Simulated with two uv Pythons. It goes in the README's known problems.
- The README must name `/usr/bin/python3`, not `python3`, which follows the PATH: this machine has self-built Pythons in /usr/local/bin.
- `scripts/check` will need python3-tk, and should report it as a missing tool (exit 2).
- The distributions' Pythons: Debian 12 and 13 have 3.11 and 3.13, Ubuntu 24.04 and 26.04 have 3.12 and 3.14 (python3-tk on all). Ubuntu 22.04 (3.10) and Fedora 45 (3.15) are out of range. Fedora 44 (python3-tkinter) and Arch (tk) have 3.14. From their package services; only Debian 13 was run.

**Found in the architecture review, 2026-12-22, for the plan:**
- Commit order: the gate runs master's old `scripts/check` on every commit. Switch the environment first, with its test changes in the same commit; then the hints, which on uv's 3.11 would print at every start and fail four tests in `test_cli.py`.
- With only the switch, 4 tests fail: three in `tests/test_project.py`, and the deleted-directory one, which should tolerate only fontconfig's own lines.
- The install command works with every uv tried from 0.3.0 to 0.13.7, so the "uv too old" problem goes from the README, which still names a lowest version that was tested.
- Every font the views use is fontconfig's sans-serif on an Xft Tk, in all four themes, so the views need no change.

The goal is a package on PyPI, which can't bring a system package with it. So this item also covers two messages for a user who missed the instructions, moved here from `packaging-requirements`:

Implement and verify `TRLC_GUI.Missing_Tkinter_Hint` (Must) and Implement and verify `TRLC_GUI.Unsmoothed_Text_Hint` (Should).

Done when the implementation is merged, a test tagged `# lobster-trace: TRLC_GUI.Smooth_Fonts` passes in CI, and the manual check (test plan 4.7, item 6) has passed on plain Linux and under WSLg.

**2026-12-22: shipped in branch smooth-fonts.** The last open check, the look under WSLg (test plan 4.7, item 6, without the zoom), was done by Tommy on 2026-12-22, on Debian 12 under WSL: the text of the window and of the directory dialog is smooth. On that machine /usr/bin/python3 is 3.11.2, its Tk 8.6.13 reports the font system xft, and TkDefaultFont is DejaVu Sans 10, the font fc-match sans-serif gives. trlc-gui wasn't installed there as a uv tool, so the README's install commands were not tried under WSLg; they were in the containers above. Plain Linux under X11 was covered by the checks above.
