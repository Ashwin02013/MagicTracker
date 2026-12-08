# MagicTracker WebSocket protocol (v1)

Transport: one WebSocket at `ws://<laptop-ip>:<port>/ws`, JSON text frames, max 8 KiB per frame.
Binary frames are rejected. TypeScript definitions live in `mobile/src/types/protocol.ts`;
the server-side validator is `desktop/airtrack/protocol.py`.

## Handshake and authentication

1. Phone opens the socket and **must** send `hello` within 5 s. Nothing else is accepted first.
2. Server accepts either the per-device `cred` (preferred) or the shared pairing `token`, compared in constant
   time, and checks the device is not unpaired. A phone that authenticated with the token gets a new `cred` in
   `hello_ok` (only its hash is stored on the laptop). If the desktop window is open, a new phone first receives
   `{"t":"pending"}` and waits up to 60 s for someone at the laptop to accept it (`err` code `denied`, close 4403,
   otherwise). Failure: `err` code `auth` + close code 4401.
3. The pairing token is never placed in the WebSocket URL, never logged and never echoed back.

```json
{"t":"hello","v":1,"cred":"<device credential, after the first pairing>","token":"<pairing token>","id":"<phone id 8-64 [A-Za-z0-9_-]>","name":"iPhone"}
{"t":"hello_ok","v":1,"app":"1.0.0","host":"IDEAPAD","os":"win","battery":{"pct":73,"charging":true},"devices":[{"id":"…","name":"iPhone","connected":true,"self":true}]}
```
`os` is `win`, `mac` or `linux` (the phone uses it to pick Alt or Command for app switching). `battery` is `null` when the laptop has no battery. A second connection from the same phone `id` replaces the first.

## Client → server

| message | fields | effect |
|---|---|---|
| `ping` | `ts` (number) | server answers `pong` with the same `ts` (latency + heartbeat) |
| `mv` | `dx`,`dy` (px, ±5000), `dt` (ms, 0–1000) | relative cursor motion, scaled by sensitivity/acceleration |
| `sc` | `dx`,`dy` (px, ±5000) | scroll in **Windows wheel direction**: `dy>0` up, `dx>0` right |
| `bt` | `b`: `l`\|`r`\|`m`, `a`: `down`\|`up`\|`click` | mouse button |
| `key` | `k` (key name), `a`: `press`(default)\|`down`\|`up` | single key |
| `combo` | `keys` (1–5 key names) | modifiers down, keys down, released in reverse order |
| `txt` | `s` (1–256 chars) | Unicode text via `KEYEVENTF_UNICODE`; `\n` = Enter, `\t` = Tab; clipboard untouched |
| `media` | `k`: `playpause`\|`next`\|`prev`\|`volup`\|`voldown`\|`mute` | media virtual keys |
| `cfg` | optional `sens` 0.1–6, `accel` 0–1.5, `smooth` 0–0.9, `maxSpeed` 500–20000, `scroll` 0.1–10 | cursor engine tuning |
| `display` | `a`: `get`\|`set`\|`keep`\|`revert`; for `set` also `o`: `landscape`\|`portrait`\|`landscape-flipped`\|`portrait-flipped` | read or rotate the computer's main display. A `set` is undone after 15 s unless `keep` arrives (like Windows' "Keep changes?" prompt) |
| `take` | – | become the one phone that drives the laptop (the previous controller's held buttons/keys are released) |
| `kick` | `id` | **owner only**: disconnect another connected phone |
| `unpair` | `id` | **owner only** (any phone may unpair itself): remove a phone, block its id and rotate the pairing token |
| `bye` | – | clean close |

Key names: `a`–`z`, `0`–`9`, `f1`–`f12`, `enter backspace escape tab space up down left right delete insert home end pageup pagedown ctrl shift alt win minus equals comma period slash semicolon quote lbracket rbracket backslash backtick`.

Pointer maths (server): `gain = sens × (1 + accel × 0.8 × min(speed, 3))` where `speed = |d| / dt` in phone px per ms;
output is capped at `maxSpeed` px/s and sub-pixel remainders are carried so slow movement is never lost.
Scroll: 1 phone px × `scroll` × 3 wheel units (a 40 px finger travel is one 120-unit notch).

## Server → client

| message | meaning |
|---|---|
| `hello_ok` | authenticated (see above) |
| `pong` | reply to `ping` |
| `devices` | paired/connected phone list changed |
| `status` | `{"battery": …}` pushed every 30 s |
| `display` | `{"o": orientation\|null, "supported": bool, "ok"?, "err"?, "why"?, "revert"?: seconds, "kept"?, "reverted"?}` current display orientation and the result of the last `display` request |
| `err` | `{"code":"auth"}` bad token / unpaired, `{"code":"busy"}` too many clients |

## Close codes

`1000` normal · `1001` server stopping · `4400` bad handshake / too many invalid messages ·
`4401` unauthorized or unpaired · `4408` idle timeout (25 s without any message) ·
`4409` replaced by a newer connection from the same phone · `4410` disconnected by the laptop ·
`4429` rate limit / too many clients.

## Safety rules enforced by the server

* Peers must be on a loopback / private / link-local address (public IPs get HTTP 403).
* 5 failed handshakes from one IP ⇒ 60 s lockout (HTTP 429).
* Per-connection token bucket: 600 msg/s sustained, 1200 burst; floods are dropped, then disconnected.
* Invalid or unknown messages are ignored; 20 of them close the connection.
* **Whenever a connection ends for any reason, every mouse button and key that connection was holding is released.**
  The same happens on host disconnect, token rotation, and application exit.

## HTTP endpoints

`GET /` and static files (the web app) · `GET /manifest.webmanifest?t=<token>` (embeds the token in `start_url`
only if the token is valid) · `GET /ws` (upgrade). Nothing else; no endpoint ever returns the token.

## Roles and control (added in 1.1)

* `hello_ok` also carries `role` (`owner` = first phone paired, `trusted`, `guest`), `control` (true if this
  phone may drive the laptop) and, on a fresh pairing, `cred`. Roles are decided by the laptop only.
* Only one phone controls at a time. Input messages (`mv sc zoom bt key combo txt media` and `display` changes)
  from any other phone are ignored. The server sends `{"t":"control","you":bool,"by":"<name>"}` whenever this
  changes. A phone that reconnects keeps control; otherwise a phone must send `take`.
* `devices` entries include `role`.
