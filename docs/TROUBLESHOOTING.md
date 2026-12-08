# Troubleshooting

| Symptom | Fix |
|---|---|
| Phone shows *Connecting… / Reconnecting…* forever | Same Wi-Fi? Router **AP/client isolation** (common on guest Wi-Fi) blocks phone↔laptop traffic – use the main network. On the laptop set the network to **Private**, run `scripts\install.bat` as Administrator (firewall rule) or allow the prompt. |
| Camera QR opens a page that cannot be reached | Wrong IP selected. Pick the Wi-Fi address in the *IP address* menu (VPN / WSL / Hyper-V adapters can confuse detection). Test `http://<ip>:8765` in the laptop's own browser first. |
| *Pairing expired* on the phone | Token was regenerated or the phone was unpaired. Scan the QR code again. |
| *Port already in use* / app won't start | MagicTracker may already be running (check the tray). Otherwise start with `scripts\launch-debug.bat --port 8800` and re-scan the QR code. If you change the port, update the firewall rule port. |
| iOS asks about Local Network | Allow it. If you refused: Settings → Privacy & Security → Local Network → enable Safari / MagicTracker. |
| Connected but cursor doesn't move in one program | That window is running as Administrator (UIPI blocks injected input). Start MagicTracker as Administrator, or use the program non-elevated. The connection log shows *Input injection failed* when this happens. |
| Cursor too fast/slow or uneven | Adjust *Cursor sensitivity / acceleration* in settings. Disable Windows *Enhance pointer precision* for consistent feel. |
| Scrolling feels backwards | Settings → Scrolling → **Natural scrolling**. |
| Taps register as clicks while scrolling / or taps are missed | Settings → **Tap sensitivity** (Forgiving = easier taps, Strict = fewer accidental clicks). |
| Double-click doesn't open items | Windows' own double-click speed applies (Mouse → Additional mouse settings → Buttons). Tap faster, or raise the Windows slider. |
| Safari zooms or the page scrolls | Add MagicTracker to the Home Screen (full-screen). Never double-tap outside the pad. |
| No keyboard appears | Tap inside the typing box on the Keyboard tab. Hardware-keyboard-only iPads: use the shortcut panel. |
| Haptics do nothing | Needs iOS 17.4+ and the *Haptic feedback* toggle; Low Power Mode and Silent Mode can reduce haptics. |
| Home Screen app says *Pair with your laptop* | It was added from a page without the token. Open the Home Screen app, tap **Scan QR code**, and take a photo of the QR on the laptop (or tap *Or paste the pairing link*). No need to delete the icon. |
| Phone disconnects after a minute of inactivity | iOS suspended the page. Reopen MagicTracker – it reconnects automatically. Increase Auto-Lock. |
| Windows blocks `.bat` / Python not found | *More info → Run anyway* in SmartScreen. Install Python 3.11+ with *Add to PATH*, then rerun `install.bat`. |
| App crashes at start with no window | See `%APPDATA%\MagicTracker\airtrack.log` (or `%APPDATA%\AirTrack\` on a computer that used the old name), or run `scripts\launch-debug.bat`. |
| A mouse button seems stuck | Tap the pad once. MagicTracker releases everything on disconnect/exit; Mouse tab *Drag lock* / *Click & hold* chips show if something is latched on purpose. |
| Linux: *Cannot open /dev/uinput* | Run `bash scripts/install-linux.sh`, then log out and back in (you must be in the `input` group). |
| macOS: phone connects but nothing moves | Allow Terminal / Python in System Settings → Privacy & Security → Accessibility, then restart MagicTracker. |
| Computer joined the phone's hotspot but the phone cannot open the page | Wait a few seconds for the QR code to refresh and scan it again. On Android turn off hotspot client isolation. |

Logs never contain the pairing token. The configuration (including the token, readable only by you) is stored in
`%APPDATA%\MagicTracker\config.json`; delete it to reset everything.
