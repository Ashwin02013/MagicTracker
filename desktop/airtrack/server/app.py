"""aiohttp server: serves the web app and the authenticated WebSocket channel."""
from __future__ import annotations

import asyncio
import json
import sys
import mimetypes
import threading
import time
from urllib.parse import urlsplit
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from aiohttp import WSMsgType, web

from .. import PROTOCOL_VERSION, __version__
from ..config.settings import Settings, save_settings
from ..input.backend import InputBackend
from ..input.keyboard import KeyboardEngine
from ..input.mouse import MouseEngine
from ..input.display import DisplayControl, DisplayError, get_display
from ..input.magnifier import ScreenZoom, get_screen_zoom
from ..input.system import battery_status
from ..protocol import ProtocolError, validate
from ..security.tokens import AuthThrottle, TokenBucket, is_local_address, verify_token

AUTH_TIMEOUT = 5.0
IDLE_TIMEOUT = 25.0          # phone pings every 4 s
HELD_TIMEOUT = 10.0          # shorter leash while this phone holds a button/key down
MSG_RATE = 600.0             # sustained messages/second per connection
MSG_BURST = 1200.0
MAX_BAD_MESSAGES = 20
MAX_RATE_STRIKES = 300
MAX_CLIENTS = 4
APPROVE_TIMEOUT = 60.0        # how long the person at the laptop has to accept a new phone
INPUT_TYPES = frozenset({"mv", "sc", "zoom", "bt", "key", "combo", "txt", "media"})
PAN_PX_PER_PX = 2.5           # two-finger drag px -> screen px of panning while magnified (before /level)
ZOOM_WHEEL_PER_PX = 2.5      # pinch finger-gap px -> wheel px (Ctrl+wheel zoom)

# Deliberately light: it blocks framing, plugins and form hijacking, but does not restrict where scripts,
# styles or sockets load from (a strict policy blanked the page in some phone browsers).
CSP = "frame-ancestors 'none'; base-uri 'none'; form-action 'none'; object-src 'none'"

mimetypes.add_type("application/manifest+json", ".webmanifest")

_HOST_OS = "win" if sys.platform == "win32" else "mac" if sys.platform == "darwin" else "linux"

MANIFEST = {
    "name": "MagicTracker",
    "short_name": "MagicTracker",
    "description": "Wireless trackpad for your Windows laptop",
    "display": "standalone",
    "orientation": "any",
    "background_color": "#0d0e10",
    "theme_color": "#0d0e10",
    "icons": [
        {"src": "/icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "/icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
        {"src": "/icons/icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
}


@dataclass(eq=False)
class Session:
    conn_id: int
    device_id: str
    name: str
    ip: str
    ws: web.WebSocketResponse
    bucket: TokenBucket
    connected_at: float = field(default_factory=time.time)
    strikes: int = 0
    bad: int = 0
    manual_bye: bool = False   # the person pressed Disconnect on the phone


class AirTrackServer:
    def __init__(
        self,
        settings: Settings,
        backend: InputBackend,
        web_dir: Path,
        on_event: Optional[Callable[[str, Any], None]] = None,
        battery_fn: Callable[[], Optional[dict]] = battery_status,
        persist: Callable[[Settings], None] = save_settings,
        host: str = "0.0.0.0",
        display: Optional[DisplayControl] = None,
        screen_zoom: Optional[ScreenZoom] = None,
    ):
        self.settings = settings
        self.backend = backend
        self.mouse = MouseEngine(backend)
        self.keyboard = KeyboardEngine(backend)
        self.web_dir = Path(web_dir)
        self._emit = on_event or (lambda kind, data: None)
        self._battery_fn = battery_fn
        self._persist = persist
        self.host = host
        self.display = display if display is not None else get_display()
        self.screen_zoom = screen_zoom if screen_zoom is not None else get_screen_zoom()
        self.display_revert_seconds = 15.0  # unconfirmed rotation is undone after this long
        self._display_pending: Optional[tuple] = None  # (previous orientation, timer handle)
        self.port = settings.port
        self.throttle = AuthThrottle()
        self.sessions: Dict[int, Session] = {}
        self._next_id = 1
        self._runner: Optional[web.AppRunner] = None
        self._status_task: Optional[asyncio.Task] = None
        self._tick_handle: Optional[asyncio.TimerHandle] = None
        self._last_input_err = 0.0
        self._closing = False
        self._bg: set = set()
        self.require_approval = False   # the desktop window sets this: new phones need a click on the laptop
        self._controller: Optional[int] = None  # conn_id of the one phone allowed to drive the laptop

    # ---------------------------------------------------------------- lifecycle
    def log(self, text: str) -> None:
        self._emit("log", text)

    async def start(self) -> None:
        app = web.Application(middlewares=[self._guard], client_max_size=4096)
        app.router.add_get("/ws", self._ws)
        app.router.add_get("/manifest.webmanifest", self._manifest)
        app.router.add_get("/", self._static)
        app.router.add_get("/{path:.+}", self._static)
        self._runner = web.AppRunner(app, access_log=None, shutdown_timeout=1.0)
        await self._runner.setup()
        site = web.TCPSite(self._runner, self.host, self.settings.port, reuse_address=True)
        await site.start()
        socks = self._runner.addresses
        if socks:
            self.port = socks[0][1]
        self._status_task = asyncio.create_task(self._status_loop())
        self.log(f"Server listening on port {self.port}")
        self._emit("listening", self.port)

    async def stop(self) -> None:
        self._closing = True
        self._revert_display_now()
        if self.screen_zoom is not None:
            self.screen_zoom.reset()
        if self._status_task:
            self._status_task.cancel()
        if self._tick_handle:
            self._tick_handle.cancel()
        self.mouse.release_all(everything=True)
        self.keyboard.release_all(everything=True)
        closes = [s.ws.close(code=4411, message=b"MagicTracker closed on the computer") for s in list(self.sessions.values())]
        if closes:
            await asyncio.wait([asyncio.ensure_future(c) for c in closes], timeout=2.5)
        self.mouse.release_all(everything=True)
        self.keyboard.release_all(everything=True)
        if self._runner:
            await self._runner.cleanup()
            self._runner = None
        self.log("Server stopped")

    # ---------------------------------------------------------------- HTTP
    @web.middleware
    async def _guard(self, request: web.Request, handler):
        if not is_local_address(request.remote):
            return web.Response(status=403, text="Local network only")
        resp = await handler(request)
        resp.headers["X-Content-Type-Options"] = "nosniff"
        resp.headers["Referrer-Policy"] = "no-referrer"
        resp.headers["Cache-Control"] = "no-store"
        resp.headers["X-Frame-Options"] = "DENY"
        resp.headers["Content-Security-Policy"] = CSP
        return resp

    async def _manifest(self, request: web.Request) -> web.Response:
        data = dict(MANIFEST)
        token = request.query.get("t", "")
        data["start_url"] = f"/?t={token}" if verify_token(self.settings.token, token) else "/"
        data["id"] = "/"
        return web.Response(text=json.dumps(data), content_type="application/manifest+json")

    async def _static(self, request: web.Request) -> web.StreamResponse:
        rel = request.match_info.get("path", "") or "index.html"
        root = self.web_dir.resolve()
        target = (root / rel).resolve()
        if target != root and root not in target.parents:
            raise web.HTTPNotFound()
        if target.is_dir():
            target = target / "index.html"
        if not target.is_file():
            if rel == "index.html":
                return web.Response(
                    status=503,
                    text="MagicTracker web app not found. Build it with scripts/build-web (see docs/SETUP.md).",
                )
            raise web.HTTPNotFound()
        return web.FileResponse(target)

    # ---------------------------------------------------------------- helpers
    def _close_soon(self, ws: web.WebSocketResponse, code: int, message: bytes = b"") -> None:
        """Start closing without waiting for the peer's close handshake."""
        task = asyncio.ensure_future(ws.close(code=code, message=message))
        self._bg.add(task)
        task.add_done_callback(self._bg.discard)

    def _spawn(self, coro) -> None:
        task = asyncio.ensure_future(coro)
        self._bg.add(task)
        task.add_done_callback(self._bg.discard)

    def connected_ids(self) -> set:
        return {s.device_id for s in self.sessions.values()}

    def clients_snapshot(self) -> List[dict]:
        return [
            {"conn": s.conn_id, "id": s.device_id, "name": s.name, "ip": s.ip, "since": s.connected_at}
            for s in self.sessions.values()
        ]

    def devices_for(self, session: Session) -> List[dict]:
        live = self.connected_ids()
        out = []
        for dev_id, rec in self.settings.paired.items():
            out.append({"id": dev_id, "name": rec.get("name", "iPhone"), "role": rec.get("role", "trusted"),
                        "connected": dev_id in live, "self": dev_id == session.device_id})
        return out

    async def _send_raw(self, ws: web.WebSocketResponse, obj: dict) -> None:
        try:
            await ws.send_str(json.dumps(obj, separators=(",", ":")))
        except Exception:
            pass

    async def _ask_approval(self, name: str, ip: str) -> bool:
        loop = asyncio.get_running_loop()
        fut: asyncio.Future = loop.create_future()

        def decide(ok: bool) -> None:  # called from the desktop window's thread
            loop.call_soon_threadsafe(lambda: fut.done() or fut.set_result(bool(ok)))

        self._emit("approve", {"name": name, "ip": ip, "decide": decide})
        try:
            return await asyncio.wait_for(fut, APPROVE_TIMEOUT)
        except asyncio.TimeoutError:
            return False

    # ---- who may drive the laptop (one controller at a time) ------------------
    def _is_controller(self, s: Session) -> bool:
        return self._controller == s.conn_id

    async def _broadcast_control(self) -> None:
        by = self.sessions[self._controller].name if self._controller in self.sessions else None
        for sess in list(self.sessions.values()):
            await self._send(sess, {"t": "control", "you": sess.conn_id == self._controller, "by": by})

    async def _take_control(self, s: Session) -> None:
        old = self._controller
        if old == s.conn_id:
            return
        if old is not None:  # never leave the previous controller's button or key stuck down
            self.mouse.release_all(owner=old)
            self.keyboard.release_all(owner=old)
        self._controller = s.conn_id
        self.log(f"{s.name} took control")
        await self._broadcast_control()

    async def _send(self, s: Session, obj: dict) -> None:
        try:
            await s.ws.send_str(json.dumps(obj, separators=(",", ":")))
        except Exception:
            pass

    async def _broadcast_devices(self) -> None:
        for s in list(self.sessions.values()):
            await self._send(s, {"t": "devices", "list": self.devices_for(s)})
        self._emit("clients", self.clients_snapshot())

    async def _status_loop(self) -> None:
        try:
            while True:
                await asyncio.sleep(30)
                if self.sessions:
                    b = self._battery_fn()
                    for s in list(self.sessions.values()):
                        await self._send(s, {"t": "status", "battery": b})
        except asyncio.CancelledError:
            pass

    async def disconnect_all(self, code: int = 4410) -> None:
        for s in list(self.sessions.values()):
            self._close_soon(s.ws, code, b"disconnected by host")

    async def disconnect_conn(self, conn_id: int) -> None:
        s = self.sessions.get(conn_id)
        if s:
            self._close_soon(s.ws, 4410, b"disconnected by host")

    async def rotate_token(self) -> None:
        self.settings.regenerate_token()
        self._persist(self.settings)
        await self.disconnect_all(4401)
        self.log("Pairing token regenerated; all phones must re-pair")
        self._emit("token", None)

    # ---------------------------------------------------------------- WebSocket
    async def _ws(self, request: web.Request) -> web.StreamResponse:
        ip = request.remote or "?"
        origin = request.headers.get("Origin")
        if origin and urlsplit(origin).netloc.lower() != request.host.lower():
            self.log(f"Rejected cross-origin WebSocket from {ip}")
            return web.Response(status=403, text="Bad origin")
        if self.throttle.blocked(ip):
            return web.Response(status=429, text="Too many failed attempts")
        ws = web.WebSocketResponse(max_msg_size=8192, heartbeat=None, timeout=2.0)
        await ws.prepare(request)
        session = await self._authenticate(ws, ip)
        if session is None:
            return ws
        try:
            await self._loop(session)
        finally:
            self.sessions.pop(session.conn_id, None)
            if self._controller == session.conn_id:
                self._controller = None
            self.mouse.release_all(owner=session.conn_id)
            self.keyboard.release_all(owner=session.conn_id)
            if session.manual_bye and not self.sessions and self.screen_zoom is not None and self.screen_zoom.active:
                self.screen_zoom.reset()  # the person disconnected on purpose: back to a normal screen
            if not ws.closed:
                await ws.close()
            self.log(f"{session.name} disconnected")
            if not self._closing:
                await self._broadcast_devices()
                await self._broadcast_control()
        return ws

    async def _authenticate(self, ws: web.WebSocketResponse, ip: str) -> Optional[Session]:
        try:
            raw = await asyncio.wait_for(ws.receive(), AUTH_TIMEOUT)
            if raw.type != WSMsgType.TEXT:
                raise ProtocolError("expected hello")
            msg = validate(json.loads(raw.data))
            if msg["t"] != "hello":
                raise ProtocolError("expected hello")
        except (asyncio.TimeoutError, ProtocolError, ValueError):
            self.throttle.failure(ip)
            await ws.close(code=4400, message=b"bad handshake")
            return None
        via_cred = bool(msg["cred"]) and self.settings.check_credential(msg["id"], msg["cred"])
        via_token = bool(msg["token"]) and verify_token(self.settings.token, msg["token"])
        if msg["id"] in self.settings.revoked or not (via_cred or via_token):
            self.throttle.failure(ip)
            self.log(f"Rejected connection from {ip}: invalid credentials")
            await ws.send_str(json.dumps({"t": "err", "code": "auth"}))
            await ws.close(code=4401, message=b"unauthorized")
            return None
        if not via_cred and self.require_approval and msg["id"] not in self.settings.paired:
            await self._send_raw(ws, {"t": "pending"})
            if not await self._ask_approval(msg["name"], ip):
                self.log(f"New phone '{msg['name']}' from {ip} was not approved")
                await self._send_raw(ws, {"t": "err", "code": "denied"})
                await ws.close(code=4403, message=b"not approved")
                return None
        self.throttle.success(ip)
        # Replace an older connection from the same phone.
        replaced = [s.conn_id for s in self.sessions.values() if s.device_id == msg["id"]]
        for old in [s for s in self.sessions.values() if s.device_id == msg["id"]]:
            self._close_soon(old.ws, 4409, b"replaced by newer connection")
        if len(self.sessions) >= MAX_CLIENTS:
            await ws.send_str(json.dumps({"t": "err", "code": "busy"}))
            await ws.close(code=4429, message=b"too many clients")
            return None
        session = Session(self._next_id, msg["id"], msg["name"], ip, ws, TokenBucket(MSG_RATE, MSG_BURST))
        self._next_id += 1
        self.sessions[session.conn_id] = session
        if self._controller is None or self._controller not in self.sessions or self._controller in replaced:
            self._controller = session.conn_id  # nobody else is driving (or this is the same phone coming back)
        self.settings.touch_device(session.device_id, session.name)
        new_cred = None if via_cred else self.settings.issue_credential(session.device_id)
        self._persist(self.settings)
        self.log(f"{session.name} connected from {ip}")
        await self._send(session, {
            "t": "hello_ok", "v": PROTOCOL_VERSION, "app": __version__,
            "host": self.settings.device_name, "os": _HOST_OS, "battery": self._battery_fn(),
            "devices": self.devices_for(session), "control": self._is_controller(session), "role": self.settings.role_of(session.device_id),
            **({"cred": new_cred} if new_cred else {}),
        })
        await self._broadcast_devices()
        await self._broadcast_control()
        return session

    async def _loop(self, s: Session) -> None:
        ws = s.ws
        while not ws.closed:
            try:
                held = self.mouse.holds(s.conn_id) or self.keyboard.holds(s.conn_id)
                m = await asyncio.wait_for(ws.receive(), HELD_TIMEOUT if held else IDLE_TIMEOUT)
            except asyncio.TimeoutError:
                self.log(f"{s.name} timed out")
                await ws.close(code=4408, message=b"idle timeout")
                return
            if m.type == WSMsgType.TEXT:
                if not s.bucket.allow():
                    s.strikes += 1
                    if s.strikes > MAX_RATE_STRIKES:
                        await ws.close(code=4429, message=b"rate limit")
                        return
                    continue
                try:
                    msg = validate(json.loads(m.data))
                except (ValueError, ProtocolError):
                    s.bad += 1
                    if s.bad > MAX_BAD_MESSAGES:
                        await ws.close(code=4400, message=b"too many invalid messages")
                        return
                    continue
                if msg["t"] == "bye":
                    s.manual_bye = True
                    await ws.close(code=1000)
                    return
                try:
                    await self._dispatch(s, msg)
                except OSError as exc:  # SendInput refused (e.g. elevated window)
                    now = time.monotonic()
                    if now - self._last_input_err > 30:
                        self._last_input_err = now
                        self.log(f"Input injection failed: {exc}")
                except Exception as exc:  # never let one bad event kill the session
                    self.log(f"Internal error handling {msg['t']}: {type(exc).__name__}")
            elif m.type in (WSMsgType.CLOSE, WSMsgType.CLOSING, WSMsgType.CLOSED, WSMsgType.ERROR):
                return
            else:  # binary frames are not part of the protocol
                await ws.close(code=4400, message=b"binary not supported")
                return

    async def _dispatch(self, s: Session, msg: Dict[str, Any]) -> None:
        t = msg["t"]
        if t in INPUT_TYPES and not self._is_controller(s):
            return  # another phone is driving; this one must press "Take control" first
        if t == "take":
            await self._take_control(s)
        elif t == "mv":
            self.mouse.move(msg["dx"], msg["dy"], msg["dt"])
            self._follow_zoom()
            if self.mouse.has_backlog() and self._tick_handle is None:
                self._schedule_tick()
        elif t == "sc":
            sz = self.screen_zoom
            if sz is not None and sz.active:
                # Whole screen is zoomed in: two fingers drag the magnified view around (like a map).
                k = PAN_PX_PER_PX * self.mouse.scroll_sens / max(1.0, getattr(sz, "level", 1.0))
                sz.pan(msg["dx"] * k, -msg["dy"] * k)
            else:
                self.mouse.scroll(msg["dx"], msg["dy"])
        elif t == "zoom":
            sz = self.screen_zoom
            if msg.get("m", "screen") != "screen" and sz is not None and sz.active:
                sz.reset()  # switched to app zoom: leave screen magnification
            if msg.get("m", "screen") == "screen" and sz is not None and sz.available():
                sz.zoom(msg["d"])  # whole-screen magnifier
            else:
                # Pinch = Ctrl + wheel (what a laptop touchpad sends; Cmd on a Mac via the backend)
                self.keyboard.key("ctrl", "down", owner=s.conn_id)
                try:
                    self.mouse.scroll(0, msg["d"] * ZOOM_WHEEL_PER_PX)
                finally:
                    self.keyboard.key("ctrl", "up", owner=s.conn_id)
        elif t == "bt":
            self.mouse.button(msg["b"], msg["a"], owner=s.conn_id)
        elif t == "key":
            self.keyboard.key(msg["k"], msg["a"], owner=s.conn_id)
        elif t == "combo":
            self.keyboard.combo(msg["keys"])
        elif t == "txt":
            self.keyboard.text(msg["s"])
        elif t == "media":
            self.keyboard.media(msg["k"])
        elif t == "ping":
            await self._send(s, {"t": "pong", "ts": msg["ts"]})
        elif t == "cfg":
            self.mouse.configure(
                **{k: v for k, v in {
                    "sens": msg.get("sens"), "accel": msg.get("accel"), "smooth": msg.get("smooth"),
                    "max_speed": msg.get("maxSpeed"), "scroll_sens": msg.get("scroll"),
                }.items() if v is not None}
            )
        elif t == "display":
            if msg["a"] != "get" and not self._is_controller(s):
                return
            await self._display_cmd(s, msg)
        elif (t in ("kick", "unpair") and self.settings.role_of(s.device_id) != "owner"
              and not (t == "unpair" and msg["id"] == s.device_id)):
            self.log(f"{s.name} tried a device-management command without permission")
        elif t == "kick":
            for other in [x for x in self.sessions.values() if x.device_id == msg["id"]]:
                self._close_soon(other.ws, 4410, b"disconnected")
        elif t == "unpair":
            self.settings.revoke_device(msg["id"])
            self.settings.rotate_pairing_token()  # the old QR must not let the removed phone back in
            self.settings.ensure_owner()
            self._persist(self.settings)
            for other in [x for x in self.sessions.values() if x.device_id == msg["id"]]:
                self._close_soon(other.ws, 4401, b"unpaired")
            self.log("A device was unpaired")
            await self._broadcast_devices()
            self._emit("token", None)

    # ---------------------------------------------------------------- display rotation
    async def _display_reply(self, s: Optional[Session], **kw) -> None:
        obj = {"t": "display", **kw}
        for sess in ([s] if s else list(self.sessions.values())):
            await self._send(sess, obj)

    async def _display_cmd(self, s: Session, msg: Dict[str, Any]) -> None:
        loop = asyncio.get_running_loop()
        ok, why = self.display.available()
        a = msg["a"]
        if not ok:
            await self._display_reply(s, o=None, supported=False, why=why)
            return
        try:
            if a == "get":
                cur = await loop.run_in_executor(None, self.display.get)
                await self._display_reply(s, o=cur, supported=True, ok=True)
                return
            if a == "keep":
                self._cancel_display_pending()
                cur = await loop.run_in_executor(None, self.display.get)
                await self._display_reply(None, o=cur, supported=True, ok=True, kept=True)
                return
            if a == "revert":
                prev = self._cancel_display_pending()
                cur = await loop.run_in_executor(None, self.display.get)
                if prev and prev != cur:
                    await loop.run_in_executor(None, self.display.set, prev)
                    cur = prev
                await self._display_reply(None, o=cur, supported=True, ok=True, kept=True)
                return
            # set
            cur = await loop.run_in_executor(None, self.display.get)
            if msg["o"] == cur:
                await self._display_reply(s, o=cur, supported=True, ok=True)
                return
            await loop.run_in_executor(None, self.display.set, msg["o"])
            prev = self._cancel_display_pending() or cur  # keep the original if the user changes twice
            handle = loop.call_later(self.display_revert_seconds, lambda: self._spawn(self._auto_revert()))
            self._display_pending = (prev, handle)
            self.log(f"Display orientation changed to {msg['o']}; it reverts in {int(self.display_revert_seconds)} s unless kept")
            await self._display_reply(None, o=msg["o"], supported=True, ok=True, revert=self.display_revert_seconds)
        except DisplayError as exc:
            try:
                cur = await loop.run_in_executor(None, self.display.get)
            except DisplayError:
                cur = None
            await self._display_reply(s, o=cur, supported=True, ok=False, err=str(exc))

    def _cancel_display_pending(self) -> Optional[str]:
        if not self._display_pending:
            return None
        prev, handle = self._display_pending
        handle.cancel()
        self._display_pending = None
        return prev

    async def _auto_revert(self) -> None:
        prev = self._cancel_display_pending()
        if not prev:
            return
        loop = asyncio.get_running_loop()
        try:
            await loop.run_in_executor(None, self.display.set, prev)
            self.log("Display orientation was not confirmed, so it was restored")
            await self._display_reply(None, o=prev, supported=True, ok=True, kept=True, reverted=True)
        except DisplayError:
            pass

    def _revert_display_now(self) -> None:
        """On shutdown: never leave an unconfirmed rotation behind."""
        prev = self._cancel_display_pending()
        if prev:
            try:
                self.display.set(prev)
            except DisplayError:
                pass

    def _follow_zoom(self) -> None:
        sz = self.screen_zoom
        if sz is not None and sz.active:
            try:
                sz.follow()
            except Exception:
                pass

    def _schedule_tick(self) -> None:
        loop = asyncio.get_running_loop()
        self._tick_handle = loop.call_later(0.008, self._tick)

    def _tick(self) -> None:
        self._tick_handle = None
        try:
            self.mouse.tick()
            self._follow_zoom()
        except OSError:
            return
        if self.mouse.has_backlog():
            self._schedule_tick()


class ServerThread:
    """Runs AirTrackServer on its own asyncio loop so tkinter can own the main thread."""

    def __init__(self, server: AirTrackServer):
        self.server = server
        self.loop: Optional[asyncio.AbstractEventLoop] = None
        self._thread: Optional[threading.Thread] = None
        self._ready = threading.Event()
        self._stop: Optional[asyncio.Event] = None
        self.error: Optional[BaseException] = None

    def start(self, timeout: float = 8.0) -> None:
        self._thread = threading.Thread(target=self._run, name="airtrack-server", daemon=True)
        self._thread.start()
        if not self._ready.wait(timeout):
            raise TimeoutError("server did not start")
        if self.error:
            raise self.error

    def _run(self) -> None:
        self.loop = asyncio.new_event_loop()
        asyncio.set_event_loop(self.loop)
        try:
            self.loop.run_until_complete(self._main())
        except BaseException as exc:  # noqa: BLE001
            self.error = exc
            self._ready.set()
        finally:
            self.loop.close()

    async def _main(self) -> None:
        self._stop = asyncio.Event()
        await self.server.start()
        self._ready.set()
        await self._stop.wait()
        await self.server.stop()

    def submit(self, coro) -> None:
        if self.loop and self.loop.is_running():
            asyncio.run_coroutine_threadsafe(coro, self.loop)

    def stop(self) -> None:
        if self.loop and self._stop and self.loop.is_running():
            self.loop.call_soon_threadsafe(self._stop.set)
        if self._thread:
            self._thread.join(timeout=5)
