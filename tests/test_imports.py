"""Smoke test: the installed package imports and knows its version.

The import rules from docs/gui/package-diagrams.md (only the loader imports
trlc, only cli and ui import tkinter) join this file as those modules appear.
"""

from importlib.metadata import version

import trlc_gui


def test_package_imports_with_its_version():
    # lobster-exclude: a smoke test of the package build, not of a requirement
    assert trlc_gui.__version__ == version("trlc-gui")
