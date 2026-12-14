+++
id = "supported-platforms-plain-linux"
title = "Pass the test suite on plain Linux"
bucket = "later"
rank = 1
filed = 2026-12-14
gate = "scripts/check passes on a Linux system that isn't WSL, and its platform line is in the closing note"
depends_on = ["continuous-integration"]
updated = 2026-12-14
blocked_on = "a plain Linux machine, or a hosted CI, to run the suite on"

[refs]
files = ["requirements/gui.trlc"]
+++

The plain-Linux half of `TRLC_GUI.Supported_Platforms`, split off on 2026-12-14. The test plan verifies the requirement by the full automated suite passing on Linux and under WSL. So far it has only run on WSL2: on this computer, and in a Debian 12 container, which still runs on the WSL kernel.

What it needs: `scripts/check` passing on a Linux system that isn't WSL. The note's `platform:` line, which scripts/check prints and the gate records, then shows a kernel without `microsoft` in its name. A hosted CI on a Linux runner would do this on every merge.

Done when such a run has passed, and its platform line is recorded in the closing note.
