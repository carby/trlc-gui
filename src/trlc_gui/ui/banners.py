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
    def __init__(self, parent):
        style = ttk.Style(parent)
        style.configure("Banner.TFrame", background=BACKGROUND)
        style.configure("Banner.TLabel", background=BACKGROUND,
                        foreground=FOREGROUND)
        self.frame = ttk.Frame(parent, style="Banner.TFrame", padding=(8, 4))
        # Starts with a line of text, so the window's minimum counts the
        # banner at its height before it is ever shown.
        self.label = ttk.Label(self.frame, style="Banner.TLabel",
                               text=HEADLINES[ChecksStatus.NOT_RUN],
                               anchor="w")
        self.label.pack(fill="x")

    def show(self, status, cause, directory):
        """Say that the checks didn't run or didn't finish, and why;
        hide the banner when they completed."""
        if status is ChecksStatus.COMPLETE:
            self.hide()
            return
        self.label.configure(text=text(status, cause, directory))
        if not self.frame.winfo_ismapped():
            self.frame.pack(fill="x")

    def hide(self):
        self.frame.pack_forget()


def text(status, cause, directory):
    """The banner's text: the headline, then the error that caused it, on
    one line, as the diagnostics list it."""
    if cause is None:
        return f"{HEADLINES[status]}."
    try:
        file = str(Path(cause.file).relative_to(directory))
    except ValueError:
        file = cause.file
    where = file if cause.line is None else f"{file}:{cause.line}"
    message = " ".join(cause.message.splitlines())
    return f"{HEADLINES[status]}, because of this {cause.kind.value}: " \
        f"{where}: {message}"
