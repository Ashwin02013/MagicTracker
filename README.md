<p align="center">
  <img src="desktop/airtrack/assets/logo.png" width="120" alt="MagicTracker logo">
</p>

<h1 align="center">MagicTracker</h1>

<p align="center">
  Turn your phone into a wireless <b>trackpad, mouse, keyboard and media remote</b> for your laptop.<br>
  No app to install on the phone. Free. Works over your own Wi-Fi, a phone hotspot or USB tethering.
</p>

<p align="center">
  <img src="docs/images/overview.png" alt="MagicTracker phone app: Trackpad, Mouse, Keyboard and Media screens">
</p>

---

## What is it?

MagicTracker has two parts:

| Part | What it is |
|---|---|
| **Companion app** (on your laptop) | A small Python program with a window and tray icon. It shows a QR code, runs a tiny local web server, and turns messages from your phone into real mouse and keyboard input. |
| **Phone app** (in your phone's browser) | A React + TypeScript web app (PWA). You open it by scanning the QR code, and can add it to your Home Screen to run full-screen. Nothing is installed from an app store. |

Everything stays on your local network. There is no cloud service, no account and no internet relay.

## Features

**Trackpad**
- One-finger cursor movement with adjustable speed, acceleration and smoothing
- Tap = click, double tap = double click, two-finger tap = right click
- Press and hold to drag, tap-and-drag to select text, optional drag lock
- Two-finger scrolling (natural scroll by default, axis-locked, adjustable speed)
- Pinch to zoom, either the app under the cursor (like a laptop touchpad) or the whole screen (Windows magnifier)
- Three- and four-finger swipes for Task View, Show desktop, app switching and virtual desktops (all remappable)

**Mouse, keyboard and media**
- Mouse tab with Left / Middle / Right buttons, click-and-hold latching, scroll rail and speed sliders
- Keyboard tab with text input that handles autocorrect and dictation, latching Ctrl / Alt / Shift / Win, a shortcut grid and arrow / Esc / Tab keys
- Media controls: play/pause, next, previous, volume up/down, mute

**Computer controls**
- Rotate the computer's display from the phone (Windows), with an automatic "Keep changes?" revert
- Keep-phone-awake option so the phone does not lock while you are using it

**Security and devices**
- QR pairing with a random secret; after pairing each phone gets its own credential
- New phones must be approved with a click on the laptop
- Roles: the first phone is the **owner**; only the owner can disconnect or unpair others
- Only **one phone controls at a time**, with a "Take control" button and safe hand-over (held keys and buttons are released)
- Rate limits, message validation, origin checks, private-network-only server
- Closing the laptop app disconnects every phone, and any held key or button is released

**Diagnostics**
- Settings → Diagnostics shows real measurements only: latency, heartbeats lost, time connected, reconnects

## Quick start (Windows)

### Option A: installer (easiest, nothing else needed)

**1. Download.** Go to the [Releases page](../../releases/latest) and download **`MagicTracker-Setup-1.1.0.exe`** (under **Assets**).

**2. Install.** Double-click the file. If Windows shows a blue "Windows protected your PC" screen, click **More info → Run anyway**. The installer is not code-signed yet, so Windows does not recognise the publisher. Then press **Next → Install → Finish**. Tick **Start MagicTracker when Windows starts** if you want it ready every time you sign in, and click **Allow** on the firewall prompt (needed so your phone can reach the laptop on your local network).

**3. Open MagicTracker.** Start it from the Desktop shortcut or the Start menu. A window with a QR code appears, and an icon shows in the system tray near the clock.

<p align="center"><img src="docs/images/laptop-window.png" width="420" alt="MagicTracker window on the laptop showing the pairing QR code"></p>

**4. Connect your phone.** Put the phone on the same Wi-Fi as the laptop, or on the laptop's hotspot or USB tethering. Scan the QR code with the Camera app and tap the link. Then use **Add to Home Screen** so it opens full-screen like an app.

<p align="center"><img src="docs/images/pair.png" width="260" alt="Pairing screen on the phone"></p>

**5. Approve the phone.** The laptop asks you to allow the new phone. Click **Yes**, and the trackpad opens on the phone.

<p align="center"><img src="docs/images/trackpad.png" width="260" alt="Trackpad on the phone"></p>

For the full walkthrough with every screen, see [Connect your phone](#connect-your-phone-step-by-step).

**Using the app after installing**
- Closing the window keeps MagicTracker running in the system tray (near the clock). Right-click the tray icon to show the window or quit.
- Your phone must be on the same Wi-Fi as the laptop, or on the laptop's hotspot or USB tethering.
- To uninstall: Windows **Settings → Apps → Installed apps → MagicTracker → Uninstall**. This also removes the firewall rule.

### Option B: run from source
1. Install [Python 3.10+](https://www.python.org/downloads/) (tick "Add to PATH").
2. Double-click `scripts\install.bat`. It creates a virtual environment, installs the dependencies, opens the firewall for your local network and creates shortcuts.
3. Open **MagicTracker** from the Desktop or Start menu.

macOS and Linux: run `bash scripts/install-macos.sh` or `bash scripts/install-linux.sh`, then `bash scripts/launch.sh`.
See [docs/SETUP.md](docs/SETUP.md) for details.

## Connect your phone (step by step)

<p align="center"><img src="docs/images/steps.png" alt="Pairing, trackpad and take-control screens"></p>

**Step 1. Open MagicTracker on the laptop.**
A window opens with a **QR code** and the address of your laptop (for example `http://192.168.1.20:8765`). A tray icon appears near the clock.

**Step 2. Put the phone and laptop on the same network.**
Same Wi-Fi, or the laptop connected to the phone's hotspot, or USB tethering (see the table below).

**Step 3. Scan the QR code.**
Use the phone's camera app and open the link, or open the page and tap **Scan QR code**.

**Step 4. Approve the phone on the laptop.**
The phone shows *"Waiting for approval"*. Click **Yes** in the MagicTracker window on the laptop. This protects you from strangers on the same Wi-Fi.

**Step 5. Use it.**
You land on the **Trackpad** screen. Use the bottom bar to switch to Mouse, Keyboard or Media.

**Step 6 (optional). Add it to your Home Screen.**
- iPhone: open the page in Safari, tap **Share → Add to Home Screen**.
- Android: Chrome menu **⋮ → Add to Home screen** (open the page in Chrome itself, not inside another app).

<p align="center"><img src="docs/images/pair.png" width="260" alt="The pairing screen on the phone"></p>

### Which networks work?

| Setup | Works? |
|---|---|
| Phone and laptop on the **same Wi-Fi** | Yes |
| **Laptop connected to the phone's hotspot** | Yes |
| **USB tethering** (phone shares internet over a cable) | Yes |
| Different Wi-Fi networks / phone on mobile data | No (by design, nothing is exposed to the internet) |

## Using it

### Trackpad, mouse, keyboard and media

<table>
<tr>
<td align="center"><img src="docs/images/trackpad.png" width="220" alt="Trackpad"><br><b>Trackpad</b><br>gestures anywhere on the pad</td>
<td align="center"><img src="docs/images/mouse.png" width="220" alt="Mouse"><br><b>Mouse</b><br>buttons, scroll rail, speed sliders</td>
<td align="center"><img src="docs/images/keyboard.png" width="220" alt="Keyboard"><br><b>Keyboard</b><br>text box and shortcut grid</td>
<td align="center"><img src="docs/images/media.png" width="220" alt="Media"><br><b>Media</b><br>play, skip, volume</td>
</tr>
</table>

### Gestures

| Gesture | Action |
|---|---|
| 1 finger move | Move the cursor |
| Tap / double tap | Left click / double click |
| Press and hold, then move | Drag (lifting releases) |
| 2 fingers move | Scroll |
| 2-finger tap | Right click |
| Pinch | Zoom the app under the cursor (or the whole screen, see Settings) |
| 3-finger swipe | Up: Task View · Down: Show desktop · Left/right: switch apps |
| 4-finger swipe | Up/down: Win+Up / Win+Down · Left/right: next / previous virtual desktop |

Turn the phone sideways for a wider trackpad. In landscape, the **Speed** button at the top-right opens the cursor and scroll speed sliders:

<p align="center"><img src="docs/images/landscape-speed.png" width="640" alt="Landscape mode with the speed panel open"></p>

### Settings and diagnostics

Tap the gear icon for pointer speed and acceleration, scrolling, gestures, display rotation, device management and a **Diagnostics** panel (real measurements only).

<table>
<tr>
<td align="center"><img src="docs/images/settings.png" width="260" alt="Settings"></td>
<td align="center"><img src="docs/images/diagnostics.png" width="260" alt="Diagnostics"></td>
<td align="center"><img src="docs/images/take-control.png" width="260" alt="Take control banner"></td>
</tr>
<tr>
<td align="center">Settings</td>
<td align="center">Devices and diagnostics</td>
<td align="center">Only one phone controls at a time</td>
</tr>
</table>

### The laptop window

The MagicTracker window shows the QR code, which phones are connected, a log, and buttons such as **Fix phone connection**. Closing the window quits the app and disconnects every phone.

More detail: [docs/SETUP.md](docs/SETUP.md#5-everyday-use).

## How it works

<p align="center"><img src="docs/images/how-it-works.svg" alt="How MagicTracker works: phone browser to laptop server over the local network"></p>

- The laptop serves the phone web app and the WebSocket from **one port (8765)**.
- The phone sends small JSON messages; the server validates every one before any input is injected.
- Windows input uses the `SendInput` API through `ctypes`; screen zoom uses the Windows Magnification API.
- The full message list is in [docs/PROTOCOL.md](docs/PROTOCOL.md).

## Project layout

```
desktop/            Python companion app
  airtrack/           server, input engines, security, config, Tk UI, built web app (web/)
  tests/              unit, protocol, security and browser end-to-end tests
mobile/             Phone app source (React + TypeScript + Vite)
  src/                gestures, UI components, networking, state
docs/               SETUP, PROTOCOL, SECURITY, TESTING, TROUBLESHOOTING
scripts/            installers, launchers, build scripts
```

Screenshots in this README are taken from the real phone app running against the real server.

The Python package folder is still named `airtrack` (the app's earlier name) so that nothing breaks. The product is called MagicTracker.

## Development

Requirements: Python 3.10+, Node 18+ (Node is only needed to change the phone app).

```bash
# desktop
cd desktop
python -m venv .venv && .venv/Scripts/activate      # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt pytest
python -m pytest -q tests                           # see docs/TESTING.md
python -m airtrack --no-gui                         # headless server (auto-accepts new phones)

# phone app
cd mobile
npm ci
npx tsc --noEmit && npx vitest run
npm run build                                       # writes the web app into desktop/airtrack/web
```

The built phone app is committed in `desktop/airtrack/web/`, so the companion app runs without Node.

### Build the installer (Windows)

Double-click `scripts\build-installer.bat`. It builds `MagicTracker.exe` with PyInstaller and wraps it with Inno Setup
(installed automatically with `winget` if missing). The result is `MagicTracker-Setup-<version>.exe` on your Desktop.
`scripts\build-exe.bat` builds only the single `.exe`.

## Security

- Traffic on your local network is **not encrypted** (plain HTTP/WebSocket). Use networks you trust: your own Wi-Fi, a phone hotspot or USB tethering.
- The server only accepts connections from private/local addresses. **Never port-forward it to the internet.**
- Each phone gets its own credential; unpairing a phone also rotates the QR code. Only the owner phone can manage other devices.

Details and limitations: [docs/SECURITY.md](docs/SECURITY.md).

## Known limitations

- Windows is the most tested platform. macOS and Linux support has only been tested with automated tests.
- Windows blocks injected input for **administrator windows, UAC prompts, the lock screen and Ctrl+Alt+Del** unless MagicTracker itself runs as administrator.
- iPhone Safari (plain HTTP) cannot use some features such as the Screen Wake Lock API; a silent-video workaround keeps the screen on instead. iOS has no vibration API, so haptics are best effort.
- The installer is not code-signed, so Windows SmartScreen shows a warning the first time.
- Phone and laptop must be on the same network; internet access is not supported.

More: [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Troubleshooting (short version)

| Problem | Try this |
|---|---|
| Phone cannot open the page | Same Wi-Fi? Click **Fix phone connection** in the laptop window (allows the firewall) |
| Changes do not show after an update | Fully quit MagicTracker from the tray icon and start it again |
| Phone says "Waiting for approval" | Click **Yes** in the MagicTracker window on the laptop |
| Another phone has control | Tap **Take control** on the banner |

## Contributing

Issues and pull requests are welcome. Please run the desktop and phone tests (above) before opening a pull request.

## License

[MIT](LICENSE). The logo is a third-party illustration; check its license before redistributing the project publicly.