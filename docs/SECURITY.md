# MagicTracker security model

## What is protected
Anyone who can send mouse and keyboard input to your laptop controls it. Everything below exists to make sure
only phones you approved can do that.

## Authentication
* **Pairing token** (QR code): random 256-bit value. It only lets a *new* phone ask to join.
* **Device credential**: after pairing, each phone gets its own random secret. Only a SHA-256 hash is stored on
  the laptop; the phone keeps the secret in its browser storage. Reconnects use it instead of the pairing token.
* **Approval**: with the MagicTracker window open, a new phone must be accepted by clicking Yes on the laptop.
* **Unpairing** deletes that phone's credential, blocks its id and rotates the pairing token, so the old QR code
  stops working. "New pairing code" in the window additionally clears every phone's credential.
* Wrong credentials are rate limited per IP (5 failures, then a 60 s lockout).

## Authorization
* First paired phone = **owner**; later phones = **trusted**. Only the owner can disconnect or unpair other
  phones (any phone can unpair itself). Roles are stored and checked on the laptop; a phone cannot claim one.
* Only one phone drives the laptop at a time. Taking over releases the previous phone's held buttons and keys.

## Network
* The server only answers private/loopback/link-local addresses, so a mistaken port-forward still serves nobody
  on the internet.
* WebSocket connections from another website (cross-origin) are refused.
* Responses carry a Content-Security-Policy, `X-Frame-Options: DENY`, `nosniff` and `no-referrer`.
* Frames are limited to 8 KiB, every message is validated, and each connection is rate limited.
* The firewall rule is limited to the local subnet.

## Known limitations (please read)
* **Traffic is not encrypted** (plain HTTP/WS on your local network). Anyone on the same Wi-Fi who can capture
  traffic could read the pairing token or credentials. Use a network you trust (your own Wi-Fi, a phone hotspot,
  USB tethering). HTTPS needs a certificate the phone trusts; browsers show a warning for self-made ones on a
  home network, so it is not enabled yet.
* The pairing QR code contains the pairing token, and the Add-to-Home-Screen flow puts it in the page address.
  Treat the QR code as private and use "New pairing code" if it was photographed.
* Windows cannot send input to elevated (administrator) windows or the secure desktop (lock screen, UAC) from
  a normal program. Run MagicTracker as administrator only if you need that.
* Key names are limited to a fixed list; the phone can never run commands or send arbitrary programs.
* Tested here: automated tests (server, protocol, roles, approval, e2e in a desktop browser). Not yet tested on
  real iPhones, Android phones, macOS or Linux machines for these security changes.
