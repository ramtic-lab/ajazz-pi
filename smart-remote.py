#!/usr/bin/env python3
"""
Smart TV Remote: Ajazz AKP153E + Raspberry Pi 5 + GPIO IR transmitter.

Reads button presses via libusb (interface 0 / vendor HID), runs IR commands
through /dev/lirc0, and optionally replaces the device's button icons with
custom images at startup.

Usage:
    python3 smart-remote.py /path/to/ajazz_replay_essential.bin

See README.md and docs/SETUP.md for the full setup.
"""
import sys, os, time, subprocess, io
import usb.core, usb.util

# ============================================================
# CONFIG — edit paths to match your setup
# ============================================================

VID, PID = 0x0300, 0x3010
EP_OUT = 0x03
EP_IN  = 0x82

# Paths — defaults assume the script runs from the repo root.
# Override with environment variables if your layout differs.
REPO_DIR  = os.environ.get("AJAZZ_PI_DIR", os.path.dirname(os.path.abspath(__file__)))
IR_DEVICE = os.environ.get("AJAZZ_IR_DEVICE", "/dev/lirc0")
IR_DIR    = os.environ.get("AJAZZ_IR_DIR",    os.path.join(REPO_DIR, "ir-codes"))
ICONS_DIR = os.environ.get("AJAZZ_ICONS_DIR", os.path.join(REPO_DIR, "icons"))

# Icon centering compensation (pixels). Adjust if icons look off-center.
#   shift_x positive = move icon RIGHT on device
#   shift_x negative = move icon LEFT
#   shift_y positive = move icon DOWN
#   shift_y negative = move icon UP
ICON_SHIFT_X = -5
ICON_SHIFT_Y = 4

# IR sequencing timing (seconds)
IR_DELAY           = 0.15   # between consecutive IR sends in a sequence
AUTO_CONFIRM_DELAY = 1.5    # numpad auto-selects after this idle time
BACK_REPEAT_DELAY  = 0.25   # between BACKs when clearing state
NUMPAD_OPEN_DELAY  = 0.5    # wait for numpad to appear after pressing 123
POWER_TO_FAV_DELAY = 5.0    # wait for TV to boot before pressing FAV

# ============================================================
# IR SENDING
# ============================================================

def send_ir(filename):
    filepath = os.path.join(IR_DIR, filename)
    try:
        subprocess.run(
            ["ir-ctl", "-d", IR_DEVICE, f"--send={filepath}"],
            check=True, timeout=5,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        print(f"  IR sent: {filename}")
    except Exception as ex:
        print(f"  IR ERROR sending {filename}: {ex}")

# ============================================================
# CHANNEL SWITCHING (numpad navigation with shortest path)
# ============================================================
#
# Many cable boxes have a quirky numeric input where you navigate a 0-9
# numpad with LEFT/RIGHT and select with OK. This function automates
# the navigation to enter any channel number.
#
# Tweak the IR codes (tv-back/tv-123/tv-left/tv-right/tv-ok) and timing
# constants above to match your setup.

NUMPAD_POSITIONS = {'1':0, '2':1, '3':2, '4':3, '5':4,
                    '6':5, '7':6, '8':7, '9':8, '0':9}

def shortest_moves(from_digit, to_digit):
    """Return (direction, count) for the shortest wraparound path on the numpad."""
    fp = NUMPAD_POSITIONS[from_digit]
    tp = NUMPAD_POSITIONS[to_digit]
    if fp == tp:
        return ('right', 0)
    right = (tp - fp) % 10
    left  = (fp - tp) % 10
    return ('right', right) if right <= left else ('left', left)

def send_channel(channel_str):
    print(f">>> Channel {channel_str}")

    print("  BACK x6 (clean state)")
    for _ in range(6):
        send_ir("tv-back.txt")
        time.sleep(BACK_REPEAT_DELAY)
    time.sleep(0.3)

    print("  Opening numpad (123)")
    send_ir("tv-123.txt")
    time.sleep(NUMPAD_OPEN_DELAY)

    current = '1'  # numpad always starts on 1 after pressing 123
    for digit in channel_str:
        direction, count = shortest_moves(current, digit)
        if count > 0:
            ir_file = "tv-right.txt" if direction == 'right' else "tv-left.txt"
            print(f"  {direction.upper()} x{count} -> '{digit}'")
            for _ in range(count):
                send_ir(ir_file)
                time.sleep(IR_DELAY)
        print(f"  OK (select '{digit}')")
        send_ir("tv-ok.txt")
        time.sleep(IR_DELAY)
        current = digit

    print(f"  Wait {AUTO_CONFIRM_DELAY}s for auto-confirm")
    time.sleep(AUTO_CONFIRM_DELAY)

    print("  BACK (close numpad)")
    send_ir("tv-back.txt")
    print(f">>> Channel {channel_str} done\n")

def power_on_with_fav():
    """Turn TV on, wait for it to boot, then press FAV (HDMI/input switch)."""
    print(">>> Power ON + FAV")
    send_ir("tv-power.txt")
    print(f"  Wait {POWER_TO_FAV_DELAY}s for TV boot")
    time.sleep(POWER_TO_FAV_DELAY)
    send_ir("tv-fav.txt")
    print(">>> Power on + FAV done\n")

# ============================================================
# BUTTON -> ACTION MAPPING
# ============================================================
#
# Key IDs come from byte 9 of the input ACK packet (1..15 / 0x01..0x0f).
# Physical layout (key IDs going column-by-column, top-to-bottom,
# right-to-left as the user sees the device):
#
#   |  13  |  10  |  07  |  04  |  01  |
#   |  14  |  11  |  08  |  05  |  02  |
#   |  15  |  12  |  09  |  06  |  03  |
#
#   | 0x0d | 0x0a | 0x07 | 0x04 | 0x01 |
#   | 0x0e | 0x0b | 0x08 | 0x05 | 0x02 |
#   | 0x0f | 0x0c | 0x09 | 0x06 | 0x03 |
#
# Edit the dictionary below to suit your needs. Each value is a callable
# (use `lambda` for one-off actions) that runs when the key is pressed.

KEY_ACTIONS = {
    0x01: lambda: send_ir("tv-channelup.txt"),
    0x02: lambda: send_ir("tv-channeldown.txt"),
    0x03: lambda: power_on_with_fav(),
    0x04: lambda: send_channel("130"),
    0x05: lambda: send_channel("126"),
    0x06: lambda: send_ir("tv-fav.txt"),
    0x07: lambda: send_channel("76"),
    0x08: lambda: send_channel("164"),
    0x09: lambda: send_channel("140"),
    0x0a: lambda: send_channel("37"),
    0x0b: lambda: send_channel("168"),
    0x0c: lambda: send_channel("116"),
    0x0d: lambda: send_channel("230"),
    0x0e: lambda: send_channel("242"),
    0x0f: lambda: send_channel("246"),
}

# ============================================================
# DEVICE COMMS
# ============================================================

def write_packet(dev, payload_bytes):
    """Send a single 1024-byte packet to OUT endpoint (auto-padded)."""
    buf = bytearray(1024)
    buf[:len(payload_bytes)] = payload_bytes
    dev.write(EP_OUT, bytes(buf), timeout=2000)

def init_device(replay_path):
    """Find device, claim interface 0, replay captured init."""
    size = os.path.getsize(replay_path)
    n_packets = size // 1024
    print(f"Replay file: {replay_path} ({n_packets} packets)")

    dev = usb.core.find(idVendor=VID, idProduct=PID)
    if dev is None:
        raise SystemExit("Ajazz not found. Plug it in.")

    try:
        if dev.is_kernel_driver_active(0):
            dev.detach_kernel_driver(0)
            print("Detached kernel driver from interface 0")
    except Exception as ex:
        print(f"detach: {ex}")

    try:
        dev.set_configuration()
    except usb.core.USBError as ex:
        print(f"set_configuration: {ex}  (often harmless)")

    usb.util.claim_interface(dev, 0)
    print("Claimed interface 0")

    try:
        fw = dev.ctrl_transfer(0xA1, 0x01, 0x0100, 0, 512, timeout=1000)
        print(f"Firmware: {bytes(fw).decode('ascii', errors='replace').strip(chr(0))}")
    except Exception as ex:
        print(f"GET_REPORT: {ex}")

    print(f"Replaying {n_packets} packets...")
    t0 = time.time()
    with open(replay_path, "rb") as f:
        sent = 0
        while True:
            chunk = f.read(1024)
            if not chunk: break
            if len(chunk) < 1024:
                chunk = chunk + b"\x00" * (1024 - len(chunk))
            try:
                dev.write(EP_OUT, chunk, timeout=2000)
            except usb.core.USBError as ex:
                print(f"write failed at packet {sent}: {ex}")
                break
            sent += 1
    print(f"Init done in {time.time()-t0:.1f}s")
    return dev

def drain_input(dev):
    """Discard any queued input reports (e.g. presses during a long action)."""
    while True:
        try:
            dev.read(EP_IN, 512, timeout=10)
        except usb.core.USBError:
            return

# ============================================================
# CUSTOM ICONS
# ============================================================

def prepare_icon(image_path, target=85, shift_x=0, shift_y=0):
    """Cover-fit + shifted-crop image, then rotate 90 CCW for upload.
       Always produces a full-bleed target x target image."""
    from PIL import Image
    img = Image.open(image_path).convert("RGB")

    # Sample corner pixel as background color for padding
    bg = img.getpixel((0, 0))

    # Pad source generously so any shift uses clean padding (not stretched edges)
    src_w, src_h = img.size
    pad_x = max(int(round(src_w * 0.10)), 4 * abs(shift_x))
    pad_y = max(int(round(src_h * 0.10)), 4 * abs(shift_y))
    padded = Image.new("RGB", (src_w + 2 * pad_x, src_h + 2 * pad_y), bg)
    padded.paste(img, (pad_x, pad_y))
    img = padded

    # Cover-fit to (target + 2*shift) so we have slack to shift into
    src_w, src_h = img.size
    overshoot_x = 2 * abs(shift_x)
    overshoot_y = 2 * abs(shift_y)
    needed_w = target + overshoot_x
    needed_h = target + overshoot_y
    scale = max(needed_w / src_w, needed_h / src_h)
    new_w, new_h = int(round(src_w * scale)), int(round(src_h * scale))
    img = img.resize((new_w, new_h), Image.LANCZOS)

    # Crop a target x target window centered + shift
    left = (new_w - target) // 2 - shift_x
    top  = (new_h - target) // 2 - shift_y
    left = max(0, min(left, new_w - target))
    top  = max(0, min(top, new_h - target))
    img = img.crop((left, top, left + target, top + target))

    img = img.rotate(90, expand=False)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85, optimize=True)
    return buf.getvalue()

def set_key_image(dev, key_id, jpeg_bytes):
    """Upload a JPEG to button key_id (1..15)."""
    size = len(jpeg_bytes)
    if size > 0xffff:
        raise ValueError(f"JPEG too large: {size} bytes (max 65535)")

    bat = bytearray()
    bat += b"CRT\x00\x00BAT\x00\x00"
    bat += bytes([(size >> 8) & 0xff, size & 0xff, key_id])
    write_packet(dev, bat)

    for offset in range(0, size, 1024):
        write_packet(dev, jpeg_bytes[offset:offset + 1024])

    write_packet(dev, b"CRT\x00\x00STP\x00\x00")

def apply_custom_icons(dev, icons_dir):
    """Look for icons_dir/keyNN.{png,jpg,jpeg,webp,bmp,gif} for each key 1..15.
       Missing files are skipped (icon stays as whatever the replay set)."""
    if not os.path.isdir(icons_dir):
        print(f"No icons dir at {icons_dir}, skipping custom icons")
        return

    print(f"Looking for custom icons in {icons_dir}...")
    print(f"  Centering shift: x={ICON_SHIFT_X}, y={ICON_SHIFT_Y}")
    found = 0
    for key_id in range(1, 16):
        path = None
        for ext in ("png", "jpg", "jpeg", "webp", "bmp", "gif"):
            candidate = os.path.join(icons_dir, f"key{key_id:02d}.{ext}")
            if os.path.isfile(candidate):
                path = candidate
                break
        if not path:
            continue
        try:
            jpeg = prepare_icon(path, shift_x=ICON_SHIFT_X, shift_y=ICON_SHIFT_Y)
            set_key_image(dev, key_id, jpeg)
            print(f"  key{key_id:02d} <- {os.path.basename(path)} ({len(jpeg)} bytes)")
            found += 1
            time.sleep(0.05)
        except Exception as ex:
            print(f"  key{key_id:02d} ERROR: {ex}")
    print(f"Custom icons applied: {found}")

# ============================================================
# MAIN LOOP
# ============================================================

def main():
    if len(sys.argv) != 2:
        raise SystemExit(f"Usage: python3 {sys.argv[0]} ajazz_replay_essential.bin")

    dev = init_device(sys.argv[1])
    apply_custom_icons(dev, ICONS_DIR)

    print("=" * 50)
    print("  Smart TV Remote ready")
    print("=" * 50)
    print("Listening for button presses (Ctrl+C to quit)...\n")

    try:
        while True:
            try:
                data = dev.read(EP_IN, 512, timeout=1000)
            except usb.core.USBError as ex:
                if ex.errno == 110:  # timeout — normal when idle
                    continue
                print(f"read error: {ex}")
                continue

            if not data or len(data) < 11:
                continue
            if data[0] != 0x41 or data[1] != 0x43 or data[2] != 0x4b:
                continue
            if data[10] != 0x01:    # ignore release events
                continue

            key_id = data[9]
            action = KEY_ACTIONS.get(key_id)
            if action is None:
                print(f"Button 0x{key_id:02x} pressed — no action mapped")
                continue

            print(f"=== Button 0x{key_id:02x} pressed ===")
            try:
                action()
            except Exception as ex:
                print(f"Action error: {ex}")

            # Discard presses arrived while we were busy
            drain_input(dev)

    except KeyboardInterrupt:
        print("\nExiting.")
    finally:
        try:
            usb.util.release_interface(dev, 0)
            dev.attach_kernel_driver(0)
        except Exception:
            pass

if __name__ == "__main__":
    main()
