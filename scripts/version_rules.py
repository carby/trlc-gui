"""Which part of the version a change raises (Semantic_Version,
Version_Override). The design is in docs/process/merge-gate.md.

Only decisions on text, with no requests, for the merge gate, the release
and scripts/squash-and-push. The text is from a pull request, so it is only
read.
"""

import re

from traceability import PENDING

PARTS = ("major", "minor", "patch")
# The start of a line that means to be a Release line.
STARTS = re.compile(r"release\s*:")
# What can hide or imitate a requirement in a TRLC file.
NOT_CODE = re.compile(
    r'"""[\s\S]*?"""|\'\'\'[\s\S]*?\'\'\''  # text over several lines
    r'|"(?:\\"|[^"\n])*"'                   # text
    r"|//[^\n]*|/\*[\s\S]*?(?:\*/|\Z)")     # comments
REQUIREMENT = re.compile(
    r"(?<![\w.])(?:TRLC_GUI\.)?Requirement\s+(\w+)\s*\{")
# A release's tag, vX.Y.Z with no leading zeros.
TAG = re.compile(r"v(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)")
# How many requirements of a kind are named.
NAMED = 5
# What GitHub looks for in a commit message as a reason to skip workflows.
SKIPS = re.compile(
    r"\[(?:skip ci|ci skip|no ci|skip actions|actions skip)\]|^skip-checks:",
    re.IGNORECASE | re.MULTILINE)


class WrongLine(Exception):
    """A Release line that can't be followed, told to its author."""


class Unclear(Exception):
    """Why the part can't be calculated."""


def asked_for(text):
    """The part that the Release lines of a commit message ask for, or None."""
    asked = None
    for line in text.splitlines():
        # A mistyped line is refused rather than passed over in silence.
        if not STARTS.match(line.strip().lower()):
            continue
        part = next((part for part in PARTS
                     if line.rstrip() == f"Release: {part}"), None)
        if part is None:
            # It goes into a comment, between backticks, and into the log,
            # where GitHub's runner takes ##[...] anywhere for a command.
            quoted = line.rstrip()[:80].replace("`", "").replace(
                "##[", "## [")
            raise WrongLine(
                f"`{quoted}` isn't a valid Release line. Write `Release: "
                "major`, `Release: minor` or `Release: patch`, with nothing "
                "before or after it, or start no line with `Release:`.")
        if asked not in (None, part):
            raise WrongLine(f"Two Release lines differ: `Release: {asked}` "
                            f"and `Release: {part}`. Keep one of them.")
        asked = part
    return asked


def skips_workflows(title, description):
    """Why the commit that they would make couldn't be delivered, or None
    (Delivery_Pipeline)."""
    found = SKIPS.search(f"{title}\n\n{description}")
    if found is None:
        return None
    return (f"The title or the description has `{found[0]}`, which makes "
            "GitHub skip workflows: nothing would be delivered. Take it out, "
            "and start again.")


def requirements(text):
    """The names of the requirements in the text of gui.trlc."""
    return set(REQUIREMENT.findall(NOT_CODE.sub("\n", text)))


def waiting(items):
    """The product requirements that open items say to implement."""
    return {name.removeprefix("TRLC_GUI.")
            for item in items for name in PENDING.findall(item)
            if name.startswith("TRLC_GUI.")}


def listed(names):
    """The names, as far as a comment has room for them."""
    names = sorted(names)
    text = ", ".join(f"`{name}`" for name in names[:NAMED])
    if len(names) > NAMED:
        text += f" and {len(names) - NAMED} more"
    return text


def calculate(before, after, stable):
    """The part, and the reason for it. before and after are each the text of
    gui.trlc and the texts of the open items. stable says whether 1.0.0 is
    out."""
    (text_before, items_before), (text_after, items_after) = before, after
    if text_after is None:
        raise Unclear("the commit has no requirements/gui.trlc")
    there_before = requirements(text_before)
    there_after = requirements(text_after)
    gone = there_before - there_after
    unsure = gone & waiting(items_before)
    if unsure:
        raise Unclear(f"the change removes {listed(unsure)}, which an open "
                      "item named, so it may never have been implemented")
    new = ((there_after - waiting(items_after))
           - (there_before - waiting(items_before)))

    reason = []
    if gone:
        since = "" if stable else ", before 1.0.0"
        reason.append(f"removes {listed(gone)}{since}")
    if new:
        reason.append(f"implements {listed(new)}")
    if gone and stable:
        part = "major"
    elif gone or new:
        part = "minor"
    else:
        part = "patch"
    return part, ("; ".join(reason)
                  or "no product requirement implemented or removed")


def is_stable(tags):
    """Whether 1.0.0 or a later release is among the tags."""
    return any(TAG.fullmatch(tag) and not tag.startswith("v0.")
               for tag in tags)


def numbers(tag):
    """X, Y and Z of a release's tag, so that 10 is higher than 9."""
    return [int(number) for number in TAG.fullmatch(tag).groups()]


def newest(tags):
    """The highest release's tag among the tags, or None."""
    return max(filter(TAG.fullmatch, tags), key=numbers, default=None)


def next_version(tag, messages):
    """The version after the tag's, raised as the commit messages since it
    ask. One without a Release line is a patch (Semantic_Version)."""
    if tag is None:
        return "0.1.0"
    # PARTS has the highest first.
    raised = min((PARTS.index(asked_for(message) or "patch")
                  for message in messages), default=PARTS.index("patch"))
    version = numbers(tag)
    version[raised:] = [version[raised] + 1] + [0] * (2 - raised)
    return ".".join(map(str, version))
