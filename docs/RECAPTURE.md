# Recapturing the Init Replay (only if needed)

The repo ships with `ajazz_replay_essential.bin` — a captured init sequence that works on any AKP153E unit. **You almost certainly don't need to recapture this.** The file is device-model-specific, not unit-specific, so it works regardless of which physical AKP153E you have.

You'd only want to recapture if:
- You have a different Ajazz model (not AKP153E PID 0x3010) and want to adapt this project
- The included replay stops working due to a future firmware update
- You want to capture init for a fully-customized starting state (different baked-in icons, brightness, etc.)

## Prerequisites (Windows)

- A Windows PC with USB ports
- The official Ajazz Windows app installed and verified working (must successfully control your Ajazz device)
- Wireshark with USBPcap (download from https://www.wireshark.org/download.html — make sure to **check the USBPcap box** during install)
- Reboot Windows after Wireshark install (USBPcap needs a kernel-mode driver to load)

## Capture procedure

1. **Unplug the Ajazz** from your PC
2. **Make sure the Ajazz Windows app is fully closed** (check system tray)
3. **Open Wireshark** — you should see `USBPcap1`, `USBPcap2`, etc. in the interface list
4. **Find which USBPcap corresponds to your motherboard's USB hub:**
   - Plug in the Ajazz
   - Click the gear icon (⚙) next to each USBPcap interface
   - The one showing "USB Composite Device" with "HID-compliant vendor-defined device" + "HID Keyboard Device" is your target (likely USBPcap2 or 3)
   - Note the number, **unplug the Ajazz**
5. **Double-click the correct USBPcap interface** to start capturing
6. **Plug the Ajazz back in** to motherboard USB (you'll see enumeration packets in Wireshark)
7. Wait 2–3 seconds
8. **Launch the Ajazz Windows app**
9. Wait for the UI to fully load and the device's screen to show your custom icons
10. **Press 2-3 buttons** on the Ajazz to confirm it's in active mode
11. **Stop the capture** (red square in Wireshark toolbar)
12. **Save** as `ajazz_init.pcapng` somewhere easy to find

## Extract the replay file

You'll need `tshark` (the CLI version of Wireshark) and Python. Easiest on Linux:

```bash
sudo apt install tshark python3
```

Then use the included extraction script:

```bash
python3 scripts/extract_replay.py ajazz_init.pcapng > ajazz_replay_essential.bin
```

The script:
1. Filters for OUT packets to the Ajazz on the vendor HID endpoint
2. Stops at the CONNECT command (everything after that is just runtime traffic)
3. Pads each packet to exactly 1024 bytes
4. Writes the binary blob

## Verify

Run the included test script with your new replay:

```bash
python3 scripts/test_buttons.py ajazz_replay_essential.bin
```

If button presses register, your capture worked. Replace the repo's bundled `.bin` with yours if you want to share it.

## What's in the replay

For reference, the bundled file is approximately 12 MB / 11,949 packets:
- ~7 init/setup packets (DIS, LIG, QUCMD, CLE, etc.)
- ~11,940 packets uploading 15 button images (BAT + JPEG data + STP × 15)
- 1 CONNECT packet at the end

Most of the size is the button JPEGs.
