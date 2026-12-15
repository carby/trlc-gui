"""The banners above the panes: each says something about the whole
project, and shows only while it has something to say.

ChecksBanner says when trlc didn't run the user-defined checks, or didn't
finish them, and names the error that caused it (Checks_Not_Run). Without
it, a project with no check messages would look as if every record
passed. StaleBanner comes with prompt-reload-on-change.
"""

import tkinter.ttk as ttk
from pathlib import Path

from trlc_gui.model.project import ChecksStatus

# Fixed colours, not the theme's: a banner must stand out in every theme,
# light or dark, and this pair is readable on its own.
BACKGROUND = "#fff4ce"
FOREGROUND = "#3b2f00"

HEADLINES = {
    ChecksStatus.NOT_RUN: "Checks were not run",
    ChecksStatus.STOPPED: "Not all checks were run",
}


class ChecksBanner:
    def __init__(self, parent, on_click=None):
        """on_click() is called when the user clicks the banner: App shows
        the error it names in the diagnostics, where a message too long
        for the banner's one line can be read in full."""
        style = ttk.Style(parent)
        style.configure("Banner.TFrame", background=BACKGROUND)
        style.configure("Banner.TLabel", background=BACKGROUND,
                        foreground=FOREGROUND)
        self.frame = ttk.Frame(parent, style="Banner.TFrame", padding=(8, 4))
        # Starts with a line of text, so the window's minimum counts the
        # banner at its height before it is ever shown.
        # width=1: a long message is cut at the window's edge, rather than
        # making the window ask to be wider.
        self.label = ttk.Label(self.frame, style="Banner.TLabel",
                               text=HEADLINES[ChecksStatus.NOT_RUN],
                               anchor="w", width=1, cursor="hand2")
        self.label.pack(fill="x")
        if on_click is not None:
            for widget in (self.frame, self.label):
                widget.bind("<Button-1>", lambda event: on_click())

    def show(self, status, cause, directory):
        """Say that the checks didn't run or didn't finish, and why;
        hide the banner when they completed."""
        if status is ChecksStatus.COMPLETE:
            self.hide()
            return
        self.label.configure(text=text(status, cause, directory))
        if not self.frame.winfo_ismapped():
            # StaleBanner, when it comes, must keep a fixed place beside
            # this one, not the order the two were first shown in.
            self.frame.pack(fill="x")

    def hide(self):
        self.frame.pack_forget()


def text(status, cause, directory):
    """The banner's text: the headline, then the error that caused it, on
    one line, as the diagnostics list it."""
    if cause is None:
        return f"{HEADLINES[status]}."
    message = " ".join(cause.message.splitlines())
    if Path(cause.file) == Path(directory):
        # About the whole project, such as a missing directory or trlc
        # failing with no location: the message says which.
        where = ""
    else:
        file = cause.shown_file(directory)
        where = file if cause.line is None else f"{file}:{cause.line}"
        where += ": "
    return f"{HEADLINES[status]}, because of this {cause.kind.value}: " \
        f"{where}{message}"
