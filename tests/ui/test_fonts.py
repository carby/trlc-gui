"""The window's fonts (Smooth_Fonts): Tk's font system, and the family of
every font in use. Needs a display: see tk_root.

Smoothing itself can't be read from Tk. The font system Xft is what draws
smoothly, and a screenshot is looked at by eye.
"""

import os
import subprocess
import sys
import tkinter
import tkinter.font
import tkinter.ttk as ttk
from xml.sax.saxutils import escape

from conftest import FakeWatcher, wait_for_load

from trlc_gui.model.background import BackgroundLoader
from trlc_gui.ui.app import App

# Each project to show, with a record whose details have text and tags.
SHOWN = (("lint_issues", "Lint.One"), ("all_value_kinds", "Values.Every"))


def walk(widget):
    yield widget
    for child in widget.winfo_children():
        yield from walk(child)


def fonts_in_use(root):
    """{where: font} for everything that can draw text under root. A
    font of "" inherits one that is listed itself."""
    style = ttk.Style(root)
    fonts = {}
    for widget in walk(root):
        name = f"{widget.winfo_class()} {widget}"
        if "font" in widget.keys():
            fonts[name] = widget.cget("font")
        if isinstance(widget, ttk.Widget):
            used = str(widget.cget("style")) or widget.winfo_class()
            fonts[f"{name} style {used}"] = style.lookup(used, "font")
        if isinstance(widget, ttk.Treeview):
            used = str(widget.cget("style")) or "Treeview"
            fonts[f"{name} heading"] = style.lookup(f"{used}.Heading", "font")
            for tag in root.tk.splitlist(
                    root.tk.call(widget, "tag", "names")):
                fonts[f"{name} tag {tag}"] = widget.tag_configure(tag, "font")
        if isinstance(widget, tkinter.Text):
            for tag in widget.tag_names():
                fonts[f"{name} tag {tag}"] = widget.tag_cget(tag, "font")
        if (isinstance(widget, tkinter.Menu)
                and widget.index("end") is not None):
            for entry in range(widget.index("end") + 1):
                if widget.type(entry) not in ("separator", "tearoff"):
                    fonts[f"{name} entry {entry}"] = widget.entrycget(
                        entry, "font")
    # Tk's own, which its file dialog uses too. TkFixedFont is monospaced
    # and nothing here uses it.
    for font in tkinter.font.names(root):
        if font.startswith("Tk") and font != "TkFixedFont":
            fonts[font] = font
    # The values as Tk gave them: a font can be a list, not only a name.
    return {where: font for where, font in fonts.items() if str(font)}


def sans_serif_families():
    """The names fontconfig gives the family it uses for sans-serif."""
    # A plain "-" would start a size, and ask for "sans".
    out = subprocess.run(
        ["fc-match", "-f", "%{family}", r"sans\-serif"],
        check=True, capture_output=True, text=True).stdout
    return out.split(",")


def test_tk_draws_text_with_xft(tk_root):
    # lobster-trace: TRLC_GUI.Smooth_Fonts
    # lobster-trace: TRLC_GUI.Python_With_Tk
    # Without Xft, Tk draws only unsmoothed X core fonts.
    assert tk_root.tk.call("::tk::pkgconfig", "get", "fontsystem") == "xft"


def test_every_font_in_use_is_fontconfigs_sans_serif(tk_root, project):
    # lobster-trace: TRLC_GUI.Smooth_Fonts
    expected = sans_serif_families()
    app = App(tk_root, BackgroundLoader(), FakeWatcher())
    wrong = {}
    for name, fqn in SHOWN:
        app.load(project(name))
        wait_for_load(app)
        app.show_record(fqn)
        tk_root.update()
        # What has tags of its own is there to be looked at.
        assert app.current == fqn and app.details.text.get("1.0", "end-1c")
        if name == "lint_issues":
            assert app.diagnostics.tree.get_children("")
        for where, font in fonts_in_use(tk_root).items():
            family = tk_root.tk.call("font", "actual", font, "-family")
            if family not in expected:
                wrong[f"{name}: {where}"] = family
    assert not wrong, f"not {expected}:\n" + "\n".join(
        f"  {where}: {family}" for where, family in wrong.items())


def line_heights(root):
    """{where: the height of a line} in each font in use under root."""
    return {where: int(root.tk.call("font", "metrics", font, "-linespace"))
            for where, font in fonts_in_use(root).items()}


def test_zooming_makes_every_font_larger_in_the_same_family(
        tk_root, project, monkeypatch):
    # lobster-trace: TRLC_GUI.Zoom_Text
    # lobster-trace: TRLC_GUI.Smooth_Fonts
    # A screen with room for this size, whatever this one is.
    monkeypatch.setattr(tk_root, "winfo_screenwidth", lambda: 10_000)
    monkeypatch.setattr(tk_root, "winfo_screenheight", lambda: 10_000)
    app = App(tk_root, BackgroundLoader(), FakeWatcher())
    app.load(project("lint_issues"))
    wait_for_load(app)
    app.show_record("Lint.One")
    tk_root.update()
    before = line_heights(tk_root)
    while app.text_size.factor < 2:
        app.zoom(1)
    tk_root.update()
    after = line_heights(tk_root)
    assert after.keys() == before.keys()
    assert not [where for where in after if after[where] <= before[where]]
    expected = sans_serif_families()
    assert not {where: font for where, font in fonts_in_use(tk_root).items()
                if tk_root.tk.call("font", "actual", font,
                                   "-family") not in expected}


def prefer(family, path):
    """Write a fontconfig file at path: the system's, but with family for
    sans-serif. Returns the environment that makes fontconfig read it."""
    # Before the system's rules, and only where sans-serif is what is asked
    # for: they add it as a fallback to other families, which must stay.
    path.write_text(
        '<?xml version="1.0"?>\n'
        '<!DOCTYPE fontconfig SYSTEM "urn:fontconfig:fonts.dtd">\n'
        "<fontconfig>\n"
        '  <match target="pattern">\n'
        '    <test name="family" qual="first">\n'
        "      <string>sans-serif</string>\n"
        "    </test>\n"
        '    <edit name="family" mode="prepend_first" binding="strong">\n'
        f"      <string>{escape(family)}</string>\n"
        "    </edit>\n"
        "  </match>\n"
        "  <include>/etc/fonts/fonts.conf</include>\n"
        "</fontconfig>\n")
    return {**os.environ, "FONTCONFIG_FILE": str(path)}


def another_sans_serif(path):
    """An environment in which fontconfig gives another installed font for
    sans-serif than it does now. Fails the test if there is none."""
    default = sans_serif_families()
    listed = subprocess.run(
        ["fc-list", "-f", "%{family}\n", ":lang=en:scalable=true"],
        check=True, capture_output=True, text=True).stdout
    for family in sorted({line.split(",")[0] for line in listed.split("\n")}):
        if not family or family in default:
            continue
        env = prefer(family, path)
        given = subprocess.run(
            ["fc-match", "-f", "%{family}", r"sans\-serif"],
            env=env, check=True, capture_output=True, text=True).stdout
        if family in given.split(","):
            return env
    raise AssertionError(f"no second font installed, only {default}")


def test_the_fonts_follow_another_sans_serif(tk_root, tmp_path):
    # lobster-trace: TRLC_GUI.Smooth_Fonts
    # So that a hard-coded font can't pass by being this machine's default:
    # the test above again, in a process where fontconfig's answer is
    # another. tk_root only makes this test need a display.
    env = another_sans_serif(tmp_path / "fonts.conf")
    check = f"{__file__}::test_every_font_in_use_is_fontconfigs_sans_serif"
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
         f"--basetemp={tmp_path / 'pytest'}", check],
        env=env, capture_output=True, text=True, timeout=60)
    assert result.returncode == 0 and "1 passed" in result.stdout, (
        result.stdout + result.stderr)
