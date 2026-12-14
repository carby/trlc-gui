+++
id = "unreadable-files"
title = "Implement and test Unreadable_Files"
filed = 2026-12-14
gate = "a test tagged `# lobster-trace: TRLC_GUI.Unreadable_Files` passes in CI"
milestone = ["minimal"]
depends_on = ["discover-files"]
closed = 2026-12-14
outcome = "shipped"
shipped_as = "branch unreadable-files"
reason = "as-planned"

[refs]
files = ["requirements/gui.trlc"]
+++

Implement and verify `TRLC_GUI.Unreadable_Files` (Must):

> If the project directory, a subdirectory or a file in it cannot be read, the application shall report an error diagnostic naming the path, and shall still load every file it can read.

Why: A missing directory, a permission problem or a file deleted during a load must not stop the load or crash the application.

Not implemented yet. Verification method from the test plan, section 5: Test. Level: Unit, integration.

Done when the implementation is merged and a test tagged `# lobster-trace: TRLC_GUI.Unreadable_Files` passes in CI.

**2026-12-14: shipped in branch unreadable-files, as planned.** ProjectLoader.load() in src/trlc_gui/model/loader.py turns each read failure into an ERROR diagnostic, file = the path, no line, message "cannot read PATH: reason", and loads the rest: the project directory missing, a file, or unreadable (OSError from discover_files: empty project, empty stamps); an unreadable subdirectory (discover_files' on_error); a file trlc can't open (OSError from register_file, since trlc's lexer opens it outside any try); and a file that vanished after discovery (trlc's assert that the file exists, caught only when the file really is gone, so trlc's other asserts are left to contain-trlc-failures). tests/model/test_unreadable.py, all tagged # lobster-trace: TRLC_GUI.Unreadable_Files, follows the test plan's fault table: chmod 000 for the unreadable root, subdirectory and file, and a patched register_file that deletes the file first; the chmod tests are skipped as root, as the test plan says, and ran here as uid 1000. The layout project's doc.trlc.md is now a bare '# Layout' heading (trlc rejected the old text) and its .trlc files hold one record each. Seen on 2026-12-14: removing each of the four guards in turn failed the matching tests.
