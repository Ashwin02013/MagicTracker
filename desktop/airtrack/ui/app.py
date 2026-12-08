"""Desktop companion window (tkinter, dark theme) with system-tray support."""
from __future__ import annotations

import queue
import sys
import time
import tkinter as tk
from tkinter import messagebox
from pathlib import Path
from typing import Callable, Optional

from .. import __version__
from ..config import autostart, firewall
from ..config.settings import Settings, save_settings
from ..pairing.qr import build_pairing_url, make_qr_image
from ..server.app import AirTrackServer, ServerThread
from ..server.netinfo import candidate_ips, detect_local_ip, resolve_host

BG = "#0d0e10"
CARD = "#16181b"
EDGE = "#25282d"
FG = "#e8e9eb"
MUTED = "#8b9097"
ACCENT = "#7aa2ff"
GOOD = "#4cd08a"
BAD = "#ff6b6b"


def _tray_icon_image():
    from PIL import Image

    logo = Path(__file__).resolve().parents[1] / "assets" / "logo.png"
    return Image.open(logo).convert("RGBA").resize((64, 64), Image.LANCZOS)


class DesktopApp:
    def __init__(self, settings: Settings, server: AirTrackServer, thread: ServerThread,
                 events: "queue.Queue", minimized: bool = False):
        self.settings = settings
        self.server = server
        self.thread = thread
        self.events = events
        self.tray = None
        self.clients: list = []
        self._qr_photo = None

        if sys.platform == "win32":
            try:
                import ctypes

                ctypes.windll.shcore.SetProcessDpiAwareness(1)  # type: ignore[attr-defined]
            except Exception:
                pass
        if sys.platform == "win32":
            try:  # own taskbar identity + icon instead of grouping under python.exe
                import ctypes

                ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("MagicTracker.Companion")  # type: ignore[attr-defined]
            except Exception:
                pass
        self.root = root = tk.Tk()
        root.title("MagicTracker")
        self._set_window_icon()
        root.configure(bg=BG)
        root.geometry("760x560")
        root.minsize(720, 520)
        root.protocol("WM_DELETE_WINDOW", self.on_close)
        self._start_tray()
        self._build()
        self.refresh_qr()
        self.log("MagicTracker ready. Closing this window quits MagicTracker and disconnects your phone. Scan the QR code with your phone camera (same Wi-Fi, or your phone's hotspot / USB tethering).")
        root.after(200, self._poll)
        root.after(4000, self._watch_network)
        if firewall.supported():
            root.after(1200, self._firewall_first_run)
        if minimized:
            root.withdraw() if self.tray else root.iconify()

    def _set_window_icon(self) -> None:
        try:
            ico = Path(__file__).resolve().parents[1] / "assets" / "airtrack.ico"
            if sys.platform == "win32" and ico.exists():
                self.root.iconbitmap(default=str(ico))
                return
            from PIL import ImageTk

            self._icon_photo = ImageTk.PhotoImage(_tray_icon_image())
            self.root.iconphoto(True, self._icon_photo)
        except Exception:
            pass

    # ---------------------------------------------------------------- layout
    def _label(self, parent, text, size=10, color=FG, bold=False, **kw):
        font = ("Segoe UI", size, "bold" if bold else "normal")
        return tk.Label(parent, text=text, bg=kw.pop("bg", parent["bg"]), fg=color, font=font, **kw)

    def _button(self, parent, text, cmd, primary=False):
        return tk.Button(
            parent, text=text, command=cmd, relief="flat", bd=0, cursor="hand2",
            bg=ACCENT if primary else EDGE, fg="#0d0e10" if primary else FG,
            activebackground="#9bb8ff" if primary else "#32363c", activeforeground="#0d0e10" if primary else FG,
            font=("Segoe UI", 10, "bold" if primary else "normal"), padx=14, pady=7,
        )

    def _build(self) -> None:
        r = self.root
        head = tk.Frame(r, bg=BG)
        head.pack(fill="x", padx=22, pady=(18, 8))
        self._label(head, "MagicTracker", 20, FG, True).pack(side="left")
        self._label(head, f"  v{__version__}", 10, MUTED).pack(side="left", pady=(8, 0))
        self.status_dot = tk.Label(head, text="●", bg=BG, fg=MUTED, font=("Segoe UI", 12))
        self.status_dot.pack(side="right")
        self.status_lbl = self._label(head, "Waiting for phone", 10, MUTED)
        self.status_lbl.pack(side="right", padx=(0, 6))

        body = tk.Frame(r, bg=BG)
        body.pack(fill="both", expand=True, padx=22)
        left = tk.Frame(body, bg=CARD, padx=16, pady=16, highlightthickness=1, highlightbackground=EDGE)
        left.pack(side="left", fill="y")
        self.qr_lbl = tk.Label(left, bg="white")
        self.qr_lbl.pack()
        self._label(left, "Scan with your phone's Camera app", 9, MUTED).pack(pady=(10, 0))

        right = tk.Frame(body, bg=CARD, padx=18, pady=16, highlightthickness=1, highlightbackground=EDGE)
        right.pack(side="left", fill="both", expand=True, padx=(14, 0))
        right.columnconfigure(1, weight=1)

        self._label(right, "Computer", 10, MUTED).grid(row=0, column=0, sticky="w", pady=3)
        self._label(right, self.settings.device_name, 10, FG, True).grid(row=0, column=1, sticky="w", padx=12)

        self._label(right, "IP address", 10, MUTED).grid(row=1, column=0, sticky="w", pady=3)
        ips = candidate_ips()
        auto = detect_local_ip()
        if auto not in ips:
            ips.insert(0, auto)
        self._manual_ip = False
        self.ip_var = tk.StringVar(value=resolve_host(self.settings.host_ip))
        if self.ip_var.get() not in ips:
            ips.append(self.ip_var.get())
        om = tk.OptionMenu(right, self.ip_var, *ips, command=lambda _v: self._on_ip_change())
        om.config(bg=EDGE, fg=FG, activebackground="#32363c", activeforeground=FG, relief="flat",
                  highlightthickness=0, font=("Segoe UI", 10), bd=0)
        om["menu"].config(bg=EDGE, fg=FG, font=("Segoe UI", 10))
        om.grid(row=1, column=1, sticky="w", padx=12)

        self._label(right, "Port", 10, MUTED).grid(row=2, column=0, sticky="w", pady=3)
        self._label(right, str(self.server.port), 10, FG, True).grid(row=2, column=1, sticky="w", padx=12)

        self._label(right, "Pairing", 10, MUTED).grid(row=3, column=0, sticky="w", pady=3)
        self.pair_lbl = self._label(right, "Ready", 10, FG, True)
        self.pair_lbl.grid(row=3, column=1, sticky="w", padx=12)

        self._label(right, "Phone", 10, MUTED).grid(row=4, column=0, sticky="nw", pady=3)
        self.phone_lbl = self._label(right, "None connected", 10, FG, True, justify="left")
        self.phone_lbl.grid(row=4, column=1, sticky="w", padx=12)

        btns = tk.Frame(right, bg=CARD)
        btns.grid(row=5, column=0, columnspan=2, sticky="w", pady=(14, 6))
        self._button(btns, "Disconnect", self.disconnect, True).pack(side="left")
        self._button(btns, "Copy pairing link", self.copy_link).pack(side="left", padx=8)
        self._button(btns, "New pairing code", self.new_token).pack(side="left")
        if firewall.supported():
            self._button(btns, "Fix phone connection", self.allow_firewall).pack(side="left", padx=8)

        self.autostart_var = tk.BooleanVar(value=autostart.is_enabled())
        self.minimized_var = tk.BooleanVar(value=self.settings.start_minimized)
        chk = dict(bg=CARD, fg=FG, selectcolor=EDGE, activebackground=CARD, activeforeground=FG,
                   font=("Segoe UI", 10), bd=0, highlightthickness=0)
        cb = tk.Checkbutton(right, text=autostart.label(), variable=self.autostart_var,
                            command=self.toggle_autostart, **chk)
        cb.grid(row=6, column=0, columnspan=2, sticky="w", pady=(8, 0))
        if not autostart.supported():
            cb.config(state="disabled")
        tk.Checkbutton(right, text="Start minimized to tray", variable=self.minimized_var,
                       command=self.toggle_minimized, **chk).grid(row=7, column=0, columnspan=2, sticky="w")
        self.keep_var = tk.BooleanVar(value=self.settings.keep_in_tray)
        keep = tk.Checkbutton(right, text="Keep running in the tray when I close the window", variable=self.keep_var,
                              command=self.toggle_keep, **chk)
        keep.grid(row=8, column=0, columnspan=2, sticky="w")
        if not self.tray:
            keep.config(state="disabled")

        logf = tk.Frame(r, bg=CARD, highlightthickness=1, highlightbackground=EDGE)
        logf.pack(fill="both", expand=True, padx=22, pady=(14, 8))
        self._label(logf, "Connection log", 9, MUTED).pack(anchor="w", padx=12, pady=(8, 0))
        self.log_text = tk.Text(logf, height=7, bg=CARD, fg=MUTED, relief="flat", bd=0, wrap="word",
                                font=("Consolas", 9), state="disabled", padx=12, pady=6)
        self.log_text.pack(fill="both", expand=True)

        foot = tk.Frame(r, bg=BG)
        foot.pack(fill="x", padx=22, pady=(0, 16))
        self._button(foot, "Exit", self.exit_app).pack(side="right")
        self._button(foot, "Minimize to tray", self.hide).pack(side="right", padx=8)

    # ---------------------------------------------------------------- actions
    def log(self, text: str) -> None:
        self.log_text.config(state="normal")
        self.log_text.insert("end", f"{time.strftime('%H:%M:%S')}  {text}\n")
        self.log_text.see("end")
        lines = int(self.log_text.index("end-1c").split(".")[0])
        if lines > 300:
            self.log_text.delete("1.0", f"{lines - 300}.0")
        self.log_text.config(state="disabled")

    def current_url(self) -> str:
        return build_pairing_url(self.ip_var.get(), self.server.port, self.settings.token)

    def refresh_qr(self) -> None:
        from PIL import ImageTk

        img = make_qr_image(self.current_url(), box_size=6).resize((236, 236))
        self._qr_photo = ImageTk.PhotoImage(img)
        self.qr_lbl.config(image=self._qr_photo)

    def _watch_network(self) -> None:
        """Network changed (Wi-Fi switch, hotspot, USB tethering)? Follow it and redraw the QR code."""
        try:
            if not (self._manual_ip and self.ip_var.get() in candidate_ips()):
                self._manual_ip = False
                new = detect_local_ip()
                if new != self.ip_var.get():
                    self.ip_var.set(new)
                    self.refresh_qr()
                    self.log(f"Network changed. Now at {new}. The QR code was refreshed.")
        except Exception:
            pass
        self.root.after(4000, self._watch_network)

    def _on_ip_change(self) -> None:
        self._manual_ip = True  # kept for this session only; a network change goes back to auto
        self.refresh_qr()

    def _firewall_first_run(self) -> None:
        """Once per install: make sure a phone can reach us on any network (hotspot / USB tethering too)."""
        if self.settings.firewall_asked or firewall.is_open(self.server.port):
            return
        self.settings.firewall_asked = True
        save_settings(self.settings)
        if messagebox.askyesno(
            "MagicTracker",
            "MagicTracker needs permission to let your phone connect, including when your laptop is on your "
            "phone's hotspot or USB tethering.\n\nClick Yes, then Yes again on the Windows prompt.",
            parent=self.root,
        ):
            self.allow_firewall()

    def allow_firewall(self) -> None:
        if firewall.allow(self.server.port):
            self.log("Asked Windows to allow phone connections (hotspot, USB tethering and Wi-Fi). Approve the prompt.")
        else:
            self.log("Could not open the Windows permission prompt. Right-click MagicTracker and choose Run as administrator once.")

    def disconnect(self) -> None:
        self.thread.submit(self.server.disconnect_all())

    def copy_link(self) -> None:
        self.root.clipboard_clear()
        self.root.clipboard_append(self.current_url())
        self.log("Pairing link copied to clipboard")

    def new_token(self) -> None:
        if messagebox.askyesno("New pairing code",
                               "This disconnects every paired phone. They must scan the new QR code.\n\nContinue?"):
            self.thread.submit(self.server.rotate_token())

    def toggle_autostart(self) -> None:
        try:
            autostart.set_enabled(self.autostart_var.get())
            self.log(autostart.label() + " " + ("enabled" if self.autostart_var.get() else "disabled"))
        except OSError as exc:
            self.autostart_var.set(not self.autostart_var.get())
            messagebox.showerror("MagicTracker", str(exc))

    def toggle_minimized(self) -> None:
        self.settings.start_minimized = self.minimized_var.get()
        save_settings(self.settings)

    def hide(self) -> None:
        if self.tray:
            self.root.withdraw()
        else:
            self.root.iconify()

    def show(self) -> None:
        self.root.deiconify()
        self.root.lift()
        self.root.focus_force()

    def toggle_keep(self) -> None:
        self.settings.keep_in_tray = self.keep_var.get()
        save_settings(self.settings)

    def on_close(self) -> None:
        """The X button quits (and so disconnects the phone), unless the user chose to keep it in the tray."""
        if self.tray and self.settings.keep_in_tray:
            self.hide()
        else:
            self.exit_app()

    def exit_app(self) -> None:
        if self.tray:
            try:
                self.tray.stop()
            except Exception:
                pass
        self.thread.stop()  # releases any held mouse buttons / keys
        self.root.destroy()

    # ---------------------------------------------------------------- tray
    def _start_tray(self) -> None:
        if sys.platform == "darwin":
            return  # pystray wants the main thread on macOS; the Dock icon is used instead
        try:
            import pystray
        except Exception:
            return
        try:
            menu = pystray.Menu(
                pystray.MenuItem("Show MagicTracker", lambda *_: self.events.put(("ui", "show")), default=True),
                pystray.MenuItem("Disconnect phone", lambda *_: self.events.put(("ui", "disconnect"))),
                pystray.MenuItem("Exit", lambda *_: self.events.put(("ui", "exit"))),
            )
            self.tray = pystray.Icon("MagicTracker", _tray_icon_image(), "MagicTracker", menu)
            self.tray.run_detached()
        except Exception:
            self.tray = None

    # ---------------------------------------------------------------- event pump
    def _poll(self) -> None:
        try:
            while True:
                kind, data = self.events.get_nowait()
                if kind == "log":
                    self.log(data)
                elif kind == "clients":
                    self.clients = data
                    self._render_clients()
                elif kind == "token":
                    self.refresh_qr()
                elif kind == "approve":
                    self.show()
                    ok = messagebox.askyesno(
                        "Allow this phone?",
                        f"'{data['name']}' ({data['ip']}) wants to control this computer.\n\n"
                        "Only allow phones you recognise.", parent=self.root)
                    data["decide"](ok)
                elif kind == "ui":
                    {"show": self.show, "disconnect": self.disconnect, "exit": self.exit_app}[data]()
                    if data == "exit":
                        return
        except queue.Empty:
            pass
        self.root.after(250, self._poll)

    def _render_clients(self) -> None:
        if self.clients:
            self.status_dot.config(fg=GOOD)
            self.status_lbl.config(text="Connected", fg=GOOD)
            self.pair_lbl.config(text="Paired")
            self.phone_lbl.config(text="\n".join(f"{c['name']}  ({c['ip']})" for c in self.clients))
        else:
            self.status_dot.config(fg=MUTED)
            self.status_lbl.config(text="Waiting for phone", fg=MUTED)
            self.phone_lbl.config(text="None connected")

    def run(self) -> None:
        self.root.mainloop()
