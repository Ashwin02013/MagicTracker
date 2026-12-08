"""MagicTracker desktop entry point.

    python -m airtrack                 # GUI + tray
    python -m airtrack --no-gui        # headless, prints an ASCII QR code
"""
from __future__ import annotations

import argparse
import queue
import signal
import sys
import time
from pathlib import Path

from . import __version__
from .config.settings import load_settings, save_settings
from .input.backend import get_backend
from .input.linuxuinput import InputUnavailable
from .pairing.qr import ascii_qr, build_pairing_url
from .server.app import AirTrackServer, ServerThread
from .server.netinfo import resolve_host

DEFAULT_WEB = Path(__file__).resolve().parent / "web"


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="airtrack", description="MagicTracker wireless trackpad companion")
    ap.add_argument("--port", type=int, help="TCP port (default 8765, saved in config)")
    ap.add_argument("--no-gui", action="store_true", help="run headless and print a QR code")
    ap.add_argument("--minimized", action="store_true", help="start hidden in the system tray")
    ap.add_argument("--regen-token", action="store_true", help="invalidate all pairing links")
    ap.add_argument("--web-dir", type=Path, default=DEFAULT_WEB, help="built mobile web app folder")
    ap.add_argument("--version", action="version", version=f"airtrack {__version__}")
    args = ap.parse_args(argv)

    settings = load_settings()
    if args.port:
        if not 1024 <= args.port <= 65535:
            ap.error("--port must be between 1024 and 65535")
        settings.port = args.port
    if args.regen_token:
        settings.regenerate_token()
    save_settings(settings)

    events: "queue.Queue" = queue.Queue()
    try:
        backend = get_backend(dry_run_echo=args.no_gui)
    except InputUnavailable as exc:
        _fatal(str(exc), args.no_gui)
        return 1
    server = AirTrackServer(settings, backend, args.web_dir, on_event=lambda k, d: events.put((k, d)))
    server.require_approval = not args.no_gui  # a window is there to ask; headless mode auto-accepts
    thread = ServerThread(server)
    try:
        thread.start()
    except OSError as exc:
        msg = f"Could not start on port {settings.port}: {exc}\nIs MagicTracker already running?"
        _fatal(msg, args.no_gui)
        return 1

    if args.no_gui:
        ip = resolve_host(settings.host_ip)
        url = build_pairing_url(ip, server.port, settings.token)
        print(ascii_qr(url))
        print(f"MagicTracker {__version__} listening on {ip}:{server.port}")
        print(f"Pairing link: {url}")
        signal.signal(signal.SIGINT, lambda *_: (_ for _ in ()).throw(KeyboardInterrupt))
        try:
            while True:
                try:
                    kind, data = events.get(timeout=0.5)
                    if kind == "log":
                        print(time.strftime("%H:%M:%S"), data)
                except queue.Empty:
                    pass
        except KeyboardInterrupt:
            pass
        finally:
            thread.stop()
        return 0

    from .ui.app import DesktopApp

    app = DesktopApp(settings, server, thread, events, minimized=args.minimized or settings.start_minimized)
    try:
        app.run()
    finally:
        thread.stop()
    return 0


def _fatal(msg: str, headless: bool) -> None:
    if headless:
        print(msg, file=sys.stderr)
        return
    try:
        import tkinter
        from tkinter import messagebox

        r = tkinter.Tk()
        r.withdraw()
        messagebox.showerror("MagicTracker", msg)
        r.destroy()
    except Exception:
        print(msg, file=sys.stderr)


if __name__ == "__main__":
    sys.exit(main())
