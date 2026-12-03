"""Throwaway GUI program for the close tests: it logs the close requests it gets.

usage: close_probe.py <logfile> <exit|ignore>

It opens two top-level windows. The second one is always-on-top, which
puts it first in z-order, like the tooltip window some applications keep
next to their main window. With "exit" a close request to the main window
ends the program; with "ignore" both windows only log the request.
The program ends by itself after 60 seconds.
"""

from __future__ import annotations

import os
import sys
import tkinter as tk


def main() -> None:
    log_path, mode = sys.argv[1], sys.argv[2]

    def note(text: str) -> None:
        with open(log_path, "a", encoding="utf-8") as handle:
            handle.write(text + "\n")

    root = tk.Tk()
    root.title("close-probe main")
    root.geometry("260x80+60+60")
    second = tk.Toplevel(root)
    second.title("close-probe second")
    second.geometry("260x80+360+60")
    second.attributes("-topmost", True)

    def main_asked() -> None:
        note("close main")
        if mode == "exit":
            root.destroy()

    root.protocol("WM_DELETE_WINDOW", main_asked)
    second.protocol("WM_DELETE_WINDOW", lambda: note("close second"))

    root.update()  # both windows are on screen before "ready" is reported
    root.after(200, lambda: note(f"ready {os.getpid()}"))
    root.after(60_000, root.destroy)
    root.mainloop()


if __name__ == "__main__":
    main()
