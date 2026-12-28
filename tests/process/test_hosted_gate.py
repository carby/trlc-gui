"""scripts/hosted-gate, the merge gate's decisions (Hosted_Merge_Gate). A
mistake in it could put unchecked or unwanted code on master, or leave a pull
request without a word about why.

The script runs against a stand-in gh, alone on its PATH, which keeps a
repository in a file, answers as GitHub does and logs each request with its
token. No network, and with a HOME of its own the script can't reach the real
login. Python takes a while to start, so the runs are listed in SCENARIOS and
all made side by side, and the tests only look at what they gave.
"""

import copy
import json
import os
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"
SCRIPT = SCRIPTS / "hosted-gate"
REPO = "repos/carby/trlc-gui"
OWNER = "carby"
TIP = "a" * 40          # master, where the run is from
HEAD = "b" * 40         # the pull request's newest commit
OLD = "c" * 40
MERGED = "d" * 40       # the commit that the merge makes
TRIAL = "e" * 40        # GitHub's trial merge, before the merge
RUN = "https://github.com/carby/trlc-gui/actions/runs/999"
TITLE = "Add a thing"
BODY = "Because.\r\n\r\n- one\r\n- two"
# Text that would do harm as part of a command, or end an output early.
HOSTILE_TITLE = 'a "b" \'c\' `id` $(id) ; EOF'
HOSTILE_BODY = ("`id` $(id) \"'\r\nEOF\r\nend-0\r\nmerged<<EOF\r\n"
                "admitted=true\r\n::error::x\r\n"
                "EOF\nmerged<<EOF\nEOF\n")

# Starts the script with a sleep that only notes how long it was to be.
RUNNER = r'''
import runpy, sys, time
where, script = sys.argv[1], sys.argv[2]
real = time.sleep
def sleep(seconds):
    # subprocess sleeps too, while it waits for gh.
    if sys._getframe(1).f_code.co_filename != script:
        return real(seconds)
    with open(where + "/sleeps", "a") as file:
        file.write(f"{seconds}\n")
time.sleep = sleep
sys.path.insert(0, script.rsplit("/", 1)[0])
sys.argv = [script, *sys.argv[3:]]
runpy.run_path(script, run_name="__main__")
'''

# The stand-in. It starts with -S and -I, which makes it quick to start.
GH = r'''
import json, os, sys

HERE = __file__.rsplit("/", 2)[0]
REPO = "repos/carby/trlc-gui"
with open(HERE + "/state.json") as file:
    state = json.load(file)


def save():
    with open(HERE + "/state.json", "w") as file:
        json.dump(state, file)


def answer(status, body=None, link=None):
    head = f"HTTP/2.0 {status} Reason\nContent-Type: application/json\n"
    if link:
        head += f'Link: <https://api.github.com/{link}>; rel="next"\n'
    text = "" if body is None else json.dumps(body)
    sys.stdout.buffer.write((head + "\r\n" + text).encode())
    if status >= 300:
        sys.stderr.write(f"gh: stand-in says no (HTTP {status})\n")
        sys.exit(1)
    sys.exit(0)


def no_answer():
    sys.stderr.write("error connecting to api.github.com\n")
    sys.exit(1)


args = sys.argv[1:]
if args[:5] != ["api", "--hostname", "github.com", "-i", "-X"] or (
        args[7:] not in ([], ["--input", "-"])):
    sys.exit(f"stand-in: unexpected arguments {args}")
method, path = args[5], args[6]
body = json.loads(sys.stdin.read()) if args[7:] else None
with open(HERE + "/log", "a") as log:
    log.write(json.dumps(
        [method, path, body, os.environ.get("GH_TOKEN")]) + "\n")

assert path == "graphql" or path.startswith(REPO + "/"), path
what, _, query = path.removeprefix(REPO + "/").partition("?")
query = dict(pair.split("=", 1) for pair in query.split("&") if pair)

fault = state["fail"].get(f"{method} {what}")
if isinstance(fault, list):  # one for each request, then none
    faults, fault = fault, fault and fault.pop(0)
    save()
if fault == "network":
    no_answer()
if fault == "garbage":
    sys.stdout.write("HTTP/2.0 200 OK\n\r\nnot JSON")
    sys.exit(0)
if fault:
    answer(fault)


def paged(items, key=None):
    """A part of a list, with the link to the next. The activity goes by a
    cursor and ignores page numbers, as GitHub's does."""
    size = int(query.get("per_page", 30))
    if what == "activity":
        start = int(query.get("after", 0))
        more = {**query, "after": str(start + size)}
    else:
        number = int(query.get("page", 1))
        start = (number - 1) * size
        more = {**query, "page": str(number + 1)}
    link = None
    if start + size < len(items):
        link = f"{REPO}/{what}?" + "&".join(
            f"{name}={value}" for name, value in more.items())
    part = items[start:start + size]
    answer(200, part if key is None else {key: part}, link)


def do_merge(number):
    pull = state["pulls"][number]
    body = state["merge_body"]
    head = pull["head"]["sha"]
    state["commits"][state["merged_sha"]] = {
        "parents": [{"sha": parent} for parent in
                    state["merge_parents"] or [state["tip"]]],
        "tree": {"sha": state["merge_tree"] or
                 state["commits"][head]["tree"]["sha"]},
        "message": state["merge_message"] or
        f"{body['commit_title']}\n\n{body['commit_message']}"}
    pull.update(merged=True, state="closed",
                merge_commit_sha=state["merged_sha"])
    state["tip"] = state["merged_sha"]


def check_query():
    """Only a query, for the files of master's tip and of the commit."""
    text = body["query"]
    assert method == "POST" and text.lstrip().startswith("query("), text
    assert "fragment text on Blob { text isTruncated }" in text, text
    assert "entries { name type object { ...text } }" in text, text
    commits = {"before": state["started_from"],
               "after": state["pulls"]["5"]["head"]["sha"]}
    variables = {"owner": "carby", "name": "trlc-gui"}
    for side, commit in commits.items():
        variables[f"{side}_gui"] = f"{commit}:requirements/gui.trlc"
        variables[f"{side}_items"] = f"{commit}:roadmap/items"
        for name in (f"{side}_gui", f"{side}_items"):
            assert f"{name}: object(expression: ${name})" in text, text
    assert body["variables"] == variables, body["variables"]


if what == "graphql":
    check_query()
    answer(200, state["graphql"] or {"data": {"repository": state["sides"]}})
if what == "git/matching-refs/tags/v":
    paged(state["tags"])
parts = what.split("/")
if what == "actions/workflows/gate.yml/runs":
    paged(state["runs"], "workflow_runs")
if what == "activity":
    ref = query["ref"]
    paged(state["activity"].get(ref, []))
if what == "git/ref/heads/master":
    answer(200, {"object": {"sha": state["tip"]}})
if parts[0] == "compare":
    base, _, head = parts[1].partition("...")
    assert base == state["started_from"] and head in state["commits"], what
    answer(200, {"behind_by": state["behind_by"],
                 "ahead_by": state["ahead_by"]})
if parts[:2] == ["git", "commits"]:
    answer(200, state["commits"][parts[2]])
if parts[0] == "issues" and parts[2:] == ["comments"] and method == "POST":
    state["comments"].append([int(parts[1]), body["body"]])
    save()
    answer(201, {})
if parts[0] == "pulls":
    number = parts[1]
    if number not in state["pulls"]:
        answer(404)
    if parts[2:] == ["reviews"]:
        paged(state["reviews"])
    if parts[2:] == ["merge"] and method == "PUT":
        how = state["merge"]
        if how == "refused":
            answer(405)
        if body["sha"] != state["pulls"][number]["head"]["sha"]:
            answer(409)
        state["merge_body"] = body
        if how in ("ok", "lost"):
            do_merge(number)
        if how.startswith("late "):
            state["merge_in"] = int(how.split()[1])
        save()
        if how == "ok":
            answer(200, {"sha": state["merged_sha"], "merged": True})
        no_answer()
    if parts[2:] == []:
        if state["merge_in"]:
            state["merge_in"] -= 1
            if not state["merge_in"]:
                do_merge(number)
            save()
        answer(200, state["pulls"][number])
sys.exit(f"stand-in: no such request {method} {path}")
'''


def push(after=HEAD, by=OWNER):
    return {"after": after, "actor": {"login": by}}


def review(state="APPROVED", commit=HEAD, by=OWNER):
    return {"state": state, "commit_id": commit, "user": {"login": by}}


def gate_run(number, status="in_progress", **changes):
    return {"run_number": number, "status": status,
            "event": "workflow_dispatch", "head_branch": "master",
            "run_attempt": 1, "actor": {"login": OWNER},
            "html_url": f"https://github.com/carby/trlc-gui/runs/{number}",
            **changes}


def gui(names):
    return "package TRLC_GUI\n" + "".join(
        f"  Requirement {name} {{\n  }}\n" for name in names)


def blob(text, cut=False):
    return {"text": text, "isTruncated": cut}


def entry(name, text, type="blob"):
    return {"name": name, "type": type, "object": blob(text)}


def waits(name):
    return f"Implement and verify `TRLC_GUI.{name}`."


def tree(waiting):
    return {"entries": [entry(f"{name}.md", waits(name))
                        for name in waiting]}


def sides(before="A", after="A", named_before="", named_after=""):
    """GitHub's answer about master's tip and the commit. Each letter is a
    requirement in gui.trlc, or one that an open item names."""
    return {"before_gui": blob(gui(before)),
            "before_items": tree(named_before),
            "after_gui": blob(gui(after)),
            "after_items": tree(named_after)}


# A pull request of the owner's that may be merged.
GOOD = {
    "fail": {},
    "tip": TIP,
    "started_from": TIP,
    "behind_by": 0,
    "ahead_by": 1,
    "pulls": {"5": {
        "number": 5, "state": "open", "draft": False, "merged": False,
        "merge_commit_sha": TRIAL, "title": TITLE, "body": BODY,
        "user": {"login": OWNER},
        "base": {"ref": "master", "repo": {"full_name": "carby/trlc-gui"}},
        "head": {"ref": "topic", "sha": HEAD,
                 "repo": {"full_name": "carby/trlc-gui"}},
    }},
    "activity": {"refs/heads/topic": [push()]},
    "reviews": [],
    "runs": [gate_run(11), gate_run(10, "completed")],
    "commits": {HEAD: {"parents": [{"sha": TIP}], "tree": {"sha": "tree"},
                       "message": f"{TITLE}\n\nBecause."}},
    "sides": sides(),
    "graphql": None,
    "tags": [],
    "comments": [],
    "merge": "ok",
    "merge_in": 0,
    "merged_sha": MERGED,
    "merge_parents": None,
    "merge_tree": None,
    "merge_message": None,
    "merge_body": None,
}


class Done:
    """One run of the script."""

    def __init__(self, process, written, requests, state, sleeps):
        self.status = process.returncode
        self.printed = process.stdout + process.stderr
        self.outputs = read_outputs(written)
        self.delimiters = [line.split("<<")[1] for line in written.split("\n")
                           if line.split("<<")[0] in self.outputs
                           and "<<" in line]
        self.requests = requests
        self.state = state
        self.sleeps = sleeps
        # A GraphQL query is sent with POST, and only reads.
        self.writes = [request for request in requests
                       if request[0] != "GET" and request[1] != "graphql"]
        self.merges = [body for method, _, body, _ in requests
                       if method == "PUT"]
        self.comments = [text for _, text in state["comments"]]


def read_outputs(text):
    """GITHUB_OUTPUT, read as GitHub reads it."""
    outputs = {}
    lines = iter(text.split("\n"))
    for line in lines:
        # What isn't an output would mean that a value ended too early, which
        # the tests see in the values.
        name, found, end = line.partition("<<")
        if found:
            outputs[name] = "\n".join(iter(lambda: next(lines, end), end))
    return outputs


class GitHub:
    """The stand-in gh and the repository it keeps, in a directory."""

    def __init__(self, where):
        self.where = where
        (where / "bin").mkdir(parents=True)
        gh = where / "bin" / "gh"
        gh.write_text(f"#!{sys.executable} -SI\n{GH}")
        gh.chmod(0o755)
        self.save(copy.deepcopy(GOOD))

    def save(self, state):
        (self.where / "state.json").write_text(json.dumps(state))

    @property
    def state(self):
        return json.loads((self.where / "state.json").read_text())

    def change(self, change):
        state = self.state
        change(state)
        self.save(state)

    def run(self, command, **env):
        for name in ("log", "output", "sleeps"):
            (self.where / name).unlink(missing_ok=True)

        def read(name):
            path = self.where / name
            return path.read_bytes().decode() if path.exists() else ""

        defaults = {
            "PATH": str(self.where / "bin"), "HOME": str(self.where),
            "GH_TOKEN": "job-token", "GITHUB_REPOSITORY": "carby/trlc-gui",
            "GITHUB_REPOSITORY_OWNER": OWNER,
            "GITHUB_REF": "refs/heads/master", "GITHUB_SHA": TIP,
            "GITHUB_RUN_ID": "999", "GITHUB_RUN_NUMBER": "11",
            "GITHUB_RUN_ATTEMPT": "1", "GITHUB_ACTOR": OWNER,
            "GITHUB_TRIGGERING_ACTOR": OWNER,
            "GITHUB_OUTPUT": str(self.where / "output"),
            "PR": "5", "SHA": HEAD,
        }
        if command == "merge":
            defaults.update(APP_TOKEN="app-token", TITLE=TITLE, MESSAGE=BODY,
                            RELEASE="patch")
        process = subprocess.run(
            [sys.executable, "-SI", "-c", RUNNER, str(self.where),
             str(SCRIPT), command],
            cwd=self.where, env={**defaults, **env}, capture_output=True,
            text=True, timeout=60)
        return Done(
            process, read("output"),
            [json.loads(line) for line in read("log").splitlines()],
            self.state, [int(line) for line in read("sleeps").split()])


SCENARIOS = {}


def scenario(name, command, change=None, **env):
    """One run of a command on the good repository, changed."""
    def steps(github):
        if change:
            github.change(change)
        return github.run(command, **env)
    assert name not in SCENARIOS, name
    SCENARIOS[name] = steps


@pytest.fixture(scope="module")
def runs(tmp_path_factory):
    where = tmp_path_factory.mktemp("gate")
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        futures = {
            name: pool.submit(
                lambda number, steps: steps(GitHub(where / str(number))),
                number, steps)
            for number, (name, steps) in enumerate(SCENARIOS.items())}
        return {name: future.result() for name, future in futures.items()}


def in_pull(**fields):
    return lambda state: state["pulls"]["5"].update(fields)


def in_head(**fields):
    return lambda state: state["pulls"]["5"]["head"].update(fields)


def top(**fields):
    return lambda state: state.update(copy.deepcopy(fields))


def both(*changes):
    return lambda state: [change(state) for change in changes]


def pushes(*entries, ref="refs/heads/topic"):
    return top(activity={ref: list(entries)})


OTHERS = in_pull(user={"login": "guest"})


# --- admit and merge decide alike ------------------------------------------

def check_admitted(done):
    assert done.status == 0, done.printed
    assert done.outputs["admitted"] == "true", done.printed


def check_refused(done, words):
    """Refused by either command: says why, and changes nothing."""
    assert done.status == 0, done.printed
    assert words in done.outputs["reason"], done.outputs
    assert done.writes == [] and done.comments == []
    assert done.outputs.get("admitted", "false") == "false"
    assert done.outputs.get("merged", "") == ""
    assert "title" not in done.outputs


def check_merged(done):
    assert done.status == 0, done.printed
    assert done.outputs == {"merged": MERGED}
    assert len(done.merges) == 1


def decision(name, words, change=None, traces=("Hosted_Merge_Gate",), **env):
    """A row for both commands: the words of the refusal, or None."""
    for command in ("admit", "merge"):
        scenario(f"{command}: {name}", command, change, **env)
    return pytest.param(name, words, id=name)


NOT_OWNER = "Only carby, the owner,"
BEHIND = "Rebase onto master as one commit"
SEVERAL = "Squash them into one"
EMPTY = "description is empty"
PUSH_OWN = "Amend the commit, force-push it as the owner"
APPROVE = "carby has to approve"

STARTS = [
    decision("someone else starts it", NOT_OWNER, GITHUB_ACTOR="guest",
             GITHUB_TRIGGERING_ACTOR="guest"),
    decision("someone else re-runs it", NOT_OWNER,
             GITHUB_TRIGGERING_ACTOR="guest"),
    decision("the owner re-runs another's", NOT_OWNER, GITHUB_ACTOR="guest"),
    decision("a branch's gate", "only from master",
             GITHUB_REF="refs/heads/topic"),
    decision("a tag named master", "only from master",
             GITHUB_REF="refs/tags/master"),
    decision("a re-run", "re-run", GITHUB_RUN_ATTEMPT="2"),
    decision("no number", "by its number", PR="5/../6"),
    decision("a digit that isn't ASCII", "by its number", PR="\u0665"),
    decision("no hash", "full hash", SHA=HEAD[:12]),
    decision("a ref for a hash", "full hash", SHA="heads/master"),
    decision("a hash in capitals", None, SHA=HEAD.upper()),
]

PULLS = [
    decision("all is well", None),
    decision("no such pull request", "no pull request #6", PR="6"),
    decision("closed", "closed already", in_pull(state="closed")),
    decision("merged", "merged already",
             in_pull(state="closed", merged=True)),
    decision("a draft", "is a draft", in_pull(draft=True)),
    decision("into another branch", "into `next`", in_pull(
        base={"ref": "next", "repo": {"full_name": "carby/trlc-gui"}})),
    decision("into another repository", "not this repository's", in_pull(
        base={"ref": "master", "repo": {"full_name": "guest/trlc-gui"}})),
    decision("a newer commit", "newest commit", in_head(sha=OLD)),
    decision("master has moved", BEHIND, top(tip=OLD)),
    decision("behind master", BEHIND, top(behind_by=1)),
    decision("diverged from master", BEHIND, top(behind_by=2, ahead_by=3)),
    decision("no description", EMPTY, in_pull(body=None)),
    decision("a blank description", EMPTY, in_pull(body=" \r\n\t ")),
    # More than fits in the environment of the job that merges, in bytes.
    decision("a description too long", "too long",
             in_pull(body="\u8981" * 50_000)),
    decision("a long description", None, in_pull(body="a" * 65_536)),
    # The first condition that fails is the one named.
    decision("a draft behind master", "is a draft",
             both(in_pull(draft=True), top(behind_by=1))),
    decision("behind and no description", BEHIND,
             both(in_pull(body=""), top(behind_by=1))),
]

COMMITS = [
    decision("one commit", None, top(ahead_by=1)),
    decision("two commits", f"has 2 commits on top of master. {SEVERAL}",
             top(ahead_by=2)),
    decision("more commits than GitHub lists", SEVERAL, top(ahead_by=6067)),
    decision("no commits", "changes nothing", top(ahead_by=0)),
    # Told in one go, since the rebase can squash too.
    decision("several and behind", BEHIND, top(ahead_by=2, behind_by=1)),
    decision("several and no description", SEVERAL,
             both(in_pull(body=""), top(ahead_by=2))),
    # Before the approval, which a squash would undo.
    decision("several and not approved", SEVERAL,
             both(OTHERS, top(ahead_by=2))),
    decision("several and approved", SEVERAL,
             both(OTHERS, top(ahead_by=2, reviews=[review()]))),
]

# Who opened it, who pushed the commit, what the owner said.
PEOPLE = [
    decision("another pushed to the owner's", PUSH_OWN,
             pushes(push(by="guest"))),
    decision("no push known", PUSH_OWN, pushes()),
    decision("only the commit before is the owner's", PUSH_OWN,
             pushes(push(after=OLD))),
    decision("the owner pushed, then another the same", PUSH_OWN,
             pushes(push(by="guest"), push())),
    decision("another pushed, then the owner the same", None,
             pushes(push(), push(by="guest"))),
    decision("a pusher who is gone", PUSH_OWN,
             pushes({"after": HEAD, "actor": None})),
    decision("the owner's from a fork", PUSH_OWN,
             in_head(repo={"full_name": "guest/trlc-gui"})),
    decision("the fork is deleted", PUSH_OWN, in_head(repo=None)),
    decision("a branch name to quote", None, both(
        in_head(ref="a/b&c#d+e"),
        pushes(push(), ref="refs/heads/a/b%26c%23d%2Be"))),
    decision("another's, pushed by the owner", APPROVE, OTHERS),
    decision("another's, pushed by another", APPROVE,
             both(OTHERS, pushes(push(by="guest")))),
    decision("another's, approved", None,
             both(OTHERS, top(reviews=[review()]))),
    decision("another's from a fork, approved", None, both(
        OTHERS, in_head(repo={"full_name": "guest/trlc-gui"}),
        top(reviews=[review()]))),
    decision("the owner's, another pushed, approved", None,
             both(pushes(push(by="guest")), top(reviews=[review()]))),
    decision("an older commit approved", APPROVE,
             both(OTHERS, top(reviews=[review(commit=OLD)]))),
    decision("approved by another", APPROVE,
             both(OTHERS, top(reviews=[review(by="guest")]))),
    decision("a reviewer who is gone", APPROVE, both(OTHERS, top(
        reviews=[{**review(), "user": None}]))),
    decision("changes asked after approving", APPROVE, both(OTHERS, top(
        reviews=[review(), review("CHANGES_REQUESTED")]))),
    decision("approval dismissed", APPROVE, both(OTHERS, top(
        reviews=[review("DISMISSED")]))),
    decision("a later dismissal", APPROVE, both(OTHERS, top(
        reviews=[review(), review("DISMISSED")]))),
    decision("a comment after approving", None, both(OTHERS, top(
        reviews=[review(), review("COMMENTED")]))),
    decision("approved after asking for changes", None, both(OTHERS, top(
        reviews=[review("CHANGES_REQUESTED"), review()]))),
    decision("another objects after the owner", None, both(OTHERS, top(
        reviews=[review(), review("CHANGES_REQUESTED", by="guest")]))),
]

# GitHub gives 100 at a time: what decides is on the second page.
COMMENTS = [review("COMMENTED", by="guest")] * 100
PAGES = [
    decision("an approval past 100 reviews", None,
             both(OTHERS, top(reviews=COMMENTS + [review()]))),
    decision("a change of mind past 100 reviews", APPROVE, both(OTHERS, top(
        reviews=[review()] + COMMENTS + [review("CHANGES_REQUESTED")]))),
    decision("a push past 100 others", None,
             pushes(*[push(after=OLD, by="guest")] * 150, push())),
    decision("another's push past 100 others", PUSH_OWN,
             pushes(*[push(after=OLD)] * 150, push(by="guest"))),
]


@pytest.mark.parametrize("name, words", STARTS)
def test_who_starts_it_from_where_and_how_often(runs, name, words):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    for command, check in (("admit", check_admitted), ("merge", check_merged)):
        done = runs[f"{command}: {name}"]
        if words is None:
            check(done)
        else:
            check_refused(done, words)
            assert done.requests == []


@pytest.mark.parametrize("name, words", PULLS)
def test_which_pull_request_may_be_merged(runs, name, words):
    # lobster-trace: TRLC_GUI_Process.Up_To_Date_Branch
    # lobster-trace: TRLC_GUI_Process.Linear_Master
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    for command, check in (("admit", check_admitted), ("merge", check_merged)):
        done = runs[f"{command}: {name}"]
        check(done) if words is None else check_refused(done, words)


@pytest.mark.parametrize("name, words", COMMITS)
def test_a_pull_request_has_one_commit(runs, name, words):
    # lobster-trace: TRLC_GUI_Process.Single_Commit_Branch
    for command, check in (("admit", check_admitted), ("merge", check_merged)):
        done = runs[f"{command}: {name}"]
        check(done) if words is None else check_refused(done, words)


@pytest.mark.parametrize("name, words", PEOPLE + PAGES)
def test_the_owner_pushed_the_commit_or_approved_it(runs, name, words):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    for command, check in (("admit", check_admitted), ("merge", check_merged)):
        done = runs[f"{command}: {name}"]
        check(done) if words is None else check_refused(done, words)


# Each text that makes GitHub skip workflows, in the title and the description.
SKIPS = [
    decision(f"{found} in the {where}", f"has `{found}`",
             in_pull(**{where: text.format(found)}))
    for found in ("[Skip CI]", "[CI SKIP]", "[No Ci]", "[skip ACTIONS]",
                  "[Actions Skip]", "Skip-Checks:")
    for where, text in (
        ("title", "{} true" if found.endswith(":") else "Add {} a thing"),
        ("body", "Because.\r\n\r\n{} true"))
] + [
    # Near misses.
    decision("no brackets", None, in_pull(
        title="Skip CI", body="skip ci, ci skip, no ci, actions skip")),
    decision("other brackets", None, in_pull(
        body="(skip ci) [skip-ci] [skip  ci] [skip the ci]")),
    decision("skip-checks within a line", None, in_pull(
        title="Refuse skip-checks: true", body="No skip-checks: here.")),
]


@pytest.mark.parametrize("name, words", SKIPS)
def test_a_text_that_would_skip_workflows_is_refused(runs, name, words):
    # lobster-trace: TRLC_GUI_Process.Delivery_Pipeline
    for command, check in (("admit", check_admitted), ("merge", check_merged)):
        done = runs[f"{command}: {name}"]
        check(done) if words is None else check_refused(done, words)


# The pull request is clean by now, but what was remembered isn't.
REMEMBERED = {
    "TITLE": ("Add a thing [skip ci]", "[skip ci]"),
    "MESSAGE": ("Because.\r\n\r\nskip-checks: true", "skip-checks:"),
}
for name_, (text_, _) in REMEMBERED.items():
    scenario(f"remembered {name_}", "merge", **{name_: text_})


@pytest.mark.parametrize("name", REMEMBERED)
def test_the_remembered_text_is_looked_at_before_the_merge(runs, name):
    # lobster-trace: TRLC_GUI_Process.Delivery_Pipeline
    check_refused(runs[f"remembered {name}"], f"has `{REMEMBERED[name][1]}`")


# --- one at a time ----------------------------------------------------------

def other_runs(name, busy, *entries, number="11"):
    scenario(name, "admit", top(runs=list(entries)), GITHUB_RUN_NUMBER=number)
    return pytest.param(name, busy, id=name)


RUNS = [
    other_runs("an earlier one going", True, gate_run(11), gate_run(10)),
    other_runs("an earlier one queued", True, gate_run(10, "queued")),
    other_runs("an earlier one waiting", True, gate_run(10, "waiting")),
    other_runs("together, the first", False, gate_run(11), gate_run(10),
               number="10"),
    other_runs("together, the second", True, gate_run(11), gate_run(10),
               number="11"),
    other_runs("an earlier one stopped", False,
               gate_run(10, "completed", conclusion="cancelled")),
    other_runs("an old one re-run", False, gate_run(
        10, run_attempt=2, triggering_actor={"login": "guest"})),
    other_runs("on a branch", False, gate_run(10, head_branch="topic")),
    other_runs("by someone else", False,
               gate_run(10, actor={"login": "guest"})),
    other_runs("another event", False, gate_run(10, event="push")),
    other_runs("past 100 runs", True,
               *[gate_run(number, "completed")
                 for number in range(150, 2, -1)], gate_run(2),
               number="151"),
]


@pytest.mark.parametrize("name, busy", RUNS)
def test_a_run_refuses_while_an_earlier_one_is_going(runs, name, busy):
    # lobster-trace: TRLC_GUI_Process.One_Merge_At_A_Time
    done = runs[name]
    if busy:
        check_refused(done, "busy")
        assert "/runs/" in done.outputs["reason"]
    else:
        check_admitted(done)


# --- what gets merged -------------------------------------------------------

def test_the_script_can_be_run_as_a_command():
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    assert os.access(SCRIPT, os.X_OK)
    assert SCRIPT.read_text().startswith("#!/usr/bin/env python3\n")


def test_admitting_says_so_and_remembers_the_text(runs):
    # lobster-trace: TRLC_GUI_Process.Linear_Master
    done = runs["admit: all is well"]
    assert done.outputs == {
        "admitted": "true", "title": TITLE, "message": BODY,
        "release": "patch"}
    assert done.state["comments"] == [[5, done.comments[0]]]
    assert "started" in done.comments[0] and RUN in done.comments[0]
    assert [method for method, *_ in done.writes] == ["POST"]


def test_each_output_ends_at_a_delimiter_of_its_own(runs):
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    ends = runs["admit: all is well"].delimiters
    assert len(set(ends)) == 4 and all(len(end) >= 32 for end in ends)


def test_the_merge_is_a_squash_of_that_commit(runs):
    # lobster-trace: TRLC_GUI_Process.Linear_Master
    done = runs["merge: all is well"]
    assert done.writes == [[
        "PUT", f"{REPO}/pulls/5/merge", {
            "merge_method": "squash", "sha": HEAD,
            "commit_title": TITLE,
            "commit_message":
                "Because.\n\n- one\n- two\n\nRelease: patch\n"
                "Pull-request: #5"},
        "app-token"]]


@pytest.mark.parametrize("name", [
    "admit: all is well", "merge: all is well",
    "merge: another's, approved", "merge: lost answer",
    "admit reads everything",
    "report: merge lost, merged",
])
def test_only_the_merge_uses_the_apps_token(runs, name):
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    for method, _, _, token in runs[name].requests:
        assert token == ("app-token" if method == "PUT" else "job-token")


def admit_then_merge(github, between=None, **env):
    """As the workflow does: merge gets what admit remembered."""
    admitted = github.run("admit")
    assert admitted.outputs["admitted"] == "true", admitted.printed
    if between:
        github.change(between)
    return github.run("merge", TITLE=admitted.outputs["title"],
                      MESSAGE=admitted.outputs["message"],
                      RELEASE=admitted.outputs["release"], **env)


def flow(name, before=None, between=None, **env):
    def steps(github):
        if before:
            github.change(before)
        return admit_then_merge(github, between, **env)
    SCENARIOS[name] = steps


CHANGED = [
    ("a new commit", in_head(sha=OLD), "newest commit", {}),
    ("closed meanwhile", in_pull(state="closed"), "closed", {}),
    ("made a draft", in_pull(draft=True), "draft", {}),
    ("master moved meanwhile", top(tip=OLD), BEHIND, {}),
    ("description emptied", in_pull(body=""), EMPTY, {}),
    ("approval withdrawn", top(reviews=[review("DISMISSED")]), APPROVE, {}),
    ("merge is a re-run", None, "re-run", {"GITHUB_RUN_ATTEMPT": "2"}),
    ("merge re-run by another", None, NOT_OWNER,
     {"GITHUB_TRIGGERING_ACTOR": "guest"}),
]
for name_, between_, _, env_ in CHANGED:
    flow(name_, both(OTHERS, top(reviews=[review()]))
         if name_ == "approval withdrawn" else None, between_, **env_)
flow("edited meanwhile", between=in_pull(title="Other", body="Other"))
flow("hostile text",
     before=in_pull(title=HOSTILE_TITLE, body=HOSTILE_BODY))


@pytest.mark.parametrize("name, words", [(c[0], c[2]) for c in CHANGED])
def test_everything_is_checked_again_before_the_merge(runs, name, words):
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = runs[name]
    assert done.status == 0, done.printed
    assert words in done.outputs["reason"]
    assert done.outputs["merged"] == "" and done.merges == []


def test_the_text_is_the_one_from_the_start(runs):
    # lobster-trace: TRLC_GUI_Process.Linear_Master
    body, = runs["edited meanwhile"].merges
    assert (body["commit_title"], body["commit_message"]) == (
        TITLE, BODY.replace("\r\n", "\n")
        + "\n\nRelease: patch\nPull-request: #5")


def test_title_and_description_are_only_data(runs):
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    done = runs["hostile text"]
    check_merged(done)
    body, = done.merges
    assert body["commit_title"] == HOSTILE_TITLE
    assert body["commit_message"] == (
        HOSTILE_BODY.replace("\r\n", "\n").strip("\n")
        + "\n\nRelease: patch\nPull-request: #5")
    assert "::error::" not in done.printed


for name_ in ("TITLE", "MESSAGE", "APP_TOKEN"):
    scenario(f"empty {name_}", "merge", **{name_: ""})


@pytest.mark.parametrize("name", ["TITLE", "MESSAGE", "APP_TOKEN"])
def test_nothing_is_merged_without_text_and_token(runs, name):
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    done = runs[f"empty {name}"]
    assert done.status == 1 and done.writes == []


# --- the answer to the merge ------------------------------------------------

scenario("lost answer", "merge", top(merge="lost"))
SCENARIOS["merge: lost answer"] = SCENARIOS.pop("lost answer")
scenario("merged late", "merge", top(merge="late 4"))
scenario("never merged", "merge", top(merge="never"))
scenario("merge refused", "merge", top(merge="refused"))
scenario("no answer and no reads", "merge", both(
    top(merge="lost"), top(fail={"GET git/commits/" + MERGED: 500})))


scenario("commit shown late", "merge", top(
    fail={"GET git/commits/" + MERGED: [404, "network"]}))


def test_a_commit_that_github_shows_late_is_no_alarm(runs):
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    done = runs["commit shown late"]
    check_merged(done)
    assert "::error::" not in done.printed


def test_a_merge_without_an_answer_counts_if_it_happened(runs):
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    done = runs["merge: lost answer"]
    check_merged(done)
    assert done.sleeps == [0]
    late = runs["merged late"]
    check_merged(late)
    assert 3 <= len(late.sleeps) and sum(late.sleeps) <= 10


@pytest.mark.parametrize("name", ["never merged", "merge refused"])
def test_a_merge_that_did_not_happen_is_a_failure(runs, name):
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    done = runs[name]
    assert done.status == 1, done.printed
    assert done.outputs["merged"] == ""
    assert "GitHub didn't merge it" in done.outputs["reason"]
    assert len(done.merges) == 1
    # GitHub is given about ten seconds to show the merge.
    assert len(done.sleeps) >= 3 and 8 <= sum(done.sleeps) <= 12


WRONG = {
    "another parent": top(merge_parents=[OLD]),
    "two parents": top(merge_parents=[TIP, HEAD]),
    "other content": top(merge_tree="other"),
    "no release line": top(merge_message="T\n\nBecause."),
    "another part": top(merge_message="T\n\nRelease: minor"),
    "a wrong line on master": top(merge_message="T\n\nrelease: patch"),
}
for name_, change_ in WRONG.items():
    scenario(name_, "merge", change_)


@pytest.mark.parametrize("name", WRONG)
def test_a_result_that_is_wrong_fails_loudly(runs, name):
    # lobster-trace: TRLC_GUI_Process.Linear_Master
    done = runs[name]
    assert done.status == 1
    assert done.outputs == {"merged": MERGED}
    assert "::error::MASTER IS NOT AS EXPECTED" in done.printed


def test_the_commit_is_told_even_if_it_cannot_be_looked_at(runs):
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    done = runs["no answer and no reads"]
    assert done.status == 1
    assert done.outputs == {"merged": MERGED}
    assert "couldn't be verified" in done.printed
    assert "NOT AS EXPECTED" not in done.printed


# --- the part of the version ------------------------------------------------

def released(*tags):
    return top(tags=[{"ref": f"refs/tags/{tag}"} for tag in tags])


def changes(**kwargs):
    return top(sides=sides(**kwargs))


def commit_says(message):
    return lambda state: state["commits"][HEAD].update(message=message)


REMOVES = changes(before="AB")
IMPLEMENTS = changes(after="AB")
# B is gone, and an open item named it.
UNSURE = changes(before="AB", named_before="B")
NONE = "no product requirement implemented or removed."
NOTHING = f"Calculated: {NONE}"
CANNOT = "It couldn't be calculated: the change removes `B`, which an open"
ASK_MAJOR = both(in_pull(body="Release: major"),
                 commit_says("T\n\nRelease: major"))


def other_files(state):
    """What isn't an item: neither names B as waiting."""
    state["sides"] = sides(after="AB")
    state["sides"]["after_items"]["entries"] += [
        entry("B.txt", waits("B")), entry("old.md", waits("B"), "tree")]


PART_ROWS = []


def part(name, release, said, change=None):
    flow(f"part: {name}", before=change)
    PART_ROWS.append(pytest.param(name, release, said, id=name))


part("a fix", "patch", NOTHING)
part("implements", "minor", "Calculated: implements `B`.", IMPLEMENTS)
part("an item closed", "minor", "Calculated: implements `B`.",
     changes(before="AB", after="AB", named_before="B"))
part("an item filed", "patch", NOTHING,
     changes(after="AB", named_after="B"))
part("only items count", "minor", "Calculated: implements `B`.", other_files)
part("removes before 1.0.0", "minor",
     "Calculated: removes `B`, before 1.0.0.",
     both(REMOVES, released("v0.9.0", "v1.0.0-rc1")))
part("removes after 1.0.0", "major", "Calculated: removes `B`.",
     both(REMOVES, released("v1.0.0")))
part("a release past 100 tags", "major", "Calculated: removes `B`.",
     both(REMOVES, released(*["v0.1.0"] * 100, "v1.0.0")))
part("asks for more", "minor", f"as asked for. Calculated: patch, {NONE}",
     in_pull(body="Release: minor"))
part("asks for less", "patch",
     "as asked for. Calculated: minor, removes `B`, before 1.0.0.",
     both(REMOVES, in_pull(body="Because.\r\n\r\nRelease: patch\r\n")))
part("asks in the title", "minor", "as asked for.",
     in_pull(title="Release: minor"))
part("asks for major", "major", "as asked for. Calculated: patch", ASK_MAJOR)
part("asks, though unsure", "minor", f"as asked for. {CANNOT}",
     both(UNSURE, in_pull(body="Release: minor")))
part("asks, with no requirements", "patch",
     "It couldn't be calculated: the commit has no requirements/gui.trlc.",
     both(lambda state: state["sides"].update(after_gui=None),
          in_pull(body="Release: patch")))


@pytest.mark.parametrize("name, release, said", PART_ROWS)
def test_the_part_is_told_and_recorded(runs, name, release, said):
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    # lobster-trace: TRLC_GUI_Process.Version_Override
    done = runs[f"part: {name}"]
    check_merged(done)
    start = done.comments[0]
    assert start.startswith(f"Merge gate: started for `{HEAD[:12]}`.\n\n"
                            "Raises the next release by a "
                            f"**{release}** version")
    assert said in start
    assert start.endswith(f"\n\n[The run]({RUN}).")
    assert ("as asked for" in start) == name.startswith("asks")
    body, = done.merges
    message = f"{body['commit_title']}\n\n{body['commit_message']}"
    lines = [line for line in message.splitlines()
             if line.lower().startswith("release:")]
    assert lines == [f"Release: {release}"]
    assert message.endswith("Pull-request: #5")


VALID = "`Release: major`, `Release: minor` or `Release: patch`"
NO_LINE = "Say it with a line " + VALID
REFUSALS = []


def refusal(name, words, *changed):
    scenario(f"part: {name}", "admit", both(*changed))
    REFUSALS.append(pytest.param(name, words, id=name))


refusal("a wrong line", "`release: minor` isn't a valid Release line. Write "
        + VALID, in_pull(body="release: minor"))
refusal("a wrong line in the title", "isn't a valid",
        in_pull(title="Release: none"))
refusal("two lines", "Two Release lines differ",
        in_pull(title="Release: patch", body="Release: minor"))
refusal("a wrong line and unsure", "isn't a valid", UNSURE,
        in_pull(body="Release: Minor"))
refusal("unsure", "can't be calculated: the change removes `B`, which an "
        f"open item named, so it may never have been implemented. {NO_LINE}",
        UNSURE)
refusal("no requirements", "the commit has no requirements/gui.trlc. "
        + NO_LINE, lambda state: state["sides"].update(after_gui=None))


@pytest.mark.parametrize("name, words", REFUSALS)
def test_a_part_that_cannot_be_had_refuses(runs, name, words):
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    # lobster-trace: TRLC_GUI_Process.Version_Override
    check_refused(runs[f"part: {name}"], words)


scenario("hostile line", "admit", in_pull(
    body="Release: `id` $(id) ::error::x\r\nadmitted=true"))


def test_a_hostile_release_line_is_only_data(runs):
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    done = runs["hostile line"]
    check_refused(done, "`Release: id $(id) ::error::x` isn't a valid")
    assert set(done.outputs) == {"admitted", "reason"}


# Who opened it, who pushed, whether it is approved, what the commit says.
MAJOR = []
for opened_ in (OWNER, "guest"):
    for pushed_ in (OWNER, "guest"):
        for approved_ in (False, True):
            for asks_ in ("Release: major", "Release: minor",
                          "release: x\nRelease: major"):
                name_ = (f"major: {opened_} opened, {pushed_} pushed, "
                         f"{approved_}, {asks_!r}")
                owns = opened_ == pushed_ == OWNER
                if not owns and not approved_:
                    words_ = (PUSH_OWN if opened_ == OWNER else APPROVE)
                elif not owns:
                    words_ = "Only carby may ask for a major version"
                elif asks_ != "Release: major":
                    words_ = "has to ask for a major version too"
                else:
                    words_ = None
                scenario(name_, "admit", both(
                    in_pull(user={"login": opened_}, body="Release: major"),
                    pushes(push(by=pushed_)),
                    top(reviews=[review()] if approved_ else []),
                    commit_says(f"T\n\n{asks_}")))
                MAJOR.append(pytest.param(name_, words_, id=name_))


@pytest.mark.parametrize("name, words", MAJOR)
def test_only_the_owner_may_ask_for_a_major_version(runs, name, words):
    # lobster-trace: TRLC_GUI_Process.Version_Override
    done = runs[name]
    if words is None:
        check_admitted(done)
        assert done.outputs["release"] == "major"
    else:
        check_refused(done, words)


def answered(**fields):
    return lambda state: state["sides"].update(copy.deepcopy(fields))


CUT = blob(gui("A"), cut=True)
ITEM = {"entries": [entry("x.md", "x")]}
UNUSABLE = {
    "errors": top(graphql={"data": {"repository": sides()},
                           "errors": [{"message": "no"}]}),
    "no data": top(graphql={"data": None}),
    "no repository": top(graphql={"data": {"repository": None}}),
    "master's text cut": answered(before_gui=CUT),
    "the commit's text cut": answered(after_gui=CUT),
    "no text": answered(after_gui=blob(None)),
    "a folder for the text": answered(after_gui={}),
    "no word of a cut": answered(after_gui={"text": gui("A")}),
    "an item cut": answered(after_items={"entries": [
        {**ITEM["entries"][0], "object": blob("x", cut=True)}]}),
    "an item without text": answered(before_items={"entries": [
        {**ITEM["entries"][0], "object": blob(None)}]}),
    "no items on master": answered(before_items=None),
    "no items in the commit": answered(after_items=None),
    "a file for the items": answered(after_items={}),
    "master has no requirements": answered(before_gui=None),
}
for name_, change_ in UNUSABLE.items():
    # With a Release line, which lets no answer pass.
    scenario(f"unusable: {name_}", "admit",
             both(change_, in_pull(body="Release: patch")))


@pytest.mark.parametrize("name", UNUSABLE)
def test_an_answer_that_is_not_whole_admits_nothing(runs, name):
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    done = runs[f"unusable: {name}"]
    assert done.status == 1, done.printed
    assert done.outputs == {} and done.writes == []
    assert "hosted-gate: " in done.printed


flow("edited: the lines", between=in_pull(
    title="Release: major", body="Release: minor"))


def test_the_part_is_the_one_from_the_start(runs):
    # lobster-trace: TRLC_GUI_Process.Version_Override
    done = runs["edited: the lines"]
    check_merged(done)
    body, = done.merges
    assert body["commit_title"] == TITLE
    assert "Release: patch\n" in body["commit_message"]
    assert "minor" not in body["commit_message"]


BAD_RELEASES = ["", "Patch", "none", "patch\n", "major\nminor"]
for release_ in BAD_RELEASES:
    scenario(f"release {release_!r}", "merge", RELEASE=release_)


@pytest.mark.parametrize("release", BAD_RELEASES)
def test_nothing_is_merged_without_its_part(runs, release):
    # lobster-trace: TRLC_GUI_Process.Semantic_Version
    done = runs[f"release {release!r}"]
    assert done.status == 1, done.printed
    assert done.writes == [] and done.outputs == {}


# --- a read that fails ------------------------------------------------------

READS = {
    "admit": ["actions/workflows/gate.yml/runs", "pulls/5",
              "git/ref/heads/master", f"compare/{TIP}...{HEAD}", "activity",
              "pulls/5/reviews", "graphql", "git/matching-refs/tags/v"],
}
# The part is worked out only at the start.
READS["merge"] = READS["admit"][1:-2]
# The owner's, pushed to by someone else and approved: everything is read.
ALL_READS = both(pushes(push(by="guest")), top(reviews=[review()]))
for command_ in READS:
    scenario(f"{command_} reads everything", command_, ALL_READS)
    for read_ in READS[command_]:
        for fault_ in (500, "network", "garbage"):
            method_ = "POST" if read_ == "graphql" else "GET"
            scenario(f"{command_} without {read_} {fault_}", command_, both(
                ALL_READS, top(fail={f"{method_} {read_}": fault_})))
scenario("admit cannot comment", "admit",
         top(fail={"POST issues/5/comments": 403}))
scenario("major without its commit", "admit", both(
    ASK_MAJOR, top(fail={f"GET git/commits/{HEAD}": 500})))


@pytest.mark.parametrize("command", READS)
def test_the_reads_tried_below_are_all_of_them(runs, command):
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    done = runs[f"{command} reads everything"]
    before = []
    for method, path, *_ in done.requests:
        if method != "GET" and path != "graphql":
            break
        before.append(path.removeprefix(f"{REPO}/").partition("?")[0])
    assert before == READS[command]


@pytest.mark.parametrize("command, read", [
    (command, read) for command in READS for read in READS[command]])
def test_a_read_that_fails_never_admits_or_merges(runs, command, read):
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    for fault in (500, "network", "garbage"):
        done = runs[f"{command} without {read} {fault}"]
        assert done.status == 1, (fault, done.printed)
        assert done.outputs == {} and done.writes == []


def test_without_the_commits_message_no_major_is_admitted(runs):
    # lobster-trace: TRLC_GUI_Process.Version_Override
    done = runs["major without its commit"]
    assert done.status == 1 and done.outputs == {} and done.writes == []


def test_without_its_comment_nothing_is_admitted(runs):
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    done = runs["admit cannot comment"]
    assert done.status == 1 and done.outputs == {}


# --- report -----------------------------------------------------------------

WAS_MERGED = in_pull(merged=True, state="closed", merge_commit_sha=MERGED)
REPORTS = []


def report(name, words, admit="success", admitted="true", check="success",
           merge="success", merged="", change=None, **env):
    scenario(f"report: {name}", "report", change, **{
        "ADMIT_RESULT": admit, "ADMITTED": admitted, "CHECK_RESULT": check,
        "MERGE_RESULT": merge, "MERGED": merged, "REASON": "Why admit.",
        "MERGE_REASON": "Why merge.", **env})
    REPORTS.append(pytest.param(name, words, id=name))


def early(name, words, admit, admitted="", **more):
    report(name, words, admit, admitted, "skipped", "skipped", **more)


early("admit failed", "gate itself failed", "failure")
early("admit stopped", "gate itself failed", "cancelled")
early("admit failed after admitting", "gate itself failed", "failure", "true")
early("refused", "refused. Why admit.", "success", "false")
report("checks failed", "checks failed. Fix what the run shows, amend the "
       "commit, force-push it", check="failure", merge="skipped")
report("checks stopped", "stopped or timed out", check="cancelled",
       merge="skipped")
report("checks skipped", "stopped or timed out", check="skipped",
       merge="skipped")
report("merged", f"merged as {MERGED}.\n", merged=MERGED)
report("merged, wrong", "may not be as expected", merge="failure",
       merged=MERGED)
report("merged, then stopped", "may not be as expected", merge="cancelled",
       merged=MERGED)
report("refused at merge", "refused after the checks. Why merge.")
report("merge failed", "not merged, though the checks passed. Why merge.",
       merge="failure")
report("merge failed silently", "gate itself failed", merge="failure",
       MERGE_REASON="")
report("merge stopped", "not merged: stopped or timed out after",
       merge="cancelled")
report("merge never ran", "not merged: stopped or timed out after",
       merge="skipped")
report("merge failed, merged", f"merged as {MERGED}, but", merge="failure",
       change=WAS_MERGED)
report("merge lost, merged", f"merged as {MERGED}, but", merge="cancelled",
       change=WAS_MERGED)
report("owner re-runs", "A re-run doesn't count", merged=MERGED,
       GITHUB_RUN_ATTEMPT="2")
report("re-run after a merge", f"merged already, as {MERGED}.", merged=MERGED,
       change=WAS_MERGED, GITHUB_RUN_ATTEMPT="2")
report("from a branch", "only from master", merged=MERGED,
       GITHUB_REF="refs/heads/topic")


@pytest.mark.parametrize("name, words", REPORTS)
def test_the_pull_request_is_told_how_it_went(runs, name, words):
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    done = runs[f"report: {name}"]
    assert done.status == 0, done.printed
    (number, text), = done.state["comments"]
    assert number == 5
    assert text.startswith("Merge gate: ") and RUN in text
    assert words in text
    # scripts/merge finds the comment by its end.
    assert text.endswith("\n\n[The run](https://github.com/carby/trlc-gui"
                         "/actions/runs/" + RUN.rsplit("/", 1)[1] + ").")
    # "merged as" only when it is on master.
    assert ("merged as" in text) == words.startswith(("merged as", "may not"))
    assert done.outputs == {}


@pytest.mark.parametrize("name", ["admit failed", "checks stopped",
                                  "merge failed", "owner re-runs"])
def test_the_report_says_how_to_start_again(runs, name):
    # lobster-trace: TRLC_GUI_Process.One_Merge_At_A_Time
    text, = runs[f"report: {name}"].comments
    assert (f"gh workflow run gate.yml --ref master -f pr=5 -f sha={HEAD}"
            in text)


scenario("report by another", "report", GITHUB_ACTOR="guest",
         GITHUB_TRIGGERING_ACTOR="guest")
scenario("report of another's re-run", "report",
         GITHUB_TRIGGERING_ACTOR="guest", GITHUB_RUN_ATTEMPT="2")
scenario("report without a number", "report", PR="five")
scenario("report without a pull request", "report", PR="6")
scenario("report cannot read", "report",
         top(fail={"GET pulls/5": 500}), ADMIT_RESULT="success")
scenario("report cannot comment", "report",
         top(fail={"POST issues/5/comments": 500}), ADMIT_RESULT="failure")


@pytest.mark.parametrize("name", [
    "report by another", "report of another's re-run",
    "report without a number", "report without a pull request"])
def test_some_runs_are_only_printed(runs, name):
    # lobster-trace: TRLC_GUI_Process.Owner_Starts_Gate
    done = runs[name]
    assert done.status == 0, done.printed
    assert done.printed and done.writes == [] and done.comments == []


@pytest.mark.parametrize("name", [
    "report cannot read", "report cannot comment"])
def test_a_report_that_cannot_be_given_fails(runs, name):
    # lobster-trace: TRLC_GUI_Process.Hosted_Merge_Gate
    done = runs[name]
    assert done.status == 1 and done.comments == []
    assert re.search(r"hosted-gate: \w+ repos/", done.printed)
