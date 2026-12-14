+++
id = "supported-platforms"
title = "Implement and test Supported_Platforms"
filed = 2026-12-14
depends_on = ["continuous-integration"]
gate = "a test tagged `# lobster-trace: TRLC_GUI.Supported_Platforms` passes in CI; the review part is recorded in the closing note"
milestone = ["minimal"]
closed = 2026-12-14
outcome = "shipped"
shipped_as = "branch supported-platforms"
reason = "changed"
continued_in = "supported-platforms-plain-linux"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Supported_Platforms` (Must):

> The application shall run on Linux, including Linux under WSL on Windows.

Why: These are the platforms in use. Native Windows and macOS are not supported until a requirement adds them, so tests and paths only need to cover Linux.

Not implemented yet. Verification method from the test plan, section 5: Test, Inspection. Level: All automated tests run on Linux and under WSL.

This item covers WSL. The run on plain Linux was split off to supported-platforms-plain-linux on 2026-12-14, since this computer only has WSL2.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Supported_Platforms` passes in CI; the review part is recorded in the closing note.

**2026-12-14: shipped in branch supported-platforms, changed from the plan; the rest continues in `supported-platforms-plain-linux`.** pyproject.toml declares Operating System :: POSIX :: Linux as the only OS classifier. tests/test_platform.py, both tagged # lobster-trace: TRLC_GUI.Supported_Platforms, checks that the suite runs on Linux and that the package declares Linux only; the classifier test was seen to fail with OS Independent. scripts/check prints a platform line (kernel, distribution, WSL or not), and .githooks/ci-gate copies it into each CI note, so the notes show which platform each result came from. Review on 2026-12-14: the full suite passed under WSL2 (Linux 6.6.87.2-microsoft-standard-WSL2, Debian GNU/Linux 12 (bookworm), WSL), and again in a clean debian:12 container with no display, so under xvfb-run, the first run of that path. Changed: the container still runs on the WSL kernel, so a run on plain Linux wasn't possible here; the user chose to split it off to supported-platforms-plain-linux in Later.
