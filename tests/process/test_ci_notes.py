"""Skipping tests a commit can't affect (Skip_Unaffected_Tests): which CI
notes count, as .githooks/ci-notes says, and what .githooks/ci-gate does with
them. A mistake here would be silent, letting an untested commit into master.

Each case builds a small repository in a temporary directory. The gate runs on
a stand-in scripts/check, which answers as the real one does, from the files of
the commit it is run on.
"""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parents[2] / ".githooks"
HELPER = HOOKS / "ci-notes"
GATE = HOOKS / "ci-gate"
NOON = "2026-12-24T12:00:00+01:00"

# The files of the commit say what happens: "key" is its tests key, or there is
# none, and "tests" and "coverage" hold each step's result.
STUB = """#!/bin/sh
echo "$* | CI_FULL=${CI_FULL-unset} CI_FROM_MASTER=${CI_FROM_MASTER-unset}" \\
    >> "$STUB_LOG"
if [ "$1" = --tests-key ]; then
    [ -f key ] || exit 2
    cat key
    exit 0
fi
echo "check: platform: a stand-in"
status=0
# STUB_BROKEN is a machine whose tests fail, whatever the commit.
said() {
    if [ -n "$STUB_BROKEN" ]; then echo fail; return; fi
    cat "$1" 2>/dev/null || echo pass
}
if [ -f key ] && [ "$2 $3" = "--tests-passed-for $(cat key)" ] &&
    [ ! -f no-skip ]; then
    echo "check: tests: taken over"
    echo "check: coverage: taken over"
else
    [ -f quoted ] && cat quoted
    for step in tests coverage; do
        [ "$(said $step)" = none ] && continue
        echo "check: $step: $(said $step)"
        [ "$(said $step)" = fail ] && status=1
    done
fi
if [ -f broken ]; then
    echo "check: requirements: fail"
    status=1
fi
# Its parent is the shell that writes its status down.
[ -f kill-shell ] && kill -9 $PPID
[ -f exit-status ] && status=$(cat exit-status)
exit $status
"""


def environment(**more):
    """Without git's variables, which the merge gate's hooks export, the
    gate's own, and the machine's git configuration."""
    env = {name: value for name, value in os.environ.items()
           if not name.startswith("GIT_")
           and name not in ("CI_FULL", "CI_FROM_MASTER")}
    env.update(GIT_CONFIG_GLOBAL="/dev/null", GIT_CONFIG_NOSYSTEM="1",
               GIT_AUTHOR_NAME="A", GIT_AUTHOR_EMAIL="a@example.invalid",
               GIT_COMMITTER_NAME="A", GIT_COMMITTER_EMAIL="a@example.invalid")
    env.update(more)
    return env


def failing_git(where, command):
    """A PATH on which the given git command fails."""
    where.mkdir()
    (where / "git").write_text(
        "#!/bin/sh\n"
        f'[ "$1" = {command} ] && exit 128\n'
        f'[ "$1" = -C ] && [ "$3" = {command} ] && exit 128\n'
        f'exec "{shutil.which("git")}" "$@"\n')
    (where / "git").chmod(0o755)
    return f"{where}{os.pathsep}{os.environ['PATH']}"


class Repository:
    def __init__(self, where):
        self.where = where
        where.mkdir()
        self.git("init", "--quiet", "--initial-branch=master")
        self.git("commit", "--quiet", "--allow-empty", "-m", "base")

    def git(self, *args, stdin=None):
        return subprocess.run(
            ["git", *args], cwd=self.where, env=environment(), check=True,
            capture_output=True, text=True, input=stdin).stdout.strip()

    def tree(self, commit):
        return self.git("rev-parse", f"{commit}^{{tree}}")

    def note(self, commit):
        return self.git("notes", "--ref=ci", "show", commit).splitlines()

    def annotate(self, commit, *lines):
        self.git("notes", "--ref=ci", "add", "-f", "-F", "-", commit,
                 stdin="".join(f"{line}\n" for line in lines))


@pytest.fixture
def repo(tmp_path):
    return Repository(tmp_path / "repo")


# ci-notes alone.


def commit(repo, subject="a commit"):
    return repo.git("commit-tree", repo.tree("HEAD"), "-m", subject)


def run_note(repo, commit, tests="pass", key="k1", checked=NOON):
    """The lines of the note of a real run."""
    return [f"result: {tests}", f"tree: {repo.tree(commit)}",
            f"tests key: {key}", f"tests: {tests}", "platform: a stand-in",
            f"checked: {checked}"]


def noted(repo, subject="a commit", **run):
    made = commit(repo, subject)
    repo.annotate(made, *run_note(repo, made, **run))
    return made


def ask(repo, *args, **env):
    done = subprocess.run(
        [str(HELPER), *args], cwd=repo.where, env=environment(**env),
        capture_output=True, text=True, timeout=30)
    return done.returncode, done.stdout


def test_the_helper_is_executable():
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    assert os.access(HELPER, os.X_OK)


def test_a_note_for_the_commits_tree_is_shown(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Test_Every_Master_Commit
    made = noted(repo)
    assert ask(repo, "show", made) == (
        0, "".join(f"{line}\n" for line in run_note(repo, made)))


def test_a_commit_without_a_note_has_none(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    assert ask(repo, "show", commit(repo)) == (1, "")


@pytest.mark.parametrize("lines", [
    ["tree: TREE"],
    ["result: pass"],
    ["result: pass", "tree: " + "0" * 40],
    ["result: pass", "tree: TREE and more"],
    ["result: pass", "tree: TREE", "tree: TREE"],
    ["result: pass", "tree: TREE", "result: fail"],
    ["result: unchecked", "tree: TREE"],
    ["written by hand", "result: fail", "tree: TREE"],
], ids=["no-result", "no-tree", "other-tree", "part-of-a-line", "two-trees",
        "two-results", "no-such-result", "result-not-first"])
def test_a_note_that_does_not_count_is_not_shown(repo, lines):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made = commit(repo)
    repo.annotate(made, *(line.replace("TREE", repo.tree(made))
                          for line in lines))
    assert ask(repo, "show", made) == (1, "")


@pytest.mark.parametrize("result", ["pass", "fail"])
def test_the_run_with_the_key_is_found(repo, result):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made = noted(repo, tests=result)
    noted(repo, "another", key="k2")
    assert ask(repo, "run", "k1") == (0, f"{result} {made}\n")


def test_without_any_note_no_run_is_found(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    assert ask(repo, "run", "k1") == (1, "")


@pytest.mark.parametrize("key", ["k", "k11", "k."])
def test_only_the_whole_key_is_found(repo, key):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    noted(repo)
    assert ask(repo, "run", key) == (1, "")


@pytest.mark.parametrize("newer", ["pass", "fail"])
def test_the_newest_run_decides(repo, newer):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    older = "fail" if newer == "pass" else "pass"
    # As text the older time sorts last, since its offset differs.
    noted(repo, "older", tests=older, checked="2026-12-24T13:00:00+02:00")
    made = noted(repo, "newer", tests=newer,
                 checked="2026-12-24T11:30:00+00:00")
    assert ask(repo, "run", "k1") == (0, f"{newer} {made}\n")


@pytest.mark.parametrize("order", [("pass", "fail"), ("fail", "pass")])
def test_on_a_tie_the_failure_decides(repo, order):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made = {result: noted(repo, result, tests=result) for result in order}
    assert ask(repo, "run", "k1") == (0, f"fail {made['fail']}\n")


@pytest.mark.parametrize("change", [
    lambda lines: lines + ["taken from: " + "0" * 40],
    lambda lines: lines + ["tests run on: " + "0" * 40],
    lambda lines: lines + lines,
    lambda lines: lines + ["tests: fail"],
    lambda lines: lines + ["tests key: k2"],
    lambda lines: lines + [f"checked: {NOON}"],
    lambda lines: [x for x in lines if not x.startswith("tests:")],
    lambda lines: [x for x in lines if not x.startswith("checked:")],
    lambda lines: [x for x in lines if not x.startswith("tree:")],
    lambda lines: [x.replace("tests: pass", "tests: pass?") for x in lines],
    lambda lines: [x.replace(NOON, "tomorrow") for x in lines],
    lambda lines: [x.replace("tree: ", "tree: 0") for x in lines],
], ids=["taken-over", "skipped", "joined", "two-results-of-tests",
        "two-keys", "two-times", "no-tests-line", "no-time", "no-tree",
        "no-such-result", "no-such-time", "other-tree"])
def test_a_note_that_tells_of_no_run_of_its_own_counts_for_nothing(
        repo, change):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made = commit(repo)
    repo.annotate(made, *change(run_note(repo, made)))
    assert ask(repo, "run", "k1") == (1, "")


def raw_notes(repo, commit, lines, fanout):
    """A notes ref holding one note, under the path git would give it in a
    large notes tree, or for an object that needn't exist."""
    blob = repo.git("hash-object", "-w", "--stdin",
                    stdin="".join(f"{line}\n" for line in lines))
    name = commit[2:] if fanout else commit
    tree = repo.git("mktree", stdin=f"100644 blob {blob}\t{name}\n")
    if fanout:
        tree = repo.git("mktree", stdin=f"040000 tree {tree}\t{commit[:2]}\n")
    repo.git("update-ref", "refs/notes/ci",
             repo.git("commit-tree", tree, "-m", "notes"))


def test_a_note_in_a_subfolder_of_the_notes_is_found(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made = commit(repo)
    raw_notes(repo, made, run_note(repo, made), fanout=True)
    assert ask(repo, "run", "k1") == (0, f"pass {made}\n")


def test_a_note_on_a_commit_that_is_gone_counts_for_nothing(repo):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    raw_notes(repo, "1" * 40, run_note(repo, "HEAD"), fanout=False)
    assert ask(repo, "run", "k1") == (1, "")


@pytest.mark.parametrize("command", [
    "rev-parse", "grep", "cat-file", "notes"])
def test_a_git_command_that_fails_never_finds_a_pass(repo, tmp_path, command):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made = noted(repo)
    path = failing_git(tmp_path / "stubs", command)
    assert ask(repo, "run", "k1", PATH=path) == (2, "")
    if command in ("rev-parse", "notes"):
        assert ask(repo, "show", made, PATH=path) == (2, "")


@pytest.mark.parametrize("args", [[], ["run"], ["run", ""], ["other", "k1"]])
def test_bad_arguments_find_nothing(repo, args):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    noted(repo)
    assert ask(repo, *args) == (2, "")


# ci-gate, with the stand-in for the check command.


class Gate:
    """A repository whose branches are merged into master through ci-gate."""

    def __init__(self, repo, tmp_path):
        self.repo = repo
        self.tmp = tmp_path
        self.master_files = tmp_path / "from-master"
        (self.master_files / "scripts").mkdir(parents=True)
        check = self.master_files / "scripts" / "check"
        check.write_text(STUB)
        check.chmod(0o755)
        self.log = tmp_path / "stub-log"
        self.branches = 0

    def branch(self, *commits):
        """A branch off master with one commit for each dict of files, where
        None removes a file. Returns the commits."""
        self.branches += 1
        self.repo.git("switch", "--quiet", "-c", f"b{self.branches}", "master")
        made = []
        for number, files in enumerate(commits):
            for name, content in files.items():
                if content is None:
                    (self.repo.where / name).unlink()
                else:
                    (self.repo.where / name).write_text(f"{content}\n")
            self.repo.git("add", "--all")
            self.repo.git("commit", "--quiet", "--allow-empty",
                          "-m", f"commit {self.branches}.{number}")
            made.append(self.repo.git("rev-parse", "HEAD"))
        self.repo.git("switch", "--quiet", "master")
        return made

    def start(self):
        self.repo.git("merge", "--quiet", "--no-ff", "--no-commit",
                      f"b{self.branches}")

    def run(self, hooked=True, **env):
        """Runs the gate on the merge in progress; what it printed is in the
        result, and the stand-in's calls are in self.calls."""
        self.log.write_text("")
        if hooked:
            env["CI_FROM_MASTER"] = str(self.master_files)
        done = subprocess.run(
            [str(GATE)], cwd=self.repo.where, capture_output=True, text=True,
            timeout=60, env=environment(
                STUB_LOG=str(self.log), TMPDIR=str(self.tmp), **env))
        self.calls = [line.split(" | ")[0]
                      for line in self.log.read_text().splitlines()]
        return done

    def finish(self):
        """Makes the merge commit and notes it, as git and its post hook do."""
        self.repo.git("commit", "--quiet", "--no-edit")
        subprocess.run(
            [str(HOOKS / "ci-note-merge")], cwd=self.repo.where,
            env=environment(), check=True, capture_output=True)
        return self.repo.git("rev-parse", "HEAD")

    def merge(self, *commits, **env):
        made = self.branch(*commits)
        self.start()
        done = self.run(**env)
        assert done.returncode == 0, done.stdout + done.stderr
        return made

    def recorded(self, commit):
        return [line for line in self.repo.note(commit)
                if line.startswith(("tests:", "tests run on:"))]


@pytest.fixture
def gate(repo, tmp_path):
    return Gate(repo, tmp_path)


def test_a_first_run_records_the_key_and_the_tests(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Test_Every_Master_Commit
    made, = gate.branch({"key": "k1"})
    gate.start()
    done = gate.run()
    assert done.returncode == 0
    assert gate.calls == ["--tests-key", "--gate"]
    assert "Tests run: no passed run has this tests key." in done.stdout
    assert "CI_FULL" not in done.stdout
    master = gate.repo.git("rev-parse", "--short", "master")
    note = gate.repo.note(made)
    assert note[:-1] == [
        "result: pass", f"tree: {gate.repo.tree(made)}", "tests key: k1",
        "tests: pass", "platform: a stand-in",
        f"check command: master's, at {master}"]
    assert note[-1].startswith("checked: ")


def test_the_gates_variables_are_hidden_from_the_check_command(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    gate.merge({"key": "k1"}, CI_FULL="1")
    lines = gate.log.read_text().splitlines()
    assert len(lines) == 2
    assert all(line.endswith("| CI_FULL=unset CI_FROM_MASTER=unset")
               for line in lines)


def test_a_chain_of_commits_names_the_one_that_was_tested(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made = gate.branch({"key": "k1"}, {"a": "1"}, {"a": "2"})
    gate.start()
    done = gate.run()
    assert done.returncode == 0
    assert gate.calls == [
        "--tests-key", "--gate",
        "--tests-key", "--gate --tests-passed-for k1",
        "--tests-key", "--gate --tests-passed-for k1"]
    assert [gate.recorded(commit) for commit in made] == [
        ["tests: pass"], [f"tests run on: {made[0]}"],
        [f"tests run on: {made[0]}"]]
    short = gate.repo.git("rev-parse", "--short", made[0])
    assert f"Tests skipped: they passed on {short} commit 1.0" in done.stdout
    assert (f"commit 1.2: pass, tests not run: taken over from {short}\n"
            in done.stdout)


def test_another_key_runs_the_tests(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    gate.merge({"key": "k1"}, {"key": "k2"})
    assert gate.calls == ["--tests-key", "--gate"] * 2


@pytest.mark.parametrize("files, lines", [
    ({"tests": "fail"}, ["tests: fail"]),
    ({"coverage": "fail"}, ["tests: fail"]),
    ({"tests": "none"}, []),
    ({"coverage": "none"}, []),
    ({"broken": "yes"}, ["tests: pass"]),
    ({"tests": "fail",
      "quoted": "check: tests: pass\ncheck: coverage: pass"},
     ["tests: fail"]),
], ids=["tests", "coverage", "no-tests", "no-coverage", "another-step",
        "quoted-results"])
def test_the_note_says_what_the_tests_did(gate, files, lines):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made, = gate.branch({"key": "k1", **files})
    gate.start()
    gate.run()
    assert gate.recorded(made) == lines


def test_a_failure_of_the_tests_is_not_taken_over(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # As a coverage failure followed by a reworded commit.
    gate.branch({"key": "k1", "coverage": "fail"})
    gate.start()
    assert gate.run().returncode == 1
    gate.repo.git("merge", "--abort")
    made, = gate.branch({"key": "k1"})
    gate.start()
    done = gate.run()
    assert gate.calls == ["--tests-key", "--gate"]
    assert "the newest run with this tests key failed" in done.stdout
    assert gate.recorded(made) == ["tests: pass"]


def test_a_newer_failure_outweighs_an_older_pass(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    gate.merge({"key": "k1"})
    gate.finish()
    failed = commit(gate.repo, "failed since")
    gate.repo.annotate(failed, *run_note(
        gate.repo, failed, tests="fail", checked="2999-01-01T00:00:00+00:00"))
    gate.merge({"a": "1"})
    assert gate.calls == ["--tests-key", "--gate"]


def test_an_old_failed_note_is_still_a_failure(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Test_Every_Master_Commit
    gate.branch({"key": "k1", "tests": "fail"})
    gate.start()
    assert gate.run().returncode == 1
    done = gate.run()
    assert done.returncode == 1
    assert gate.calls == []
    assert "Already checked" in done.stdout


@pytest.mark.parametrize("line", ["taken from: ", "tests run on: "])
def test_a_copied_result_is_not_a_run(gate, line):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    other = commit(gate.repo, "copied")
    gate.repo.annotate(other, *run_note(gate.repo, other), line + other)
    gate.merge({"key": "k1"})
    assert gate.calls == ["--tests-key", "--gate"]


@pytest.mark.parametrize("tree", [None, "0" * 40], ids=["none", "other"])
def test_a_note_not_made_for_the_commits_tree_is_run_again(gate, tree):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Test_Every_Master_Commit
    made, = gate.branch({"key": "k1"})
    master = gate.repo.git("rev-parse", "--short", "master")
    gate.repo.annotate(
        made, "result: pass", *([f"tree: {tree}"] if tree else []),
        "tests key: k1", "tests: pass",
        f"check command: master's, at {master}", f"checked: {NOON}")
    gate.start()
    assert gate.run().returncode == 0
    assert gate.calls == ["--tests-key", "--gate"]
    assert f"tree: {gate.repo.tree(made)}" in gate.repo.note(made)


def test_without_a_key_the_tests_run(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    gate.merge({"key": "k1"})
    gate.finish()
    made, = gate.merge({"key": None})
    assert gate.calls == ["--tests-key", "--gate"]
    assert not any(line.startswith("tests key:")
                   for line in gate.repo.note(made))


def test_without_masters_hooks_no_option_is_given(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    gate.merge({"key": "k1"})
    gate.finish()
    # Its own scripts/check: the gate copies none in.
    scripts = gate.repo.where / "scripts"
    scripts.mkdir()
    shutil.copy(gate.master_files / "scripts" / "check", scripts / "check")
    made, = gate.branch({"a": "1"})
    gate.start()
    done = gate.run(hooked=False)
    assert done.returncode == 0, done.stdout + done.stderr
    # Without its line in the notes, the merge result is run as well.
    assert gate.calls == ["", ""]
    assert not any(line.startswith("tests key:")
                   for line in gate.repo.note(made))


def test_when_git_cannot_search_the_notes_the_tests_run(gate, tmp_path):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    gate.merge({"key": "k1"})
    gate.finish()
    gate.branch({"a": "1"})
    gate.start()
    done = gate.run(PATH=failing_git(tmp_path / "stubs", "grep"))
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls == ["--tests-key", "--gate"]
    assert "the CI notes couldn't be searched" in done.stdout


def test_a_full_run_ignores_the_notes(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made = gate.branch({"key": "k1"}, {"a": "1"})
    gate.start()
    assert gate.run().returncode == 0
    done = gate.run(CI_FULL="1")
    assert done.returncode == 0
    assert gate.calls == ["--tests-key", "--gate"] * 2
    assert done.stdout.count("CI_FULL is set") == 1
    assert "Already checked" not in done.stdout
    assert gate.recorded(made[1]) == ["tests: pass"]
    # The merge result still takes over the note of the head just run.
    assert "No CI run of the merge result" in done.stdout
    head = gate.finish()
    assert f"taken from: {made[1]}" in gate.repo.note(head)


def test_an_empty_ci_full_is_off(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    gate.branch({"key": "k1"})
    gate.start()
    gate.run()
    done = gate.run(CI_FULL="")
    assert gate.calls == []
    assert "CI_FULL" not in done.stdout


@pytest.mark.parametrize("same_key", [True, False])
def test_a_merge_result_of_its_own_is_checked_as_a_commit_is(gate, same_key):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Merge_Gate
    made, = gate.branch({"key": "k1"})
    gate.start()
    (gate.repo.where / ("a" if same_key else "key")).write_text("k2\n")
    gate.repo.git("add", "--all")
    done = gate.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls[2:] == [
        "--tests-key",
        "--gate --tests-passed-for k1" if same_key else "--gate"]
    head = gate.finish()
    assert f"tree: {gate.repo.tree(head)}" in gate.repo.note(head)
    assert gate.recorded(head) == [
        f"tests run on: {made}" if same_key else "tests: pass"]


def test_tests_that_ran_after_all_are_recorded_as_run(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # The check command runs them if the key it works out is another.
    made = gate.merge({"key": "k1"}, {"no-skip": "yes"})
    assert gate.calls[-1] == "--gate --tests-passed-for k1"
    assert gate.recorded(made[1]) == ["tests: pass"]


@pytest.mark.parametrize("status", ["2", "130", "137"])
def test_a_check_that_cannot_run_or_is_killed_records_nothing(gate, status):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Test_Every_Master_Commit
    made, = gate.branch({"key": "k1", "exit-status": status})
    gate.start()
    done = gate.run()
    assert done.returncode == 1
    assert f"(exit status {status}, see above)" in done.stderr
    assert gate.repo.git("notes", "--ref=ci", "list") == ""


def test_a_check_whose_shell_is_killed_is_not_the_last_commits_pass(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Merge_Gate
    # The shell that writes the check's exit status down is killed with it.
    first, second = gate.branch({"key": "k1"},
                                {"key": "k2", "kill-shell": "yes"})
    gate.start()
    done = gate.run()
    assert done.returncode == 1, done.stdout + done.stderr
    assert "(exit status none, see above)" in done.stderr
    assert gate.recorded(first) == ["tests: pass"]
    assert second not in gate.repo.git("notes", "--ref=ci", "list")


def test_a_killed_check_leaves_an_earlier_note_as_it_was(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made, = gate.branch({"key": "k1", "exit-status": "137"})
    # From an older master, so the commit is checked again.
    earlier = run_note(gate.repo, made, tests="fail")
    gate.repo.annotate(made, *earlier)
    gate.start()
    assert gate.run().returncode == 1
    assert gate.calls == ["--tests-key", "--gate"]
    assert gate.repo.note(made) == earlier


def test_a_commit_that_finds_its_own_run_keeps_the_record(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    made, = gate.branch({"key": "k1"})
    # No check command of this master's, so the commit is checked again.
    gate.repo.annotate(made, *run_note(gate.repo, made))
    gate.start()
    done = gate.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert gate.calls == ["--tests-key", "--gate --tests-passed-for k1"]
    assert gate.recorded(made) == ["tests: pass"]
    assert f"checked: {NOON}" in gate.repo.note(made)


def test_a_failure_that_was_not_the_commits_fault_can_be_run_again(gate):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Merge_Gate
    made, = gate.branch({"key": "k1"})
    gate.start()
    done = gate.run(STUB_BROKEN="1")
    assert done.returncode == 1
    assert "CI_FULL=1 git commit" in done.stderr
    assert gate.repo.note(made)[0] == "result: fail"
    # As the developer does it, with the merge still in progress.
    hook = gate.repo.where / ".git" / "hooks" / "prepare-commit-msg"
    hook.parent.mkdir(exist_ok=True)
    hook.write_text(f"#!/bin/sh\nexec '{GATE}'\n")
    hook.chmod(0o755)
    subprocess.run(
        ["git", "commit", "--quiet", "--no-edit"], cwd=gate.repo.where,
        check=True, capture_output=True, timeout=60, env=environment(
            CI_FULL="1", CI_FROM_MASTER=str(gate.master_files),
            STUB_LOG=str(gate.log), TMPDIR=str(gate.tmp)))
    assert gate.repo.note(made)[0] == "result: pass"
    assert gate.repo.git("rev-parse", "HEAD^2") == made


def test_the_merge_result_runs_if_the_heads_note_does_not_count(
        gate, tmp_path):
    # lobster-trace: TRLC_GUI_Process.Skip_Unaffected_Tests
    # lobster-trace: TRLC_GUI_Process.Merge_Gate
    made, = gate.branch({"key": "k1"})
    master = gate.repo.git("rev-parse", "--short", "master")
    gate.repo.annotate(
        made, "result: pass", "tree: " + "0" * 40,
        f"check command: master's, at {master}")
    # The gate would replace such a note, so its writing is swallowed here.
    stubs = tmp_path / "stubs"
    stubs.mkdir()
    (stubs / "git").write_text(
        "#!/bin/sh\n"
        '[ "$3 $5" = "notes add" ] && exit 0\n'
        f'exec "{shutil.which("git")}" "$@"\n')
    (stubs / "git").chmod(0o755)
    gate.start()
    done = gate.run(PATH=f"{stubs}{os.pathsep}{os.environ['PATH']}")
    assert done.returncode == 0, done.stdout + done.stderr
    assert "CI run of the merge result" in done.stdout
    assert "No CI run of the merge result" not in done.stdout
