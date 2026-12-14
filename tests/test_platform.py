"""Supported_Platforms: Linux, WSL included.

The suite's results count as evidence for the supported platforms only when
it runs on one of them; scripts/check records which one in each CI note.
"""

import sys
from importlib.metadata import metadata


def test_suite_runs_on_linux():
    # lobster-trace: TRLC_GUI.Supported_Platforms
    assert sys.platform == "linux"


def test_package_declares_linux_only():
    # lobster-trace: TRLC_GUI.Supported_Platforms
    systems = [c for c in metadata("trlc-gui").get_all("Classifier") or []
               if c.startswith("Operating System ::")]
    assert systems == ["Operating System :: POSIX :: Linux"]
