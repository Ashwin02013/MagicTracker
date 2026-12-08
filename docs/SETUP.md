# MagicTracker – setup

MagicTracker turns any phone or tablet with a browser (iPhone, Android, iPad) into a wireless trackpad for a Windows, macOS or
Linux computer. It runs entirely on your local network: no internet, no accounts, no App Store, no cost.

```
airtrack/
  desktop/   Windows / macOS / Linux companion (Python)   desktop/airtrack/{server,input,security,pairing,config,ui}
  mobile/    iPhone web app (React + TS)  mobile/src/{gestures,net,components,config,types,state}
  scripts/   install / launch / build / test scripts
  docs/      this folder
```

## 1. Install on the computer (once)

### Windows 10/11

1. Double-click `scripts\install.bat` and click **Yes** on the Windows prompt (it needs permission to open the firewall port).
   It installs Python 3.12 for you if the computer has none, creates a private environment (`desktop\.venv`) with `aiohttp`,
   `qrcode`, `Pillow`, `pystray` (all free), allows MagicTracker through the firewall on private networks, and puts an
   **MagicTracker icon on the Desktop and in the Start menu**.
2. Open MagicTracker from that icon. The window shows the QR code. **Closing the window quits MagicTracker and disconnects the phone**
   (tick *Keep running in the tray when I close the window* if you prefer it to stay in the background).

To remove everything later, run `scripts\uninstall.bat`.

### Share it with a friend

Run `scripts\make-share-package.bat`. It creates `MagicTracker-for-friends.zip` on your Desktop without your private files
(each computer creates its own pairing code). Your friend unzips it anywhere, double-clicks `scripts\install.bat`, and gets
the same Desktop icon. They need no Node.js and no technical setup.

### macOS

1. Install **Python 3.10+** from python.org (it includes the window toolkit) or `brew install python python-tk`.
2. In Terminal: `bash scripts/install-macos.sh`, then `bash scripts/launch.sh`.
3. Allow **System Settings → Privacy & Security → Accessibility** for Terminal (or Python), then quit and start MagicTracker again.
   Allow *incoming network connections* when macOS asks.

Mac notes: Windows-style shortcuts are translated (Ctrl+C becomes Cmd+C, Win+Tab becomes Mission Control, Alt+Tab becomes Cmd+Tab,
Ctrl+Tab stays Control+Tab). Volume and media keys need the `pyobjc-framework-Cocoa` package the installer adds. There is no tray
icon on macOS; the window and Dock icon are used.

### Linux (X11 and Wayland)

1. `bash scripts/install-linux.sh` (asks for sudo once: it adds a udev rule so MagicTracker can create a virtual mouse and keyboard,
   adds you to the `input` group, and opens the firewall port on the local network if ufw/firewalld is active).
2. Log out and back in once if the installer says you were added to the `input` group.
3. `bash scripts/launch.sh`. For a tray icon on GNOME install the *AppIndicator* extension; without it the window still works.

Linux notes: plain letters, digits and symbols are typed as US-layout key presses; other characters use Ctrl+Shift+U unicode entry
(works in GTK apps; some terminals and Qt apps ignore it).

Node.js is **not** needed: the phone app is already built into `desktop\airtrack\web`.
Install Node only if you edit `mobile\src` and want to rebuild with `scripts\build-web.bat`.

If Windows shows a firewall prompt, tick **Private networks** and click *Allow access*.
Your Wi-Fi must be set to the **Private** network profile (Settings → Network & internet → Wi-Fi → your network).

## 2. Pair the iPhone

1. Connect the iPhone to the **same Wi-Fi** as the laptop.
2. Open the phone's **Camera**, point it at the QR code, tap the banner. The browser opens MagicTracker and connects.
   If iOS asks to allow **Local Network** access, allow it. On Android use Chrome; a QR scanner or Google Lens also works.
3. The status turns green: *Connected · 12 ms*. Use the bottom tabs: Trackpad, Mouse, Keyboard, Media.

The QR code contains `http://<laptop-ip>:8765/?t=<pairing token>`. The token is saved on the phone, so next time
you can simply reopen the page/app. Use *New pairing code* on the laptop to invalidate every phone, or *Unpair* in the phone's
Settings → Connection.

If the laptop has several adapters (VPN, WSL, Hyper-V), choose the Wi-Fi address from the *IP address* menu in the window.

## 3. Add to Home Screen (full-screen app)

Open the pairing link in **Safari** (not an in-app browser), tap **Share → Add to Home Screen → Add**.
The icon launches MagicTracker full-screen without Safari's address bar. Do this from the page you reached by scanning
the QR code, so the pairing token is carried into the Home Screen app.

## 4. Start with Windows

Tick **Start with Windows** (and optionally **Start minimized to tray**) in the MagicTracker window. It adds a per-user
`Run` registry entry; no admin rights, no services. Untick to remove it.

## 5. Everyday use

| Gesture | Action |
|---|---|
| 1 finger move | move cursor (relative, with acceleration) |
| tap / double tap | left click / double click |
| press and hold ≈ 0.4 s, then move | drag; lifting your finger releases the button |
| 2 fingers move | scroll (axis-locked vertical or horizontal) |
| 2-finger tap | right click |
| 3-finger swipe | up Task View · down Show desktop · left/right switch between open apps and windows (Chrome, Brave, File Explorer ...). Swipe again quickly to keep stepping through them |
| 4-finger swipe | up Win+Up · down Win+Down · left/right next / previous virtual desktop |

All gestures can be remapped in Settings (for example 3-finger left/right to browser tabs or virtual desktops). Scrolling follows your
fingers (natural, like a laptop touchpad); change it with Settings → Natural scrolling.

Mouse tab: Left/Mid/Right buttons (they behave like physical buttons: hold = hold), Drag lock, Click & hold (latches a button
until tapped again), scroll rail and scroll buttons, speed sliders.
Keyboard tab: tap the box to open the iPhone keyboard; Ctrl/Alt/Shift/Win latch for the next key; shortcut grid; arrows, Esc, Tab, etc.

## Rotate the computer's screen from the phone

Settings → **Computer display → Display orientation** offers the same four choices as Windows: Landscape, Portrait,
Landscape (flipped), Portrait (flipped). After a change a **Keep changes?** box appears; if you do nothing for 15 seconds
the computer goes back to the previous orientation (also when MagicTracker is closed), so you can never get stuck sideways.
It rotates the main display. Windows and Linux with X11 are supported. Wayland and macOS do not allow apps to rotate the
screen, so the menu is disabled there with an explanation.

## 6. No Wi-Fi? Use the phone's hotspot or USB tethering

Bluetooth cannot be used directly: iPhone Safari has no Bluetooth access, and a web page cannot make a phone act as a
Bluetooth mouse. Instead, the phone can create the network itself. MagicTracker then works exactly the same.

| Option | How |
|---|---|
| **Hotspot (Wi-Fi)** | Turn on Personal Hotspot (iPhone) / Mobile hotspot (Android). Join it from the computer. Done. |
| **USB tethering** | Plug the phone into the computer. iPhone: Settings → Personal Hotspot → Allow Others to Join. Android: Settings → Network → Hotspot & tethering → USB tethering. Windows needs Apple Devices / iTunes for the iPhone driver. |
| **Bluetooth tethering** | Pair the phone and computer over Bluetooth, then use the phone's Bluetooth tethering / Personal Hotspot over Bluetooth. MagicTracker only sees it as a network. |

After the computer joins, the MagicTracker window notices the new address within a few seconds and redraws the QR code; then scan it
as usual. This also works when the Wi-Fi router changes the computer's address: the QR code follows the current address.
No mobile data is used for MagicTracker traffic; it stays between the two devices. Some Android hotspots block devices from
talking to each other ("client isolation"); turn that option off if the phone cannot reach the computer.

## 7. Honest iOS limitations

* **No HTTPS, so Safari treats the page as an insecure context.** That is expected on a LAN address. Everything MagicTracker
  needs (WebSocket, Pointer Events, localStorage, Add to Home Screen) works; Service Workers, the Wake Lock API and the
  async Clipboard API do not. Consequences: the app needs the laptop to be running to load (no offline cache), and the
  iPhone may auto-lock after its normal Auto-Lock time while you are not touching it (raise it in Settings → Display & Brightness).
* **Safari does not deliver every physical key event.** Text is therefore sent by comparing the typing box before/after
  each edit (handles autocorrect and dictation), and modifier combinations come from the on-screen Ctrl/Alt/Shift/Win and
  shortcut panel.
* **Haptics:** iOS has no Vibration API in Safari. MagicTracker uses the iOS 17.4+ switch-control haptic as a best effort; on
  older iOS the toggle does nothing.
* **Background:** iOS suspends web pages when you leave them; MagicTracker reconnects as soon as you return.
* **Local Network permission:** if iOS blocked it, enable it in Settings → Privacy & Security → Local Network.
* **Other operating systems:** Windows is the most tested. macOS and Linux support is new and has only been tested with
  automated unit tests, not on a real Mac or Linux desktop yet. Please report anything that misbehaves.
* **Windows limits:** injected input cannot control elevated (administrator) windows, UAC prompts, the lock screen or
  Ctrl+Alt+Del. Run MagicTracker elevated only if you need the first.
* SendInput relative moves pass through Windows' own *Enhance pointer precision*. If movement feels uneven, turn it off in
  Settings → Bluetooth & devices → Mouse → Additional mouse settings → Pointer Options, and set MagicTracker acceleration to taste.
* The server binds all adapters but refuses any non-private peer address. It is never meant to be port-forwarded.

## 8. Development

```
scripts\run-tests.bat                    # (macOS/Linux: scripts/run-tests.sh) Python unit/integration tests + web unit tests
cd mobile && npm run dev                 # hot-reload UI (proxies /ws to a running companion on 8765)
scripts\build-web.bat                    # rebuild desktop\airtrack\web
python -m airtrack --no-gui              # headless (prints an ASCII QR code); with AIRTRACK_DRY_RUN=1 it only prints events instead of moving the cursor
```
Optional browser end-to-end test: `pip install playwright && python -m playwright install chromium`, then run the Python tests.

## Pairing from inside the app

The *Pair with your laptop* screen has a **Scan QR code** button. It opens the iPhone camera; photograph the QR code
shown on the laptop and the app pairs itself. (Safari does not allow a live camera view on a plain `http://` address,
so it works from a photo.) If the photo can't be read, tap *Or paste the pairing link* and paste the link instead.
This is the way to pair the Home Screen app, which keeps its own storage separate from Safari.
