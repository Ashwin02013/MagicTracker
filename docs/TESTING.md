# Testing

## Automated (run with `scripts\run-tests.bat`)

| Suite | What it proves |
|---|---|
| `desktop/tests/test_engines.py` | Win32 `INPUT` structs match Windows layout (40 bytes on x64); pointer maths, sub-pixel carry, acceleration, speed cap, smoothing conserves distance; scroll direction; button/key state machines; Unicode incl. surrogate pairs; combos release in reverse order |
| `desktop/tests/test_protocol_security.py` | strict message validation, constant-time token check, local-only addresses, token bucket, auth lockout, config persistence, QR/URL |
| `desktop/tests/test_server.py` | real server over real sockets: unauthenticated clients can do nothing; bad token rejected and never logged; lockout; full input flow; garbage ignored; **buttons/keys released on client disconnect, host disconnect and shutdown**; unpair/rotate; duplicate session; flood cut-off; path-traversal blocked |
| `desktop/tests/test_e2e_browser.py` | (needs Playwright) built web app in headless mobile Chromium with real multi-touch events against the real server: pair, move, tap, scroll, right-click, hold-drag, 3-finger swipes, disconnect mid-drag, typing, shortcuts, media, mouse mode, settings persistence, landscape, wrong token |
| `mobile/tests/*.test.ts` | gesture engine (taps, no click after drag, drag, scroll axis lock, right-click, swipes fire once, no cursor jump when fingers lift, cancel releases button), reconnect backoff, frame batching, text-diff typing, gesture→shortcut map |

What automation **cannot** cover: Windows `SendInput` itself, iOS Safari touch behaviour, haptics, Wi-Fi interruption, Home Screen mode.
The Python input layer is exercised through a recording backend off Windows; on Windows the same code calls `user32!SendInput`.

## Hardware checklist (Windows 11 + iPhone, same Wi-Fi) – tick each

1. [ ] Pair: scan QR → status green with latency
2. [ ] One finger moves the real cursor smoothly, no jumps when you lift and re-place the finger
3. [ ] Single tap = left click
4. [ ] Double tap opens a file / selects a word
5. [ ] Two-finger tap = right click (context menu)
6. [ ] Press-and-hold then move drags a file / window; lifting drops it; no click afterwards
7. [ ] Two-finger vertical scroll in a browser; no cursor movement
8. [ ] Two-finger horizontal scroll (Excel / a wide page)
9. [ ] 3-finger up = Task View, down = Show desktop, left/right = switch virtual desktop (create a 2nd with Win+Ctrl+D)
10. [ ] 4-finger swipes do the configured shortcuts; disable them in Settings and confirm nothing happens
11. [ ] Keyboard: type in Notepad (letters, emoji, accents), Enter, Backspace repeat, arrows
12. [ ] Ctrl+C/V/X/Z/A, Alt+Tab, Win+D buttons; latched Ctrl + typing `a`
13. [ ] Media: play/pause, next/prev, volume ±, mute (YouTube / Spotify)
14. [ ] Turn the phone's Wi-Fi off/on: status shows Reconnecting then Connected without touching anything
15. [ ] Close Safari fully and reopen the MagicTracker page/icon: reconnects
16. [ ] Rotate to landscape and back
17. [ ] Add to Home Screen, launch it: full-screen, connected, settings kept
18. [ ] Press *Disconnect* on the laptop while dragging: item is dropped, button not stuck
19. [ ] Hold a drag and lock the iPhone screen: button released on the laptop within ~10 s (held-button timeout) – or immediately when iOS closes the socket
20. [ ] Tap-test: rest your palm / brush the pad lightly – no accidental clicks at *Normal* sensitivity
