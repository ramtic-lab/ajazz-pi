# AKP153E Protocol Notes

Reverse-engineered from a USBPcap capture of the official Windows app talking to the AKP153E (PID `0x0300:0x3010`, firmware `V3.AKP153E.02.009`). Documenting here in case anyone wants to extend this for other Ajazz models.

## USB structure

The device exposes two HID interfaces:

- **Interface 0** — vendor-specific HID (`bInterfaceProtocol = 0x00`, usage page `0xFFA0`)
  - OUT endpoint `0x03` — host-to-device, max packet size 512
  - IN endpoint `0x82` — device-to-host, max packet size 512
- **Interface 1** — boot keyboard (the device's "default" keystroke output that you configure via the Windows app)
  - On Linux, interface 1 stays silent — events only come through interface 0

We use **interface 0** for everything. Interface 1 is irrelevant on Linux.

## Critical firmware quirk

The AKP153E ships in a "demo mode" where:
- Display shows the Ajazz logo
- Pressing a button toggles the screen on/off
- **No button events are transmitted on either interface**

To exit demo mode, the host must send a specific init sequence. Until then, the device is unusable for input.

The Windows app does the full init automatically; everything else (Linux, custom scripts, even other USB hosts on the same PC) typically does not.

## Init sequence (captured from Windows app)

The full sequence from the Windows app, in order, all on EP `0x03`:

1. **GET_REPORT** control transfer:
   - `bmRequestType = 0xA1` (Device-to-host, Class, Interface)
   - `bRequest = 0x01` (GET_REPORT)
   - `wValue = 0x0100` (Input, Report ID 0)
   - `wIndex = 0` (interface 0)
   - `wLength = 512`
   - Returns the firmware string: `V3.AKP153E.02.009\x00`

2. **DIS** — display init: `b"CRT\x00\x00DIS\x00\x00"` (1024 bytes total, rest zero)

3. **LIG** — set brightness: `b"CRT\x00\x00LIG\x00\x00" + bytes([brightness])` where brightness is 0–100 decimal (often 0x19 = 25, or 0x64 = 100)

4. **QUCMD** — internal mode setup: `b"CRT\x00\x00QUCMD" + bytes([0x1f, 0x11, 0x00, 0x11, 0x00, 0x11])`

5. **LIG again** — same as above

6. **CLE** — clear all images: `b"CRT\x00\x00CLE\x00\x00\x00\xff"`

7. **BAT + JPEG + STP** for each of 15 buttons:
   - `b"CRT\x00\x00BAT\x00\x00" + bytes([size_high, size_low, key_id])` — header announcing the next N bytes are an image
   - JPEG bytes split into 1024-byte packets
   - `b"CRT\x00\x00STP\x00\x00"` — flush
   - Repeat for keys 1 through 15

8. **CONNECT** — final handshake: `b"CRT\x00\x00CONNECT"` (single packet)

After CONNECT, the device starts emitting button events on the IN endpoint.

## Key insight: button images are NOT optional

You'd think image uploads were just cosmetic, but they're not. The device will **not** transmit button events for a key unless that key has had an image uploaded to it. The CONNECT command alone, without prior BAT uploads, doesn't unlock event reporting.

This is why this project ships an `ajazz_replay_essential.bin` blob — it contains 11,949 OUT packets captured from one Windows session, replayed verbatim. That's the simplest reliable way to get the device into "active" mode.

If you want to do a more elegant init (no recorded blob, just dynamically uploaded icons), the sequence works as long as you upload SOMETHING (even a 1-byte JPEG) for each of the 15 keys before CONNECT.

## All commands

Format: `b"CRT\x00\x00" + COMMAND + b"\x00\x00" + payload`
(or the 5-letter QUCMD variant: `b"CRT\x00\x00QUCMD" + payload`)
(or the 7-letter CONNECT: `b"CRT\x00\x00CONNECT"`)

| Command | Length | Purpose |
|---|---|---|
| `DIS` | 3 | Display initialization |
| `LIG` | 3 | Set brightness (1 byte payload, 0–100) |
| `CLE` | 3 | Clear images (2 byte payload — `\x00\xff` clears all) |
| `BAT` | 3 | Begin image upload (3 byte payload: size_hi, size_lo, key_id) |
| `STP` | 3 | End image upload (no payload) |
| `QUCMD` | 5 | Internal init (6 byte fixed payload) |
| `CONNECT` | 7 | Activate event transmission (no payload) |

## Button event packet format

Sent on IN endpoint `0x82`. 512-byte report; significant bytes:

```
Offset  Bytes        Meaning
0-2     "ACK" (0x41 0x43 0x4b)   magic
5-6     "OK"  (0x4f 0x4b)        status
9       byte         key_id (1–15)
10      byte         0x01 = press, 0x00 = release
```

Other bytes are zero or padding. A press generates two reports: one with byte 10 = 0x01 (down), one with byte 10 = 0x00 (up).

## Key ID layout

The device reports key IDs based on physical position, going **column by column from right to left, top to bottom**:

```
Top row:    key 13 | key 10 |  key 7 | key 4 | key 1
Middle row: key 14 | key 11 |  key 8 | key 5 | key 2
Bottom row: key 15 | key 12 |  key 9 | key 6 | key 3
```

(In hex: `0x0d`, `0x0a`, `0x07`, `0x04`, `0x01` across the top row, etc.)

## Image format

JPEGs at 85×85 pixels. The device displays them rotated 90° clockwise relative to upload orientation, so the script rotates source images 90° CCW before encoding. There also appears to be a slight render offset (~2-5 pixels) that varies per unit; see `ICON_SHIFT_X` / `ICON_SHIFT_Y` in `smart-remote.py`.

JPEGs can be up to 65535 bytes (16-bit size field in BAT command). Quality 85 produces ~1–2 KB per icon, well under the limit.
