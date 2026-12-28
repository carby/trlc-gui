"""Requests to GitHub through gh, for the scripts in this folder.

gh does the login and the network, so that the scripts need only Python's
standard library, and their tests only a stand-in gh.
"""

import json
import os
import re
import subprocess

NEXT_PAGE = re.compile(
    r'^link:.*<https://api\.github\.com/([^>]+)>; *rel="next"',
    re.IGNORECASE | re.MULTILINE)

# A last line of a commit message such as Co-Authored-By: ...
TRAILER = re.compile(r"[A-Za-z0-9-]+[ \t]*:[ \t]*(?!//)\S")

_write_tried = False


class Failed(Exception):
    """With GitHub's status, if it answered."""
    def __init__(self, text, status=None):
        super().__init__(text)
        self.status = status


def write_tried():
    """Whether a request that isn't a GET has been made, successful or not."""
    return _write_tried


def request(method, path, body=None, may_be_absent=False, token=None):
    """One request. The response's headers as text, and its JSON: {} if it
    has none, or None for a 404 that may_be_absent allows. With a token, gh
    uses that instead of its own login."""
    global _write_tried
    name = f"{method} {path}"
    command = ["gh", "api", "--hostname", "github.com", "-i",
               "-X", method, path]
    if body is not None:
        command += ["--input", "-"]
    if method != "GET":
        _write_tried = True
    env = None if token is None else {**os.environ, "GH_TOKEN": token}
    try:
        done = subprocess.run(
            command, input="" if body is None else json.dumps(body),
            capture_output=True, encoding="utf-8", timeout=60, env=env)
    except FileNotFoundError:
        raise Failed("gh, the GitHub CLI, isn't installed") from None
    except subprocess.TimeoutExpired:
        raise Failed(f"{name}: gh didn't answer within a minute") from None
    # -i puts the status line and the headers before the body.
    head, _, text = done.stdout.partition("\n\n")
    words = head.split()
    if len(words) < 2 or not words[0].startswith("HTTP/"):
        raise Failed(f"{name} failed: {done.stderr.strip()}")
    status = int(words[1])
    if status == 404 and may_be_absent:
        return head, None
    if not 200 <= status < 300:
        raise Failed(f"{name} failed with status {status}: "
                     f"{done.stderr.strip()}", status)
    return head, json.loads(text) if text.strip() else {}


def api(method, path, body=None, may_be_absent=False, token=None):
    """The JSON of one request, as request() gives it."""
    return request(method, path, body, may_be_absent, token)[1]


def pages(path, key=None):
    """Everything in a list that GitHub gives in pages. With a key, each page
    is an object that has its part of the list there.

    The next page is the one that GitHub names in the Link header. Counting
    pages doesn't work everywhere: a repository's activity ignores the number
    and would give the first page for ever."""
    items = []
    path += ("&" if "?" in path else "?") + "per_page=100"
    while path:
        head, page = request("GET", path)
        items += page if key is None else page[key]
        found = NEXT_PAGE.search(head)
        path = found and found[1]
    return items


def commit_message(description, number, release=None):
    """The message below the title of the commit that a pull request becomes:
    its description, the part of the version if a line is to be added for it,
    and its number, which GitHub turns into a link. They join any trailers at
    the end, since those only count in the last paragraph."""
    text = description.replace("\r\n", "\n").strip("\n").rstrip()
    last = re.split(r"\n[ \t]*\n", text)[-1]
    joins = all(map(TRAILER.match, last.split("\n")))
    added = "" if release is None else f"Release: {release}\n"
    return (text + ("\n" if joins else "\n\n") + added
            + f"Pull-request: #{number}")
