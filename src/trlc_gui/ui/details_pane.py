"""The selected record's details: its type, name, source file and line, and
the value of every field (Record_Details).

A tk.Text, since ttk has no text widget. The user can select and copy the
text but not change it: the widget is disabled, which refuses every edit,
including pastes, and takefocus keeps it in the tab order, which Tk
otherwise skips for a disabled widget (Keyboard_Navigation).

Each field is a line with its name and value. A list puts each item, and a
tuple each of its fields, on a line of its own, indented under the field;
a line that wraps keeps its indent.

Each resolved reference is a link: in a reference field, a list, a tuple,
or a name in a markup string's [[...]]. A click on it calls on_follow with
the record's full name (Follow_References). An unresolved reference is
plain text, so it can't be followed: its name, then "(unresolved)" in
italics, so the mark doesn't rely on colour (Unresolved_References).

From the keyboard (Keyboard_Navigation), Tab and Shift+Tab move from link
to link, boxed and highlighted, and on to the next or previous widget past
the last or first; Enter follows the link (Follow_References). The keys
are bound on the widget, not on the tags, so they don't depend on how Tk
routes key events to tags.

Around a change of text size, the caller asks place() what is in view,
changes Tk's named fonts, calls rescale(), and once the new layout is done,
restore() (Zoom_Text).
"""

import tkinter as tk
import tkinter.font
import tkinter.ttk as ttk
from pathlib import Path
from typing import NamedTuple

from trlc_gui.model.project import (ListValue, MarkupValue, NullValue,
                                    ReferenceValue, TextValue, TupleValue)

INDENT = "    "
# An unresolved reference's colour: a dark red. It assumes a light
# background, as the link's blue does; the Text's is the system's, white
# with most Tk themes. The mark is in words, so a dark background makes it
# harder to read, never lost.
UNRESOLVED = "#a40000"
UNRESOLVED_MARK = " (unresolved)"
# Event.state bits.
SHIFT = 0x1
CONTROL = 0x4

class Chunk(NamedTuple):
    """A piece of the details' text, its Tk tags, and the full name of the
    record it links to, if it is a link: then it also gets the link tags."""
    text: str
    tags: tuple = ()
    target: str | None = None


class DetailsPane:
    """Shows one record, or nothing."""

    def __init__(self, parent, on_follow):
        self.on_follow = on_follow
        self.frame = ttk.Frame(parent)
        # highlightthickness: a visible focus ring on every platform, as a
        # disabled Text draws no insert cursor (Keyboard_Navigation).
        self.text = tk.Text(self.frame, state="disabled", takefocus=1,
                            highlightthickness=1,
                            wrap="word", width=1, height=1,
                            padx=6, pady=6, font="TkDefaultFont")
        scrollbar = ttk.Scrollbar(self.frame, orient="vertical",
                                  command=self.text.yview)
        self.text.configure(yscrollcommand=scrollbar.set)
        # The scrollbar first: when the window shrinks, the packer takes
        # space from what was packed last.
        scrollbar.pack(side="right", fill="y")
        self.text.pack(side="left", fill="both", expand=True)

        # The text's own Tk, not the default root's; and kept, since a
        # Font deletes its Tk font when it is garbage collected.
        self.font = tkinter.font.nametofont("TkDefaultFont", root=self.text)
        bold = self.font.copy()
        bold.configure(weight="bold")
        title = bold.copy()
        italic = self.font.copy()
        italic.configure(slant="italic")
        self.fonts = (bold, title, italic)
        self._size_fonts()
        self.text.tag_configure("title", font=title)
        self.text.tag_configure("label", font=bold)
        self.text.tag_configure("null", font=italic)
        self.text.tag_configure("unresolved", foreground=UNRESOLVED)
        self.text.tag_configure("unresolved-mark", foreground=UNRESOLVED,
                                font=italic)
        # Underlined as well as coloured, so a link doesn't rely on colour.
        self.text.tag_configure("link", foreground="blue", underline=True)
        # The link Tab moved to: boxed as well as highlighted, so it
        # doesn't rely on colour, and in the inactive selection's colour,
        # so it doesn't look like text selected to copy. Raised over the
        # link's own tags.
        self.text.tag_configure(
            "current-link", relief="solid", borderwidth=1,
            background=self.text.cget("inactiveselectbackground"))
        # Control+Tab, and Control+Shift+Tab, leave at once, past every
        # link, as they leave any Text. They match these virtual events
        # too, which win over a binding of their own, so the state says.
        for sequence, step in (("<<NextWindow>>", 1), ("<<PrevWindow>>", -1)):
            self.text.bind(sequence, lambda event, step=step: (
                self._leave(step) if event.state & CONTROL
                else self.next_link(step)))
        for key in ("<Return>", "<KP_Enter>"):
            self.text.bind(key, lambda event: self.follow_current())
        # Back in from another widget, Tab starts again at the first link,
        # Shift+Tab at the last.
        self.text.bind("<FocusOut>", lambda event: self.text.after_idle(
            self._forget_if_elsewhere), add="+")
        # The Text's own cursor, the I-beam, back when the mouse leaves a
        # link: "" would be the parent's, an arrow.
        self.idle_cursor = self.text.cget("cursor")
        self.text.tag_bind("link", "<Enter>",
                           lambda event: self.text.configure(cursor="hand2"))
        self.text.tag_bind(
            "link", "<Leave>",
            lambda event: self.text.configure(cursor=self.idle_cursor))
        self.text.tag_bind("link", "<Button-1>", self._press)
        # The second and third press of a double or triple click land on
        # the record a first click followed to: they follow nothing.
        for clicks in ("Double", "Triple"):
            self.text.tag_bind("link", f"<{clicks}-Button-1>",
                               lambda event: None)
        self.text.bind("<ButtonRelease-1>", self._release, add="+")
        self.margins = set()
        # (tag, full name) of each link, in the order shown.
        self.links = []
        # The link a press of the mouse button started on, or None.
        self.pressed = None
        # The index in links of the link Tab moved to, or None.
        self.current_link = None

    def show(self, record, directory):
        """Show record, its file relative to the project's directory."""
        self._replace(details(record, directory))

    def clear(self):
        self._replace([])

    def place(self):
        """What is in view, for restore(): the index of the top line,
        whether the current link is in view, and the links and the current
        link, to tell what has changed since. Asked before the fonts change,
        as it can't be told afterwards."""
        in_view = False
        if self.current_link is not None:
            tag, _ = self.links[self.current_link]
            in_view = self.text.bbox(f"{tag}.first") is not None
        return (self.text.index("@0,0"), in_view, self.links,
                self.current_link)

    def rescale(self, factor):
        """Follow TkDefaultFont to its new size. Nothing here is given in
        pixels, so factor isn't needed. The text isn't written again, so
        the current link and a selection stay."""
        self._size_fonts()
        for spaces in self.margins:
            self._set_indent(spaces)

    def restore(self, place):
        """Put the line that was at the top back there, as Tk alone would
        drift as the lines wrap anew; then the current link back into view,
        if it was in view or Tab has moved to it since
        (Keyboard_Navigation). Does nothing if another record is shown since
        place()."""
        top, link_was_in_view, links, link = place
        # A new list for each record shown.
        if links is not self.links:
            return
        self.text.yview(top)
        if self.current_link is not None and (link_was_in_view
                                              or self.current_link != link):
            tag, _ = self.links[self.current_link]
            self.text.see(f"{tag}.first")

    def _size_fonts(self):
        """Give the copies of the default font its size, the title 1.3
        times it, and the space below the title one line of the default
        font."""
        size = self.font.cget("size")
        bold, title, italic = self.fonts
        bold.configure(size=size)
        title.configure(size=round(size * 1.3))
        italic.configure(size=size)
        self.text.tag_configure("title",
                                spacing3=self.font.metrics("linespace"))

    def _set_indent(self, spaces):
        """Wrap lines indented by spaces that far in, at the font's size."""
        self.text.tag_configure(f"indent{spaces}",
                                lmargin2=self.font.measure(" " * spaces))

    def _replace(self, chunks):
        self.text.configure(state="normal")
        self.text.delete("1.0", "end")
        if self.links:
            self.text.tag_delete(*(tag for tag, _ in self.links))
        self.links = []
        self.pressed = None
        self._set_current(None)
        for text, tags, target in chunks:
            if target is not None:
                tag = f"link{len(self.links)}"
                self.links.append((tag, target))
                tags = tags + ("link", tag)
            self.text.insert("end", text, tags)
        self._keep_indents()
        self.text.configure(state="disabled")
        self.text.yview_moveto(0)

    def _keep_indents(self):
        """Wrap each indented line under its own start, not at the left."""
        lines = self.text.get("1.0", "end-1c").split("\n")
        for number, line in enumerate(lines, start=1):
            spaces = len(line) - len(line.lstrip(" "))
            if spaces:
                if spaces not in self.margins:
                    self.margins.add(spaces)
                    self._set_indent(spaces)
                self.text.tag_add(f"indent{spaces}", f"{number}.0",
                                  f"{number}.end")

    def _press(self, event):
        """Note the link a press starts on. Tk calls this for the
        character at the current mark, the one it found under the mouse.
        The Text's own press still runs after this: it gives the details
        the focus and starts a selection, as anywhere in them."""
        self.pressed = self.link_at("current")

    def _release(self, event):
        """Follow a link clicked: pressed and released on it, with no
        Shift or Control and no text selected by dragging, so the user
        can still select a link's text to copy it (Follow_References).
        By position: Tk doesn't move the current mark while a button is
        held."""
        pressed, self.pressed = self.pressed, None
        if (pressed is not None
                and not event.state & (SHIFT | CONTROL)
                and not self.text.tag_ranges("sel")
                and self.link_at(f"@{event.x},{event.y}") == pressed):
            self.on_follow(pressed)

    def next_link(self, step):
        """Move to the next link, step 1, or the previous, step -1, from
        the current one; from none, to the first or the last. Past either
        end, the focus moves on to the next or previous widget, as Tab
        does anywhere else. "break": Tk's own Tab must not run too."""
        if self.current_link is None:
            wanted = 0 if step > 0 else len(self.links) - 1
        else:
            wanted = self.current_link + step
        if 0 <= wanted < len(self.links):
            self._set_current(wanted)
            return "break"
        return self._leave(step)

    def _leave(self, step):
        """Move the focus on to the next widget, step 1, or the previous,
        step -1, forgetting the current link. Tk's tab order is a cycle, so
        there is always one: at worst the details themselves."""
        self._set_current(None)
        (self.text.tk_focusNext() if step > 0
         else self.text.tk_focusPrev()).focus_set()
        return "break"

    def _forget_if_elsewhere(self):
        """Forget the current link once the focus is on another widget of
        the window. Not when the window lost the focus, to another window
        ("" here), nor while a menu has it, as the File menu does from F10
        or Alt+F: the focus comes back to the details, and the link is
        still the one Tab moved to. By name, as focus_get() can't name a
        menu's clone."""
        focus = str(self.text.tk.call("focus"))
        if (focus and focus != str(self.text)
                and str(self.text.tk.call("winfo", "class", focus))
                != "Menu"):
            self._set_current(None)

    def follow_current(self):
        """Follow the link Tab moved to, if any (Follow_References). The
        details keep the focus, and show() resets the current link, so the
        next Tab moves to the first link of the record followed to."""
        if self.current_link is not None:
            self.on_follow(self.links[self.current_link][1])
        return "break"

    def _set_current(self, index):
        """Make links[index] the current link, highlighted and scrolled
        into view; None for none."""
        self.text.tag_remove("current-link", "1.0", "end")
        self.current_link = index
        if index is not None:
            tag, _ = self.links[index]
            self.text.tag_add("current-link", f"{tag}.first", f"{tag}.last")
            self.text.tag_raise("current-link")
            # The insert mark too, invisible in a disabled Text: the arrow
            # keys, Page Up and Page Down go on from here, and Shift+arrow
            # selects from here, instead of from the top.
            self.text.mark_set("insert", f"{tag}.first")
            self.text.see(f"{tag}.first")

    def link_at(self, index):
        """The full name the link at index leads to, or None."""
        tags = set(self.text.tag_names(index))
        for tag, target in self.links:
            if tag in tags:
                return target
        return None


def details(record, directory):
    """The text of record's details, as (text, tags) chunks."""
    try:
        file = Path(record.file).relative_to(directory)
    except ValueError:
        file = Path(record.file)
    chunks = [Chunk(record.fqn, ("title",)), Chunk("\n"),
              Chunk("Type: ", ("label",)), Chunk(record.type_name + "\n"),
              Chunk("Name: ", ("label",)), Chunk(record.name + "\n"),
              Chunk("File: ", ("label",)),
              Chunk(f"{file}, line {record.line}\n")]
    if record.checks_stopped:
        # Record_Checks_Stopped: trlc reports nothing after that point.
        chunks += [Chunk("Checks: ", ("label",)),
                   Chunk("stopped at a fatal error; any later checks were "
                         "not run\n")]
    chunks.append(Chunk("\n"))
    for field in record.fields:
        chunks += field_chunks(field, "")
    return chunks


def field_chunks(field, indent):
    return ([Chunk(indent + field.name + ": ", ("label",))]
            + value_chunks(field.value, indent))


def value_chunks(value, indent):
    """value after its field's name, ending its last line."""
    if isinstance(value, ListValue):
        if not value.items:
            return [Chunk("[]\n")]
        chunks = [Chunk("\n")]
        for item in value.items:
            chunks.append(Chunk(indent + INDENT + "- "))
            chunks += value_chunks(item, indent + INDENT)
        return chunks
    if isinstance(value, TupleValue):
        chunks = [Chunk(value.type_name + "\n")]
        for field in value.fields:
            chunks += field_chunks(field, indent + INDENT)
        return chunks
    if isinstance(value, NullValue):
        return [Chunk("null\n", ("null",))]
    if isinstance(value, ReferenceValue):
        return reference_chunks(value.target_fqn, value) + [Chunk("\n")]
    if isinstance(value, TextValue):
        return [Chunk(continued(value.text, indent) + "\n")]
    if isinstance(value, MarkupValue):
        return markup_chunks(value, indent) + [Chunk("\n")]
    raise TypeError(f"unexpected field value {type(value).__name__}")


def continued(text, indent):
    """text with its later lines lined up under the first."""
    return text.replace("\n", "\n" + indent + INDENT)


def reference_chunks(text, reference):
    """text, a link to reference's record if it resolved; otherwise
    plain, and marked unresolved (Unresolved_References)."""
    if reference.resolved:
        return [Chunk(text, target=reference.target_fqn)]
    return [Chunk(text, ("unresolved",)),
            Chunk(UNRESOLVED_MARK, ("unresolved-mark",))]


def markup_chunks(value, indent):
    """A markup string's text, with each name in its [[...]] a link to the
    reference it names: the model found where each name is (spans). With
    no spans, the text has no links, and its unresolved references, which
    can't be marked where they are, are listed after it."""
    if not value.spans:
        missing = [reference.target_fqn for reference in value.references
                   if not reference.resolved]
        chunks = [Chunk(continued(value.text, indent))]
        if missing:
            chunks.append(Chunk(f" (unresolved: {', '.join(missing)})",
                                ("unresolved-mark",)))
        return chunks
    chunks = []
    end = 0
    for (start, stop), reference in zip(value.spans, value.references):
        chunks.append(Chunk(continued(value.text[end:start], indent)))
        chunks += reference_chunks(
            continued(value.text[start:stop], indent), reference)
        end = stop
    chunks.append(Chunk(continued(value.text[end:], indent)))
    return [chunk for chunk in chunks if chunk.text]
