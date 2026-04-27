#!/usr/bin/env python3
"""
Extract the AKP153E init replay from a USBPcap capture (.pcapng) of the
Windows Ajazz app session.

Reads OUT packets (host -> device) from interface 0 OUT endpoint, stops
at the CONNECT command, pads each to 1024 bytes, writes binary blob to stdout.

Usage:
    python3 extract_replay.py ajazz_init.pcapng > ajazz_replay_essential.bin

Requires `tshark` installed (`sudo apt install tshark`).
"""
import sys, os, subprocess, shutil


def find_device_address(pcap_path):
    """Look at usb device descriptors to find which device address has VID 0x0300 PID 0x3010."""
    out = subprocess.run(
        ["tshark", "-r", pcap_path, "-Y", "usb.idVendor == 0x0300 && usb.idProduct == 0x3010",
         "-T", "fields", "-e", "usb.device_address"],
        capture_output=True, text=True, check=True,
    )
    addrs = set(line.strip() for line in out.stdout.splitlines() if line.strip())
    if not addrs:
        return None
    if len(addrs) > 1:
        print(f"Warning: found multiple device addresses: {addrs}, using first.", file=sys.stderr)
    return next(iter(addrs))


def main():
    if len(sys.argv) != 2:
        print(f"Usage: python3 {sys.argv[0]} ajazz_init.pcapng > ajazz_replay_essential.bin", file=sys.stderr)
        sys.exit(1)

    pcap = sys.argv[1]
    if not os.path.isfile(pcap):
        print(f"File not found: {pcap}", file=sys.stderr)
        sys.exit(1)

    if not shutil.which("tshark"):
        print("tshark not found. Install with: sudo apt install tshark", file=sys.stderr)
        sys.exit(1)

    addr = find_device_address(pcap)
    if not addr:
        print("Couldn't locate Ajazz (VID 0x0300 PID 0x3010) in capture.", file=sys.stderr)
        sys.exit(1)
    print(f"Found Ajazz at device address {addr}", file=sys.stderr)

    # USBPcap writes endpoint 0x03 as src/dst "X.Y.3" where Y is the device addr
    out_endpoint = f"{addr}.3"
    print(f"Reading OUT packets to {out_endpoint}...", file=sys.stderr)

    # Get all OUT packets from host to the device's interface 0 OUT endpoint
    proc = subprocess.run(
        ["tshark", "-r", pcap,
         "-Y", f'usb.src == "host" and usb.dst == "{out_endpoint}"',
         "-T", "fields", "-e", "frame.number", "-e", "usbhid.data"],
        capture_output=True, text=True, check=True,
    )

    out_bytes = b""
    n_packets = 0
    found_connect = False

    for line in proc.stdout.splitlines():
        parts = line.split("\t")
        if len(parts) < 2:
            continue
        frame_num, hex_data = parts[0], parts[1].strip()
        if not hex_data:
            continue

        data = bytes.fromhex(hex_data)
        # Pad/truncate to exactly 1024 bytes
        if len(data) < 1024:
            data = data + b"\x00" * (1024 - len(data))
        elif len(data) > 1024:
            data = data[:1024]

        out_bytes += data
        n_packets += 1

        # Check if this is the CONNECT command (final init packet)
        if data[:3] == b"CRT" and data[5:12] == b"CONNECT":
            found_connect = True
            print(f"Found CONNECT at packet {n_packets} (frame {frame_num})", file=sys.stderr)
            break

    if not found_connect:
        print(f"Warning: CONNECT command not found. Capturing all {n_packets} OUT packets.", file=sys.stderr)
        print(f"This is suspicious — the resulting blob may not work.", file=sys.stderr)

    print(f"Writing {n_packets} packets ({len(out_bytes):,} bytes)...", file=sys.stderr)
    sys.stdout.buffer.write(out_bytes)
    print("Done.", file=sys.stderr)


if __name__ == "__main__":
    main()
