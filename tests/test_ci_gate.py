"""The merge gate and the check command together (Skip_Unaffected_Tests): a
wrong skip would land a broken commit on master.

The gate, ci-notes and ci-note-merge are the real ones, and so is
scripts/check, HEAD's from git, as in test_check_script.py and for the same
reason. Only the tools outside it are stand-ins. The stand-in for the tests
runs the scripts in the small repository's tests/, which read its files, so a
skip that shouldn't happen shows as a broken commit that is let through.
"""

import os

import pytest
from test_check_script import committed, executable, stub_python
from test_ci_notes import Gate, Repository

# It notes in the log which commit's tests it ran. STAND_BROKEN is a machine
# whose tests fail, whatever the commit, and STAND_UV another version of uv.
UV = """case "$*" in
    --version) echo "uv ${STAND_UV:-1}" ;;
    "run --locked trlc requirements") grep -qx good requirements/r ;;
    "run --locked coverage run -m pytest tests "*)
        git log -1 --format=%s >> "$STUB_LOG"
        [ -z "$STAND_BROKEN" ] || exit 1
        for test in tests/*; do sh "$test" || exit 1; done ;;
    "run --locked coverage report") ! grep -qx uncovered src/app ;;
esac
"""

# A test that reads a listed path, and the list without that path.
READS_DOCS = {"tests/docs": "grep -qx good docs/f"}
UNLISTED = committed("scripts/unread-paths").replace("docs/\n", "").strip()


class Real(Gate):
    """Gate, with the real check command on a stand-in machine. Its calls are
    the subjects of the commits whose tests ran."""

    def __init__(self, repo, tmp_path):
        super().__init__(repo, tmp_path)
        (self.master_files / "scripts" / "check").write_text(
            committed("scripts/check"))
        stubs = tmp_path / "bin"
        stub_python(stubs / "python3", "3.13.5")
        executable(stubs / "uv", UV)
        executable(stubs / "xvfb-run", '[ "$1" != -a ] || shift\nexec "$@"\n')
        executable(stubs / "roadmap", 'echo "roadmap 1"\n')
        executable(stubs / "fc-match", "")
        self.path = f"{stubs}{os.pathsep}{os.environ['PATH']}"
        files = {
            ".python-version": f"{stubs / 'python3'}\n",
            # The commits' own check command fails: only master's may run.
            "scripts/check": "#!/bin/sh\nexit 1\n",
            "scripts/unread-paths": committed("scripts/unread-paths"),
            "roadmap/roadmap.toml": 'version = "1"\n',
            "requirements/r": "good\n", "docs/f": "good\n",
            "src/app": "ok\n", "tests/app": "grep -qx ok src/app\n"}
        for name, content in files.items():
            (repo.where / name).parent.mkdir(exist_ok=True)
            (repo.where / name).write_text(content)
        (repo.where / "scripts" / "check").chmod(0o755)
        repo.git("add", "--all")
        repo.git("commit", "--quiet", "-m", "files")

    def run(self, hooked=True, **env):
        return super().run(hooked, PATH=self.path, **env)

    def attempt(self, *commits, **env):
        """Merges a branch with these commits, as far as the gate lets it."""
        made = self.branch(*commits)
        self.start()
        return made, self.run(**env)

    def refused(self, done):
        assert done.returncode == 1, done.stdout + done.stderr
        self.repo.git("merge", "--abort")


@pytest.fixture
def gate(tmp_path):
    return Real(Repository(tmp_path / "repo"), tmp_path)


def test_a_path_taken_off_the_list_is_in_the_key(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made, done = gate.attempt(
        {"scripts/unread-paths": UNLISTED, **READS_DOCS}, {"docs/f": "bad"})
    gate.refused(done)
    assert gate.recorded(made[0]) == ["tests: pass"]
    assert gate.recorded(made[1]) == ["tests: fail"]


def test_a_test_that_reads_a_listed_path_fails_at_once(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made, done = gate.attempt(READS_DOCS, {"docs/f": "bad"})
    assert "were moved aside" in done.stdout
    gate.refused(done)
    assert gate.recorded(made[0]) == ["tests: fail"]


def test_a_chain_of_commits_names_the_one_tested_up_to_the_merge(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Test_Every_Master_Commit
    made, done = gate.attempt(
        {"src/app": "ok\nmore"}, {"docs/f": "1"}, {"docs/f": "2"})
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls == ["commit 1.0"]
    head = gate.finish()
    skipped = [f"tests run on: {made[0]}"]
    assert [gate.recorded(commit) for commit in [*made, head]] == [
        ["tests: pass"], skipped, skipped, skipped]
    # Each was checked with master's script, not only the first.
    master = gate.repo.git("rev-parse", "--short", f"{head}^1")
    for commit in made:
        assert (f"check command: master's, at {master}"
                in gate.repo.note(commit))


def test_a_newer_failed_run_outweighs_an_older_pass(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    assert gate.attempt({"src/app": "ok\nmore"})[1].returncode == 0
    gate.finish()
    _, done = gate.attempt({"docs/f": "1"}, CI_FULL="1", STAND_BROKEN="1")
    gate.refused(done)
    _, done = gate.attempt({"docs/f": "2"}, STAND_BROKEN="1")
    assert gate.calls == ["commit 3.0"]
    gate.refused(done)


def test_a_failed_coverage_is_not_skipped_after_a_reword(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    _, done = gate.attempt({"src/app": "ok\nuncovered"})
    gate.refused(done)
    gate.repo.git("switch", "--quiet", "b1")
    gate.repo.git("commit", "--quiet", "--amend", "-m", "reworded")
    gate.repo.git("switch", "--quiet", "master")
    gate.start()
    done = gate.run()
    assert gate.calls == ["reworded"]
    gate.refused(done)


def test_a_full_run_skips_nothing(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    _, done = gate.attempt({"src/app": "ok\nmore"}, {"docs/f": "1"},
                           CI_FULL="1")
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls == ["commit 1.0", "commit 1.1"]


def test_the_other_checks_still_run_when_the_tests_are_skipped(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made, done = gate.attempt(
        {"src/app": "ok\nmore"}, {"requirements/r": "bad"})
    assert gate.calls == ["commit 1.0"]
    gate.refused(done)
    assert "failed: requirements" in gate.repo.note(made[1])
    assert gate.recorded(made[1]) == [f"tests run on: {made[0]}"]


def test_another_platform_runs_the_tests_again(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    assert gate.attempt({"src/app": "ok\nmore"})[1].returncode == 0
    gate.finish()
    _, done = gate.attempt({"docs/f": "1"}, STAND_UV="2")
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls == ["commit 2.0"]
