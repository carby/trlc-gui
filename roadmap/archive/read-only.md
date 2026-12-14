+++
id = "read-only"
title = "Implement and test Read_Only"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Read_Only` passes in CI; the static check from the test plan passes in CI"
milestone = ["minimal"]
depends_on = ["python-project"]
closed = 2026-12-14
outcome = "shipped"
shipped_as = "branch read-only"
reason = "as-planned"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Read_Only` (Must):

> The application shall never modify any file in the project directory.

Not implemented yet. Verification method from the test plan, section 5: Test, Analysis. Level: Non-functional, static (no write-mode `open`).

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Read_Only` passes in CI; the static check from the test plan passes in CI.

**2026-12-14: shipped in branch read-only, as planned.** tests/test_read_only.py, all tagged # lobster-trace: TRLC_GUI.Read_Only. Static: test_code_never_writes_files parses src/trlc_gui and refuses open() and io.open/Path.open in a writing mode or a non-literal one, the os and shutil calls that write, move, delete or create, and the Path methods that do; Path.replace is the one gap, since str.replace can't be told apart, and a project checksum still catches it. test_static_check_recognises_writes pins down what is refused and allowed. Behaviour: the project fixture in tests/conftest.py copies a project from tests/projects/ (minimal added) and fails the test if any file's content, size, mode or mtime, or any entry, changed; two self-tests show it catches each kind of change and fails a test that writes. There is no loader yet, so no application code runs against a project; the integration tests that come with discover-files and use-trlc-api get this check by using the fixture. Seen on 2026-12-14: an open(path, "w") and a .unlink() added to the package both failed the static test.
