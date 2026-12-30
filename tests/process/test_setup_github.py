"""scripts/setup-github, which gives the GitHub repository its settings
(Repository_Settings). A mistake in it could leave master unprotected, or
report settings as matching when they don't.

The script runs against a stand-in gh, alone on its PATH, which hands each
request to this process. That keeps the repository's settings, answers as
GitHub does and logs the request. The settings wanted are written out here, not taken from the script, to be
compared with docs/process/activity-diagrams.md, diagram 6. No network, and
with a HOME of its own the script can't reach the real login.
"""

import copy
import json
import os
import subprocess
import sys
import threading
import traceback
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.parse import parse_qs

import pytest

SCRIPT = Path(__file__).resolve().parents[2] / "scripts" / "setup-github"
REPO = "repos/carby/trlc-gui"

# The stand-in only passes the request on and the answer back. Starting Python
# for each request would take most of the tests' time.
GH = r'''#!/bin/sh
here=${0%/*/*}
body=
case "$*" in *"--input -") body=$(/bin/cat) ;; esac
printf '%s\n' "$@" "$body" >"$here/request"
{ read -r status; read -r error; /bin/cat; } <"$here/reply"
[ -z "$error" ] || printf '%s\n' "$error" >&2
exit "$status"
'''


class Answer(Exception):
    """What the stand-in gh prints and exits with."""

    def __init__(self, status, error="", output=""):
        self.status, self.error, self.output = status, error, output


def response(status, body=None, headers=""):
    head = (f"HTTP/2.0 {status} Reason\n{headers}"
            "Content-Type: application/json\r\n\r\n")
    text = "" if body is None else json.dumps(body)
    if status >= 300:
        return Answer(1, f"gh: stand-in says no (HTTP {status})", head + text)
    return Answer(0, output=head + text)


def require(condition):
    if not condition:
        raise response(422, {"message": "Invalid request"})


def answer(state, method, path, body):
    """GitHub's answer to one request, raised as an Answer. A request that
    changes something changes state."""
    assert path == REPO or path.startswith(REPO + "/"), path
    what = path[len(REPO) + 1:]
    rulesets = state["rulesets"]

    def done(status=204, reply=None):
        raise response(status, reply)

    def check_ruleset(ruleset):
        require("name" in ruleset and "enforcement" in ruleset)
        if {"type": "required_linear_history"} in ruleset.get("rules", []):
            require(state["repository"]["allow_squash_merge"]
                    or state["repository"]["allow_rebase_merge"])

    if what == "":
        repository = state["repository"]
        if method == "PATCH":
            for name, value in body.pop("security_and_analysis", {}).items():
                repository["security_and_analysis"][name] = value
            repository.update(body)
            done(200, repository)
        done(200, {**repository, "permissions": {"admin": state["admin"]}})
    if what == "rulesets?includes_parents=false":
        done(200, [{"id": r["id"], "name": r["name"]} for r in rulesets])
    if what == "rulesets" and method == "POST":
        check_ruleset(body)
        rulesets.append({"id": 100 + len(rulesets), **body})
        done(201, rulesets[-1])
    if what.startswith("rulesets/"):
        ruleset, = [r for r in rulesets
                    if r["id"] == int(what.split("/")[1])]
        if method == "PUT":
            check_ruleset(body)
            ruleset.update(body)
            done(200, ruleset)
        done(200, ruleset)
    if what == "vulnerability-alerts":
        if method == "PUT":
            state["alerts"] = True
            if state["alerts_bring_fixes"]:
                state["fixes"] = True
            done()
        done(204 if state["alerts"] else 404)
    if what == "automated-security-fixes":
        if method == "PUT":
            require(state["alerts"])
            state["fixes"] = True
            done()
        if not (state["fixes"] or state["alerts"]):
            done(404)
        done(200, {"enabled": state["fixes"], "paused": False})
    if what == "immutable-releases":
        if method == "PUT":
            assert body is None
            state["immutable"] = True
            done()
        if state["immutable"] is None:
            done(404)
        done(200, {"enabled": state["immutable"],
                   "enforced_by_owner": False})
    if what.startswith("keys?"):
        page, link = one_page(state["keys"], what)
        raise response(200, page, link)
    if what == "private-vulnerability-reporting":
        if method == "PUT":
            state["private"] = True
            done()
        done(200, {"enabled": state["private"]})
    if what.startswith("actions/secrets/"):
        name = what.removeprefix("actions/secrets/")
        done(200 if name in state["repository_secrets"] else 404,
             {"name": name})
    if what.startswith("environments/"):
        name, _, rest = what.removeprefix("environments/").partition("/")
        answer_environment(state, method, name, rest, body)

    key, required = {
        "actions/permissions/workflow": ("workflow", ()),
        "actions/permissions": ("actions", ("enabled",)),
        "actions/permissions/fork-pr-contributor-approval":
            ("forks", ("approval_policy",)),
    }[what]
    if method == "PUT":
        require(all(name in body for name in required))
        state[key].update(body)
        done()
    done(200, state[key])


def answer_environment(state, method, name, what, body):
    """An environment, its policies and its secrets."""
    kept = state["environments"].get(name)
    environment = kept and kept["environment"]
    if what == "" and method == "PUT":
        rules = body["deployment_branch_policy"]
        require(rules["protected_branches"] !=
                rules["custom_branch_policies"])
        kept = state["environments"].setdefault(
            name, {"environment": {"name": name}, "policies": []})
        kept["environment"].update(body)
        if not rules["custom_branch_policies"]:
            kept["policies"] = []
        raise response(200, kept["environment"])
    if environment is None:
        raise response(404)
    if what == "":
        raise response(200, environment)
    if what.startswith("secrets/"):
        secret = what.removeprefix("secrets/")
        if secret not in state["secrets"].get(name, []):
            raise response(404)
        raise response(200, {"name": secret})

    rules = environment["deployment_branch_policy"]
    if not (rules and rules["custom_branch_policies"]):
        raise response(404)
    what, _, query = what.partition("?")
    policies = kept["policies"]
    if method == "DELETE":
        number = int(what.split("/")[1])
        policy, = [p for p in policies if p["id"] == number]
        policies.remove(policy)
        raise response(204)
    assert what == "deployment-branch-policies", what
    if method == "POST":
        require(body.get("name") and body.get("type") in ("branch", "tag"))
        policies.append({"id": 200 + len(policies), **body})
        raise response(200, policies[-1])
    page, link = one_page(policies, f"environments/{name}/{what}?{query}")
    raise response(200, {"total_count": len(policies),
                         "branch_policies": page}, link)


def one_page(items, what):
    """The page that was asked for, and the Link header to the next. One to a
    page, whatever is asked for, so that a script that reads only the first
    page misses the others."""
    path, _, query = what.partition("?")
    page = int(parse_qs(query).get("page", ["1"])[0])
    link = ""
    if page < len(items):
        link = (f"Link: <https://api.github.com/{REPO}/{path}"
                f"?per_page=100&page={page + 1}>; rel=\"next\"\r\n")
    return items[page - 1:page], link


# Role 5 is the admin role, which only the owner has.
OWNER = {"actor_id": 5, "actor_type": "RepositoryRole",
         "bypass_mode": "always"}
APP = {"actor_id": 6410044, "actor_type": "Integration",
       "bypass_mode": "always"}
RULESET = {
    "name": "master",
    "target": "branch",
    "enforcement": "active",
    "conditions": {"ref_name": {"include": ["refs/heads/master"],
                                "exclude": []}},
    "bypass_actors": [APP],
    "rules": [{"type": "update"}, {"type": "deletion"},
              {"type": "non_fast_forward"},
              {"type": "required_linear_history"}],
}
DEPLOY_KEY = {"actor_id": None, "actor_type": "DeployKey",
              "bypass_mode": "always"}
VERSIONS = {
    "name": "versions",
    "target": "tag",
    "enforcement": "active",
    "conditions": {"ref_name": {"include": ["refs/tags/v*"], "exclude": []}},
    "bypass_actors": [DEPLOY_KEY],
    "rules": [{"type": "creation"}, {"type": "update"},
              {"type": "deletion"}],
}
KEY = {"id": 31, "title": "release", "read_only": False}
# As it was before the merge gate moved to GitHub.
EARLIER_RULESET = {
    **RULESET,
    "bypass_actors": [OWNER],
    "rules": [{"type": "deletion"}, {"type": "non_fast_forward"},
              {"type": "pull_request", "parameters": {
                  "required_approving_review_count": 1,
                  "allowed_merge_methods": ["merge"]}}],
}
MASTER_ONLY = {"protected_branches": False, "custom_branch_policies": True}
MASTER_POLICY = {"id": 11, "name": "master", "type": "branch"}
ENVIRONMENTS = ("gate", "testpypi", "pypi")
ENABLED = {"status": "enabled"}
DISABLED = {"status": "disabled"}


def environment(name, rules, *policies):
    """An environment as the stand-in keeps it."""
    return {"environment": {"name": name, "deployment_branch_policy": rules},
            "policies": list(policies)}


# A repository with every setting as wanted.
WANTED = {
    "logged_in": True,
    "admin": True,
    "fail": {},
    "fail_after_write": False,
    "ignore": [],
    "alerts_bring_fixes": False,
    "repository": {
        "default_branch": "master",
        "allow_merge_commit": False,
        "allow_squash_merge": True,
        "allow_rebase_merge": False,
        "allow_update_branch": False,
        "allow_auto_merge": False,
        "delete_branch_on_merge": True,
        "has_issues": True,
        "has_wiki": False,
        "has_projects": False,
        "security_and_analysis": {
            "secret_scanning": ENABLED,
            "secret_scanning_push_protection": ENABLED,
        },
    },
    "rulesets": [{"id": 7, "source_type": "Repository", **RULESET},
                 {"id": 8, "source_type": "Repository", **VERSIONS}],
    "alerts": True,
    "fixes": True,
    "private": True,
    "immutable": True,
    "keys": [KEY],
    "workflow": {"default_workflow_permissions": "read",
                 "can_approve_pull_request_reviews": False},
    "actions": {"enabled": True, "allowed_actions": "all",
                "sha_pinning_required": True},
    "forks": {"approval_policy": "all_external_contributors"},
    "environments": {name: environment(name, MASTER_ONLY, MASTER_POLICY)
                     for name in ENVIRONMENTS},
    "secrets": {"gate": ["GATE_APP_KEY"], "pypi": ["RELEASE_KEY"]},
    "repository_secrets": [],
}


def github_defaults():
    """A new public repository of a user's, as GitHub made it on
    2026-12-26."""
    state = copy.deepcopy(WANTED)
    state["repository"].update(
        allow_merge_commit=True, allow_squash_merge=True,
        allow_rebase_merge=True,
        delete_branch_on_merge=False, has_wiki=True, has_projects=True)
    state.update(rulesets=[], alerts=False, fixes=False, private=False,
                 immutable=False, keys=[])
    state["actions"]["sha_pinning_required"] = False
    state["forks"]["approval_policy"] = "first_time_contributors"
    state.update(environments={}, secrets={})
    return state


class GitHub:
    """The stand-in gh and the repository it stands for, in a directory."""

    def __init__(self, where, state):
        self.where = where
        (where / "bin").mkdir()
        gh = where / "bin" / "gh"
        gh.write_text(GH)
        gh.chmod(0o755)
        os.mkfifo(where / "request")
        os.mkfifo(where / "reply")
        self.save(state)

    def save(self, state):
        self._state = copy.deepcopy(state)

    @property
    def state(self):
        return copy.deepcopy(self._state)

    def answer(self, text):
        """The Answer to what the stand-in gh passed on."""
        *args, text, _ = text.split("\n")
        assert args[:5] == ["api", "--hostname", "github.com", "-i", "-X"]
        assert args[7:] in ([], ["--input", "-"]), args
        method, path = args[5], args[6]
        body = json.loads(text) if args[7:] else None
        written = any(entry[0] != "GET" for entry in self.requests)
        self.requests.append((method, path, copy.deepcopy(body)))
        state = self._state
        if not state["logged_in"]:
            return Answer(4, "To get started with GitHub CLI, please run:  "
                          "gh auth login")
        # "GET rulesets": 500, or "network" for no answer at all. "after"
        # holds it back until something has been written.
        request = f"{method} {path.removeprefix(REPO).lstrip('/')}".strip()
        fault = state["fail"].get(request)
        written = written or method != "GET"
        if fault and (written or not state["fail_after_write"]):
            if fault == "network":
                return Answer(1, "error connecting to api.github.com")
            if fault == "garbage":
                return Answer(0, output="HTTP/2.0 200 OK\n\r\nnot JSON")
            return response(fault)
        # A request that is ignored is answered as if it had worked.
        if request in state["ignore"]:
            state = copy.deepcopy(state)
        try:
            answer(state, method, path, body)
        except Answer as answered:
            return answered
        raise AssertionError(f"no answer to {request}")

    def serve(self):
        while True:
            with open(self.where / "request") as file:
                text = file.read()
            if text == "stop":
                return
            try:
                reply = self.answer(text)
            except Exception:
                self.broken = traceback.format_exc()
                reply = Answer(70, "the stand-in failed")
            with open(self.where / "reply", "w", newline="") as file:
                file.write(f"{reply.status}\n{reply.error}\n{reply.output}")

    def run(self, *args, path=None):
        """The script's exit status and output, and the writes it tried."""
        self.requests, self.broken = [], None
        server = threading.Thread(target=self.serve, daemon=True)
        server.start()
        try:
            done = subprocess.run(
                [sys.executable, str(SCRIPT), *args], cwd=self.where,
                env={"PATH": str(path or self.where / "bin"),
                     "HOME": str(self.where)},
                capture_output=True, text=True, timeout=60)
        finally:
            (self.where / "request").write_text("stop")
            server.join()
        assert self.broken is None, self.broken
        done.writes = [entry for entry in self.requests if entry[0] != "GET"]
        return done


@pytest.fixture
def github(tmp_path):
    return GitHub(tmp_path, copy.deepcopy(WANTED))


def test_the_script_can_be_run_as_a_command():
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    assert os.access(SCRIPT, os.X_OK)
    assert SCRIPT.read_text().startswith("#!/usr/bin/env python3\n")


@pytest.mark.parametrize("args", [[], ["--check"]])
def test_nothing_is_written_when_everything_matches(github, args):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    done = github.run(*args)
    assert (done.returncode, done.stdout, done.stderr) == (
        0, "All settings match.\n", "")
    assert done.writes == []


def patch(**fields):
    return [("PATCH", REPO, fields)]


def put(path, body=None):
    return [("PUT", f"{REPO}/{path}", body)]


def post(path, body):
    return [("POST", f"{REPO}/{path}", body)]


def delete(number):
    return [("DELETE", f"{REPO}/environments/gate/"
             f"deployment-branch-policies/{number}", None)]


def put_environment(name):
    return put(f"environments/{name}",
               {"deployment_branch_policy": MASTER_ONLY})


def add_master(name):
    return post(f"environments/{name}/deployment-branch-policies",
                {"name": "master", "type": "branch"})


PUT_RULESET = put("rulesets/7", RULESET)
PUT_VERSIONS = put("rulesets/8", VERSIONS)
PUT_ENVIRONMENT = put_environment("gate")
ADD_MASTER = add_master("gate")
MAY_USE = "environment gate, what may use it"


def in_repository(**fields):
    return lambda state: state["repository"].update(fields)


def in_ruleset(**fields):
    return lambda state: state["rulesets"][0].update(fields)


def in_analysis(name):
    return lambda state: state["repository"]["security_and_analysis"].update(
        {name: DISABLED})


def under(key, **fields):
    return lambda state: state[key].update(fields)


def switched_off(name):
    return lambda state: state.update({name: False})


def without_rule(kind):
    return in_ruleset(rules=[rule for rule in RULESET["rules"]
                             if rule["type"] != kind])


def in_versions(**fields):
    return lambda state: state["rulesets"][1].update(fields)


def versions_refs(include, exclude=()):
    return in_versions(conditions={"ref_name": {
        "include": include, "exclude": list(exclude)}})


def may_use(rules, *policies, name="gate"):
    return lambda state: state["environments"].update(
        {name: environment(name, rules, *policies)})


def without_environment(name):
    return lambda state: state["environments"].pop(name)


def policy(number, name, kind="branch"):
    return {"id": number, "name": name, "type": kind}


def merge_methods():
    return patch(allow_merge_commit=False, allow_squash_merge=True,
                 allow_rebase_merge=False)


def new_ruleset(ruleset=RULESET):
    return post("rulesets", ruleset)


# One setting each: how it differs, its name, and what puts it right.
CASES = {
    "no ruleset": (
        lambda state: state["rulesets"].pop(0),
        "ruleset master", new_ruleset()),
    "target": (
        in_ruleset(target="tag"), "ruleset master, target", PUT_RULESET),
    "disabled": (
        in_ruleset(enforcement="disabled"),
        "ruleset master, enforcement", PUT_RULESET),
    "exclude pattern": (
        in_ruleset(conditions={"ref_name": {
            "include": ["refs/heads/master"],
            "exclude": ["refs/heads/master"]}}),
        "ruleset master, conditions", PUT_RULESET),
    "no branch included": (
        in_ruleset(conditions={"ref_name": {"include": [], "exclude": []}}),
        "ruleset master, conditions", PUT_RULESET),
    "another branch included": (
        in_ruleset(conditions={"ref_name": {
            "include": ["refs/heads/main"], "exclude": []}}),
        "ruleset master, conditions", PUT_RULESET),
    **{name: (in_ruleset(bypass_actors=actors),
              "ruleset master, bypass_actors", PUT_RULESET)
       for name, actors in {
           "no bypass actor": [],
           "the owner instead of the App": [OWNER],
           "the owner too": [APP, OWNER],
           "another role too": [{**OWNER, "actor_id": 4}, APP],
           "another App": [{**APP, "actor_id": 1}],
           "App only by pull request": [
               {**APP, "bypass_mode": "pull_request"}]}.items()},
    **{f"no rule {kind}": (
        without_rule(kind), "ruleset master, rules", PUT_RULESET)
       for kind in ("update", "deletion", "non_fast_forward",
                    "required_linear_history")},
    "extra rule": (
        in_ruleset(rules=RULESET["rules"] + [{"type": "pull_request"}]),
        "ruleset master, rules", PUT_RULESET),
    "no ruleset versions": (
        lambda state: state["rulesets"].pop(1),
        "ruleset versions", new_ruleset(VERSIONS)),
    "versions for branches": (
        in_versions(target="branch"), "ruleset versions, target",
        PUT_VERSIONS),
    "versions only evaluated": (
        in_versions(enforcement="evaluate"), "ruleset versions, enforcement",
        PUT_VERSIONS),
    "not every version": (
        versions_refs(["refs/tags/v0.*"]), "ruleset versions, conditions",
        PUT_VERSIONS),
    "a version excluded": (
        versions_refs(["refs/tags/v*"], ["refs/tags/v1.0.0"]),
        "ruleset versions, conditions", PUT_VERSIONS),
    **{name: (in_versions(bypass_actors=actors),
              "ruleset versions, bypass_actors", PUT_VERSIONS)
       for name, actors in {
           "the deploy key can't pass": [],
           "the owner passes too": [DEPLOY_KEY, OWNER],
           "the App instead of the key": [APP]}.items()},
    **{f"versions without rule {kind}": (
        in_versions(rules=[rule for rule in VERSIONS["rules"]
                           if rule["type"] != kind]),
        "ruleset versions, rules", PUT_VERSIONS)
       for kind in ("creation", "update", "deletion")},
    "immutable releases off": (
        switched_off("immutable"), "immutable releases",
        put("immutable-releases")),
    "immutable releases not found": (
        lambda state: state.update(immutable=None), "immutable releases",
        put("immutable-releases")),
    "every branch may use the environment": (
        may_use(None), MAY_USE, PUT_ENVIRONMENT + ADD_MASTER),
    "protected branches may use the environment": (
        may_use({"protected_branches": True,
                 "custom_branch_policies": False}),
        MAY_USE, PUT_ENVIRONMENT + ADD_MASTER),
    "no policy": (may_use(MASTER_ONLY), MAY_USE, ADD_MASTER),
    "another branch only": (
        may_use(MASTER_ONLY, policy(12, "main")),
        MAY_USE, delete(12) + ADD_MASTER),
    "a tag named master only": (
        may_use(MASTER_ONLY, policy(12, "master", "tag")),
        MAY_USE, delete(12) + ADD_MASTER),
    "another branch too": (
        may_use(MASTER_ONLY, MASTER_POLICY, policy(12, "*")),
        MAY_USE, delete(12)),
    "tags too": (
        may_use(MASTER_ONLY, MASTER_POLICY, policy(12, "v*", "tag"),
                policy(13, "master", "tag")),
        MAY_USE, delete(12) + delete(13)),
    "no environment testpypi": (
        without_environment("testpypi"), "environment testpypi",
        put_environment("testpypi") + add_master("testpypi")),
    **{f"every branch may use {name}": (
        may_use(None, name=name), f"environment {name}, what may use it",
        put_environment(name) + add_master(name))
       for name in ("testpypi", "pypi")},
    "default branch": (
        in_repository(default_branch="main"), "default_branch",
        patch(default_branch="master")),
    "merge commits": (
        in_repository(allow_merge_commit=True), "allow_merge_commit",
        merge_methods()),
    "squash": (
        in_repository(allow_squash_merge=False), "allow_squash_merge",
        merge_methods()),
    "rebase": (
        in_repository(allow_rebase_merge=True), "allow_rebase_merge",
        merge_methods()),
    **{name: (in_repository(**{name: not wanted}), name,
              patch(**{name: wanted}))
       for name, wanted in {
           "allow_update_branch": False, "allow_auto_merge": False,
           "delete_branch_on_merge": True, "has_issues": True,
           "has_wiki": False, "has_projects": False}.items()},
    **{name: (in_analysis(name), name,
              patch(security_and_analysis={name: ENABLED}))
       for name in ("secret_scanning", "secret_scanning_push_protection")},
    "alerts": (
        switched_off("alerts"), "Dependabot alerts",
        put("vulnerability-alerts")),
    "security updates": (
        switched_off("fixes"), "Dependabot security updates",
        put("automated-security-fixes")),
    "private reports": (
        switched_off("private"), "private vulnerability reporting",
        put("private-vulnerability-reporting")),
    "token writes": (
        under("workflow", default_workflow_permissions="write"),
        "workflow token permissions",
        put("actions/permissions/workflow", {
            "default_workflow_permissions": "read",
            "can_approve_pull_request_reviews": False})),
    "workflows approve": (
        under("workflow", can_approve_pull_request_reviews=True),
        "workflows can approve pull requests",
        put("actions/permissions/workflow", {
            "default_workflow_permissions": "read",
            "can_approve_pull_request_reviews": False})),
    "pinning": (
        under("actions", sha_pinning_required=False),
        "actions pinned to a commit hash",
        put("actions/permissions", {
            "enabled": True, "allowed_actions": "all",
            "sha_pinning_required": True})),
    "forks": (
        under("forks", approval_policy="first_time_contributors"),
        "approval of workflows from forks",
        put("actions/permissions/fork-pr-contributor-approval",
            {"approval_policy": "all_external_contributors"})),
}


def check_apply_and_apply_again(where, change):
    where.mkdir()
    github = GitHub(where, copy.deepcopy(WANTED))
    state = github.state
    change(state)
    github.save(state)
    return github.run("--check"), github.run(), github.run()


@pytest.fixture(scope="module")
def case_runs(tmp_path_factory):
    """Each case's three runs. All are run side by side, since one after the
    other they take most of a minute."""
    where = tmp_path_factory.mktemp("cases")
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        futures = {
            case: pool.submit(check_apply_and_apply_again, where / str(number),
                              CASES[case][0])
            for number, case in enumerate(CASES)}
        return {case: future.result() for case, future in futures.items()}


@pytest.mark.parametrize("case", CASES)
def test_a_setting_that_differs_is_named_and_put_right(case_runs, case):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    # lobster-trace: TRLC_GUI_Process.Only_Gate_Changes_Master
    # lobster-trace: TRLC_GUI_Process.Pull_Request_Settings
    # lobster-trace: TRLC_GUI_Process.Protected_Keys
    # lobster-trace: TRLC_GUI_Process.Protected_Releases
    # lobster-trace: TRLC_GUI_Process.Restricted_Workflows
    # lobster-trace: TRLC_GUI_Process.Vulnerability_Handling
    # lobster-trace: TRLC_GUI_Process.Issues_Only
    _, name, writes = CASES[case]
    checked, done, again = case_runs[case]

    assert checked.returncode == 1, checked.stdout + checked.stderr
    line, = checked.stdout.splitlines()
    assert line.startswith(f"{name}: is ") and ", should be " in line
    assert checked.writes == []

    assert done.returncode == 0, done.stdout + done.stderr
    assert done.writes == writes
    assert f"changed: {name}\n" in done.stdout

    assert (again.returncode, again.writes) == (0, [])


def writes_without_bodies(done):
    return [(method, path.removeprefix(REPO))
            for method, path, _ in done.writes]


SECRET_LINE = (
    "secret GATE_APP_KEY in environment gate: is missing, should be present. "
    "The script can't set it. With the App's private key in key.pem, run: "
    "gh secret set GATE_APP_KEY --repo carby/trlc-gui --env gate < key.pem\n")
NEW_KEY = (
    "delete each deploy key there is (gh repo deploy-key list --repo "
    "carby/trlc-gui, then gh repo deploy-key delete ID --repo "
    "carby/trlc-gui), and in a new, empty directory outside the checkout run: "
    "ssh-keygen -q -t ed25519 "
    "-N '' -C release -f release_key && gh repo deploy-key add "
    "release_key.pub --repo carby/trlc-gui --allow-write --title release && "
    "gh secret set RELEASE_KEY --repo carby/trlc-gui --env pypi < "
    "release_key; rm release_key release_key.pub")
MAKE_KEY = f"The script can't set it. To make it, {NEW_KEY}\n"
NO_KEY_LINE = f'deploy keys: is [], should be ["can write"]. {MAKE_KEY}'
NO_RELEASE_SECRET_LINE = (
    "secret RELEASE_KEY in environment pypi: is missing, should be present. "
    f"{MAKE_KEY}")


def test_a_new_repository_is_set_up_with_the_merge_methods_first(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    # lobster-trace: TRLC_GUI_Process.Only_Gate_Changes_Master
    github.save(github_defaults())
    done = github.run()
    # All but the keys, which only the owner can make and put there.
    by_hand = [SECRET_LINE, NO_KEY_LINE, NO_RELEASE_SECRET_LINE]
    assert done.returncode == 1, done.stdout + done.stderr
    assert done.stdout.endswith(
        "".join(f"still differs: {line}" for line in by_hand))
    assert writes_without_bodies(done) == [
        ("PATCH", ""),
        ("POST", "/rulesets"),
        ("POST", "/rulesets"),
        ("PUT", "/vulnerability-alerts"),
        ("PUT", "/automated-security-fixes"),
        ("PUT", "/private-vulnerability-reporting"),
        ("PUT", "/immutable-releases"),
        ("PUT", "/actions/permissions"),
        ("PUT", "/actions/permissions/fork-pr-contributor-approval"),
        ("PUT", "/environments/gate"),
        ("POST", "/environments/gate/deployment-branch-policies"),
        ("PUT", "/environments/testpypi"),
        ("POST", "/environments/testpypi/deployment-branch-policies"),
        ("PUT", "/environments/pypi"),
        ("POST", "/environments/pypi/deployment-branch-policies"),
    ]
    assert [body for _, _, body in done.writes[1:3]] == [RULESET, VERSIONS]
    assert github.state["repository"] == WANTED["repository"]
    assert sorted(github.state["environments"]) == sorted(ENVIRONMENTS)

    github.save({**github.state, "secrets": WANTED["secrets"],
                 "keys": [KEY]})
    assert github.run("--check").returncode == 0


def test_the_earlier_settings_are_changed_for_the_hosted_gate(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    # lobster-trace: TRLC_GUI_Process.Only_Gate_Changes_Master
    state = github.state
    state["repository"].update(allow_merge_commit=True,
                               allow_squash_merge=False)
    state["rulesets"][0].update(EARLIER_RULESET)
    del state["environments"]["gate"]
    del state["secrets"]["gate"]
    github.save(state)

    checked = github.run("--check")
    assert checked.returncode == 1
    assert [line.split(": is ")[0] for line in checked.stdout.splitlines()
            ] == [
        "allow_merge_commit", "allow_squash_merge",
        "ruleset master, bypass_actors", "ruleset master, rules",
        "environment gate", "secret GATE_APP_KEY in environment gate"]
    assert "environment gate: is missing, should be present\n" in (
        checked.stdout)
    assert checked.writes == []

    done = github.run()
    assert done.returncode == 1, done.stdout + done.stderr
    assert done.writes == (
        merge_methods() + PUT_RULESET + PUT_ENVIRONMENT + ADD_MASTER)
    assert "changed: environment gate\n" in done.stdout


@pytest.mark.parametrize("secrets", [[], ["ANOTHER_KEY"]])
@pytest.mark.parametrize("name, line", [
    ("gate", SECRET_LINE), ("pypi", NO_RELEASE_SECRET_LINE)])
def test_a_missing_key_is_named_and_cannot_be_set(
        github, secrets, name, line):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    # lobster-trace: TRLC_GUI_Process.Protected_Keys
    state = github.state
    state["secrets"][name] = secrets
    github.save(state)
    checked = github.run("--check")
    assert (checked.returncode, checked.stdout, checked.writes) == (
        1, line, [])

    done = github.run()
    assert (done.returncode, done.writes) == (1, [])
    assert done.stdout == f"{line}still differs: {line}"


def test_a_missing_environment_pypi_is_made_without_its_key(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    # lobster-trace: TRLC_GUI_Process.Protected_Keys
    state = github.state
    del state["environments"]["pypi"], state["secrets"]["pypi"]
    github.save(state)
    done = github.run()
    assert done.returncode == 1, done.stdout + done.stderr
    assert done.writes == put_environment("pypi") + add_master("pypi")
    assert done.stdout.endswith(f"still differs: {NO_RELEASE_SECRET_LINE}")


@pytest.mark.parametrize("keys, found", [
    ([], "[]"),
    ([{**KEY, "read_only": True}], '["read only"]'),
    ([KEY, {**KEY, "id": 32}], '["can write", "can write"]'),
    ([KEY, {**KEY, "id": 32, "read_only": True}],
     '["can write", "read only"]'),
], ids=["none", "read only", "a second", "a second that only reads"])
def test_anything_but_one_deploy_key_that_can_write_is_named(
        github, keys, found):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    # lobster-trace: TRLC_GUI_Process.Version_Override
    # lobster-trace: TRLC_GUI_Process.Protected_Keys
    github.save({**github.state, "keys": keys})
    line = f'deploy keys: is {found}, should be ["can write"]. {MAKE_KEY}'
    checked = github.run("--check")
    assert (checked.returncode, checked.stdout, checked.writes) == (
        1, line, [])

    done = github.run()
    assert (done.returncode, done.writes) == (1, [])
    assert done.stdout == f"{line}still differs: {line}"


def in_repository_secrets(name):
    return lambda state: state["repository_secrets"].append(name)


def in_environment_secrets(environment, name):
    return lambda state: state["secrets"].setdefault(environment, []).append(
        name)


@pytest.mark.parametrize("change, line", [
    (in_repository_secrets("GATE_APP_KEY"),
     "secret GATE_APP_KEY outside the environment: is true, should be false. "
     "Workflows on every branch can read it there. Run: gh secret delete "
     "GATE_APP_KEY --repo carby/trlc-gui, and give the App a new key\n"),
    (in_repository_secrets("RELEASE_KEY"),
     "secret RELEASE_KEY outside the environment: is true, should be false. "
     "Workflows on every branch can read it there. Run: gh secret delete "
     f"RELEASE_KEY --repo carby/trlc-gui. Then {NEW_KEY}\n"),
    *((in_environment_secrets(name, "RELEASE_KEY"),
       f"secret RELEASE_KEY in environment {name}: is true, should be false. "
       "Only environment pypi may have it. Run: gh secret delete RELEASE_KEY "
       f"--repo carby/trlc-gui --env {name}. Then {NEW_KEY}\n")
      for name in ("gate", "testpypi")),
], ids=["app key", "release key", "release key in gate",
        "release key in testpypi"])
def test_a_key_that_others_can_read_is_named(github, change, line):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    # lobster-trace: TRLC_GUI_Process.Gate_Isolation
    # lobster-trace: TRLC_GUI_Process.Version_Override
    # lobster-trace: TRLC_GUI_Process.Protected_Keys
    state = github.state
    change(state)
    github.save(state)
    checked = github.run("--check")
    assert (checked.returncode, checked.stdout, checked.writes) == (
        1, line, [])

    done = github.run()
    assert (done.returncode, done.writes) == (1, [])
    assert done.stdout == f"{line}still differs: {line}"


@pytest.mark.parametrize("actor", [
    DEPLOY_KEY, {"actor_type": "DeployKey", "bypass_mode": "always"}])
def test_the_deploy_keys_null_id_may_be_left_out(github, actor):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    # lobster-trace: TRLC_GUI_Process.Protected_Releases
    state = github.state
    state["rulesets"][1]["bypass_actors"] = [actor]
    github.save(state)
    done = github.run("--check")
    assert done.returncode == 0, done.stdout + done.stderr


def test_security_updates_that_alerts_turned_on_are_left_alone(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    # lobster-trace: TRLC_GUI_Process.Vulnerability_Handling
    github.save({**github.state, "alerts": False, "fixes": False,
                 "alerts_bring_fixes": True})
    done = github.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.writes == put("vulnerability-alerts")


def test_parameters_that_github_adds_to_a_rule_are_no_difference(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    state = github.state
    state["rulesets"][0]["rules"] = [
        {**rule, "parameters": {"update_allows_fetch_and_merge": False}}
        for rule in RULESET["rules"]]
    github.save(state)
    done = github.run("--check")
    assert done.returncode == 0, done.stdout + done.stderr


def test_another_ruleset_is_left_alone(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    other = {"id": 3, "name": "tags", "target": "tag",
             "enforcement": "disabled", "rules": []}
    github.save({**github.state, "rulesets": [other]})
    done = github.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.writes == new_ruleset() + new_ruleset(VERSIONS)
    assert github.state["rulesets"][0] == other


@pytest.mark.parametrize("actions", [
    {"enabled": True, "allowed_actions": "selected"},
    {"enabled": False},
])
def test_whether_and_which_actions_run_is_sent_back(github, actions):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    # lobster-trace: TRLC_GUI_Process.Restricted_Workflows
    github.save({**github.state, "actions": {
        **actions, "sha_pinning_required": False}})
    done = github.run()
    assert done.returncode == 0, done.stdout + done.stderr
    assert done.writes == put(
        "actions/permissions", {**actions, "sha_pinning_required": True})


def nothing_changed(done, *words):
    assert done.returncode == 2, done.stdout + done.stderr
    assert done.writes == []
    for word in words:
        assert word in done.stderr


@pytest.mark.parametrize("args", [[], ["--check"]])
def test_without_gh_nothing_is_done(github, tmp_path, args):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    (tmp_path / "empty").mkdir()
    nothing_changed(github.run(*args, path=tmp_path / "empty"),
                    "isn't installed")


@pytest.mark.parametrize("args", [[], ["--check"]])
@pytest.mark.parametrize("change, words", [
    ({"logged_in": False}, "gh auth login"),
    ({"admin": False}, "admin of repos/carby/trlc-gui"),
])
def test_a_login_that_cannot_do_it_stops_the_script(
        github, change, words, args):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save({**github_defaults(), **change})
    nothing_changed(github.run(*args), words)


@pytest.mark.parametrize("args", [["--chek"], ["--che"], ["now"]])
def test_wrong_usage_stops_the_script(github, args):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save(github_defaults())
    nothing_changed(github.run(*args), "usage: scripts/setup-github")


def test_help_names_the_option(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    done = github.run("--help")
    assert (done.returncode, done.writes) == (0, [])
    assert "--check" in done.stdout


@pytest.mark.parametrize("request_, fault, words", [
    ("GET", 500, "GET repos/carby/trlc-gui failed with status 500"),
    ("GET rulesets?includes_parents=false", 403, "status 403"),
    ("GET rulesets/7", 404, "status 404"),
    ("GET vulnerability-alerts", "network", "error connecting"),
    ("GET automated-security-fixes", 500, "status 500"),
    ("GET private-vulnerability-reporting", 404, "status 404"),
    ("GET actions/permissions", "garbage", "JSONDecodeError"),
    ("GET environments/gate", 500, "status 500"),
    ("GET environments/gate/deployment-branch-policies?per_page=100", 404,
     "status 404"),
    ("GET environments/gate/secrets/GATE_APP_KEY", 403, "status 403"),
    ("GET rulesets/8", 500, "status 500"),
    ("GET immutable-releases", 403, "status 403"),
    ("GET keys?per_page=100", 404, "status 404"),
    ("GET environments/pypi/secrets/RELEASE_KEY", 403, "status 403"),
    ("GET actions/secrets/RELEASE_KEY", 403, "status 403"),
    ("GET environments/testpypi/secrets/RELEASE_KEY", 500, "status 500"),
])
def test_a_read_that_fails_is_not_a_difference(github, request_, fault, words):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save({**github.state, "fail": {request_: fault}})
    nothing_changed(github.run("--check"), words)
    nothing_changed(github.run(), words)


def test_a_write_that_fails_stops_the_script(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save({**github_defaults(), "fail": {"POST rulesets": 422}})
    done = github.run()
    assert done.returncode == 1
    assert ("POST repos/carby/trlc-gui/rulesets failed with status 422"
            in done.stderr)
    assert "may have taken effect" in done.stderr
    assert [method for method, _, _ in done.writes] == ["PATCH", "POST"]
    assert "changed: has_wiki\n" in done.stdout
    assert "changed: ruleset master" not in done.stdout


def test_a_first_write_without_an_answer_may_have_changed_something(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save({**github_defaults(), "fail": {"PATCH": "network"}})
    done = github.run()
    assert done.returncode == 1
    assert "PATCH repos/carby/trlc-gui failed" in done.stderr
    assert "may have taken effect" in done.stderr
    assert "changed:" not in done.stdout


@pytest.mark.parametrize("request_", [
    "GET automated-security-fixes", "GET private-vulnerability-reporting"])
def test_a_read_that_fails_after_a_write_exits_1(github, request_):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save({**github_defaults(), "fail": {request_: 500},
                 "fail_after_write": True})
    done = github.run()
    assert done.returncode == 1
    assert f"{request_.split()[1]} failed with status 500" in done.stderr
    assert "may have taken effect" in done.stderr


def test_a_write_that_does_not_stick_is_reported(github):
    # lobster-trace: TRLC_GUI_Process.Repository_Settings
    github.save({**github.state, "private": False,
                 "ignore": ["PUT private-vulnerability-reporting"]})
    done = github.run()
    assert done.returncode == 1
    assert ("still differs: private vulnerability reporting: is false, "
            "should be true\n") in done.stdout
    assert "All settings match" not in done.stdout
