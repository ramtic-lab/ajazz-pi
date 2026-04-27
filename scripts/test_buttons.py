#!/usr/bin/env python3
"""
Minimal AKP153E test script. No IR, no service, no virtual keyboard.
Just: open the device, replay the init, print button presses to stdout.

Use this to verify your hardware/install is working before tackling the full
smart-remote.py with IR control.

Usage:
    python3 test_buttons.py /path/to/ajazz_replay_essential.bin
"""
import sys, os, time
import usb.core, usb.util

VID, PID = 0x0300, 0x3010
EP_OUT = 0x03   # interface 0 OUT (commands to device)
EP_IN  = 0x82   # interface 0 IN  (button events from device)

# Layout reference (printed once at startup so users know what's what)
LAYOUT = """
Physical button layout (key IDs in hex):

   | 0x0d | 0x0a | 0x07 | 0x04 | 0x01 |
   | 0x0e | 0x0b | 0x08 | 0x05 | 0x02 |
   | 0x0f | 0x0c | 0x09 | 0x06 | 0x03 |
"""


def main():
    if len(sys.argv) != 2:
        print(f"Usage: python3 {sys.argv[0]} ajazz_replay_essential.bin")
        sys.exit(1)

    replay_path = sys.argv[1]
    if not os.path.isfile(replay_path):
        print(f"Replay file not found: {replay_path}")
        sys.exit(1)

    size = os.path.getsize(replay_path)
    n_packets = size // 1024
    print(f"Replay file: {replay_path} ({n_packets} packets, {size:,} bytes)")

    dev = usb.core.find(idVendor=VID, idProduct=PID)
    if dev is None:
        print("ERROR: Ajazz AKP153E not found.")
        print("  Check `lsusb` shows 0300:3010")
        print("  Check the cable / USB port")
        sys.exit(1)

    try:
        if dev.is_kernel_driver_active(0):
            dev.detach_kernel_driver(0)
            print("Detached kernel driver from interface 0")
    except Exception as ex:
        print(f"Note (detach): {ex}")

    try:
        dev.set_configuration()
    except usb.core.USBError as ex:
        # "Resource busy" is normal — kernel already has it configured
        pass

    usb.util.claim_interface(dev, 0)
    print("Claimed interface 0")

    try:
        fw = dev.ctrl_transfer(0xA1, 0x01, 0x0100, 0, 512, timeout=1000)
        fw_str = bytes(fw).decode('ascii', errors='replace').strip(chr(0))
        print(f"Firmware: {fw_str}")
    except Exception as ex:
        print(f"GET_REPORT failed: {ex}")

    print(f"Replaying init ({n_packets} packets)...")
    t0 = time.time()
    with open(replay_path, "rb") as f:
        sent = 0
        while True:
            chunk = f.read(1024)
            if not chunk:
                break
            if len(chunk) < 1024:
                chunk = chunk + b"\x00" * (1024 - len(chunk))
            try:
                dev.write(EP_OUT, chunk, timeout=2000)
            except usb.core.USBError as ex:
                print(f"Write failed at packet {sent}: {ex}")
                sys.exit(1)
            sent += 1
    print(f"Init done in {time.time()-t0:.1f}s")

    print(LAYOUT)
    print("Press buttons (Ctrl+C to quit)...\n")

    try:
        while True:
            try:
                data = dev.read(EP_IN, 512, timeout=1000)
            except usb.core.USBError as ex:
                if ex.errno == 110:  # timeout — normal when idle
                    continue
                print(f"Read error: {ex}")
                continue

            if not data or len(data) < 11:
                continue
            if data[0] != 0x41 or data[1] != 0x43 or data[2] != 0x4b:
                continue   # not an ACK packet

            key_id = data[9]
            pressed = data[10] == 0x01
            state = "DOWN" if pressed else "UP  "
            print(f"Key 0x{key_id:02x} ({key_id:2d})  {state}")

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
