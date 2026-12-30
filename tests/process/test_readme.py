"""README.md, the guide for new users (Getting_Started_Guide) and for
developers (Developer_Guide): what can be checked without running its commands.
The rest is reviewed and tried."""

import re

from conftest import (PYPI_COMMANDS, README_INSTALL, README_INSTALL_SECTION,
                      README_INSTALL_SYSTEM, README_PREPARE,
                      README_PROBLEMS_SECTION, README_UNINSTALL,
                      README_UPGRADE, ROOT)

# The parts that may name a distribution.
DEVELOPERS_SECTION = "For developers"
MAY_NAME_DISTRIBUTIONS = {README_PROBLEMS_SECTION, DEVELOPERS_SECTION}


def sections():
    """README.md's lines by "## " heading, the part above the first one
    under "". A line in a code block is never a heading."""
    parts = {"": []}
    heading, fenced = "", False
    for line in (ROOT / "README.md").read_text().splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced and line.startswith("## "):
            heading = line[3:]
            parts[heading] = []
        parts[heading].append(line)
    return parts


def prose():
    """README.md without its code blocks."""
    lines, fenced = [], False
    for line in (ROOT / "README.md").read_text().splitlines():
        if line.lstrip().startswith("```"):
            fenced = not fenced
        elif not fenced:
            lines.append(line)
    return "\n".join(lines)


def anchor(heading):
    """The anchor of a heading, as GitHub makes it."""
    return "#" + re.sub(r"[^\w\- ]", "", heading.lower()).replace(" ", "-")


def bash_lines(lines):
    """The lines inside the bash blocks among lines, in order."""
    commands = []
    language = None
    for line in map(str.strip, lines):
        if line.startswith("```"):
            language = line[3:] if language is None else None
        elif language == "bash":
            commands.append(line)
    return commands


def test_the_install_section_gives_the_commands():
    # lobster-trace: TRLC_GUI_Process.Getting_Started_Guide
    # lobster-trace: TRLC_GUI_Process.Install_From_PyPI
    commands = bash_lines(sections()[README_INSTALL_SECTION])
    # These and no others, so none that names a Python version.
    assert sorted(commands) == sorted(
        command for way in PYPI_COMMANDS.values() for command in way.values())


def test_no_command_for_users_names_a_python_version():
    # lobster-trace: TRLC_GUI_Process.Install_From_PyPI
    # The known problems have commands too.
    named = [command for heading, lines in sections().items()
             if heading != DEVELOPERS_SECTION
             for command in bash_lines(lines)
             if re.search(r"\b3\.\d+", command)]
    assert named == []


def test_developers_get_the_commands_for_a_clone():
    # lobster-trace: TRLC_GUI_Process.Developer_Guide
    commands = bash_lines(sections()[DEVELOPERS_SECTION])
    for command in (README_PREPARE, README_INSTALL, README_INSTALL_SYSTEM,
                    README_UPGRADE, README_UNINSTALL):
        assert command in commands
    # uv's Python is brought up to date before trlc-gui goes on it.
    assert commands.index(README_PREPARE) < commands.index(README_INSTALL)


def test_distributions_are_named_only_with_problems_and_for_developers():
    # lobster-trace: TRLC_GUI_Process.Getting_Started_Guide
    parts = sections()
    # A renamed heading would otherwise leave its section unchecked, or
    # checked when it may name them.
    assert MAY_NAME_DISTRIBUTIONS | {README_INSTALL_SECTION} <= set(parts)
    named = [line for heading, lines in parts.items()
             if heading not in MAY_NAME_DISTRIBUTIONS
             for line in lines
             if re.search(r"\b(Debian|Ubuntu|Fedora)\b", line, re.IGNORECASE)]
    assert named == []


def test_the_sections_that_the_applications_messages_name_are_there():
    # lobster-trace: TRLC_GUI.Missing_Tkinter_Hint
    # lobster-trace: TRLC_GUI.Missing_Fonts_Hint
    # tests/test_cli.py holds the messages to the same names.
    assert {README_INSTALL_SECTION, README_PROBLEMS_SECTION} <= set(
        sections())


def test_every_link_works_on_pypis_page_too():
    # lobster-trace: TRLC_GUI_Process.Package_Contents
    # PyPI has none of the repository's other files. The text is searched as
    # one, as a link can wrap over two lines.
    text = prose()
    targets = re.findall(r"\]\(\s*([^)\s]*)", text)
    targets += re.findall(r"^ *\[[^\]]+\]:\s*(\S+)", text, re.MULTILINE)
    targets += re.findall(r"""\b(?:href|src)\s*=\s*["']?([^"'\s>]*)""", text)
    anchors = {anchor(heading) for heading in
               re.findall(r"^#+ (.+)$", text, re.MULTILINE)}
    assert targets
    assert [target for target in targets
            if not target.startswith("https://")
            and target not in anchors] == []
