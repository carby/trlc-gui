+++
id = "minimal-dependencies"
title = "Implement and test Minimal_Dependencies"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Minimal_Dependencies` passes in CI; the static check from the test plan passes in CI"
milestone = ["minimal"]
depends_on = ["python-project"]
closed = 2026-12-14
outcome = "shipped"
shipped_as = "branch minimal-dependencies"
reason = "as-planned"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Minimal_Dependencies` (Must):

> The application shall have no runtime dependencies other than the Python standard library, the trlc package and the packages trlc requires.

Why: Keeps installation fast and small, and leaves fewer things that can break or need updating.

Not implemented yet. Verification method from the test plan, section 5: Test, Analysis. Level: Static: the wheel's `Requires-Dist` is only `trlc`.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Minimal_Dependencies` passes in CI; the static check from the test plan passes in CI.

**2026-12-14: shipped in branch minimal-dependencies, as planned.** tests/test_dependencies.py, both tagged # lobster-trace: TRLC_GUI.Minimal_Dependencies: test_package_declares_only_trlc checks the installed metadata's Requires-Dist is only trlc (uv_build writes the wheel's metadata from the same pyproject.toml, so no wheel is built in the test); test_code_imports_only_stdlib_and_trlc parses every module in src/trlc_gui and allows only the standard library, trlc_gui and the distributions trlc requires, found by walking Requires-Dist. Seen to fail on 2026-12-14 for an import of yaml (installed, but only as a LOBSTER dev dependency) and for pyyaml added as a dependency with uv add; imports of pyvcg, trlc.errors and tkinter pass.
