+++
id = "supported-platforms-plain-linux"
title = "Pass the test suite on plain Linux"
filed = 2026-12-14
gate = "scripts/check passes on a Linux system that isn't WSL, and its platform line is in the closing note"
depends_on = ["continuous-integration"]
updated = 2026-12-14
closed = 2026-12-21
outcome = "shipped"
shipped_as = "supported-platforms-plain-linux"

[refs]
files = ["requirements/gui.trlc"]
+++

The plain-Linux half of `TRLC_GUI.Supported_Platforms`, split off on 2026-12-14. The test plan verifies the requirement by the full automated suite passing on Linux and under WSL. So far it has only run on WSL2: on this computer, and in a Debian 12 container, which still runs on the WSL kernel.

What it needs: `scripts/check` passing on a Linux system that isn't WSL. The note's `platform:` line, which scripts/check prints and the gate records, then shows a kernel without `microsoft` in its name. A hosted CI on a Linux runner would do this on every merge.

Done when such a run has passed, and its platform line is recorded in the closing note.

**2026-12-21: shipped in supported-platforms-plain-linux.** scripts/check passed on plain Linux on 2026-12-21, under Xvfb: platform: Linux 6.12.121+deb13-amd64, Debian GNU/Linux 13 (trixie), with no WSL in the kernel name. All steps passed: 542 tests under coverage, the responsiveness test on its own (longest gaps 86 and 53 ms), branch coverage 99.70%, and traceability. Getting there took two changes. First, the menu bar is now created with tearoff=False: on this system Tk's default put a tear-off entry at index 0, which failed three UI tests, a portability bug that WSL had hidden. Second, scripts/check runs the responsiveness test outside coverage.py, which had slowed loads about sixfold and left the 100 ms limit borderline (93 to 147 ms). The suite was also run once on the real X display, as an exception: 8 window-size tests failed because the xmonad tiling window manager ignores resize requests, which is the reason scripts/check always uses Xvfb. No hosted CI exists yet, so this was a local run.
