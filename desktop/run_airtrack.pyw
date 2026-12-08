"""Double-click / autostart launcher (no console window when run by pythonw).

Any crash is written to %APPDATA%\\MagicTracker\\airtrack.log and shown in a dialog,
because pythonw has no console to print errors to.
"""
import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _report(exc_text: str) -> None:
    try:
        from airtrack.config.settings import config_dir

        d = config_dir()
        d.mkdir(parents=True, exist_ok=True)
        (d / "airtrack.log").write_text(exc_text, encoding="utf-8")
        where = str(d / "airtrack.log")
    except Exception:
        where = "(could not write log)"
    try:
        import tkinter
        from tkinter import messagebox

        r = tkinter.Tk()
        r.withdraw()
        messagebox.showerror("MagicTracker crashed", f"{exc_text.splitlines()[-1]}\n\nDetails: {where}")
        r.destroy()
    except Exception:
        pass


if __name__ == "__main__":
    try:
        from airtrack.__main__ import main

        sys.exit(main())
    except SystemExit:
        raise
    except BaseException:
        _report(traceback.format_exc())
        sys.exit(1)
