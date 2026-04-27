# Troubleshooting

## "Ajazz not found" / `usb.core.find` returns None

- Verify with `lsusb`: should show `0300:3010 Ajazz HOTSPOTEKUSB HID DEMO`
- If not: cable issue, try a different one. Power-cycle by unplugging.
- If yes but pyusb still can't find it: missing libusb library. `sudo apt install libusb-1.0-0`

## "Permission denied" / "Resource busy" when running without sudo

- Make sure you installed the udev rule: `sudo cp udev/61-ajazz-libusb.rules /etc/udev/rules.d/`
- Reload: `sudo udevadm control --reload-rules && sudo udevadm trigger`
- **Replug the device** — udev rules only apply on plug events
- Verify `/sys/bus/usb/devices/.../*` is owned by your user or has 0666 permissions

## Script runs, replay completes, but pressing buttons does nothing

If the device screen shows your icons after init but button events don't come through:
1. Make sure you're listening on interface 0 endpoint 0x82 with a 512-byte buffer (NOT 64)
2. The 512-byte read size is critical — anything smaller means libusb silently drops the packets

If the device shows the Ajazz logo (not your icons) and button presses toggle the screen on/off:
- Demo mode — the init didn't complete. Check that the replay file isn't corrupt:
  ```bash
  ls -lh ajazz_replay_essential.bin   # should be ~12 MB
  ```
- Try power-cycling the Ajazz (unplug, wait 5 sec, replug) and run again

## "set_configuration: [Errno 16] Resource busy"

This warning is **harmless and expected**. The kernel binds `hid-generic` to the device automatically; we detach it from interface 0 but `set_configuration` still complains. Ignore it.

## Custom icons not appearing / wrong orientation

- Check that files are named `key01.png` through `key15.png` (zero-padded two digits)
- Files MUST be in the directory specified by `ICONS_DIR` in `smart-remote.py`
- All images get rotated 90° CCW automatically (the device displays JPEGs rotated). If your icons look 90° rotated, that's the device — not a bug.

## Icons off-center

The AKP153E has a slight render offset. Adjust these constants near the top of `smart-remote.py`:
```python
ICON_SHIFT_X = -5   # negative shifts icon left
ICON_SHIFT_Y = 4    # positive shifts icon down
```

Each unit may have a slightly different offset. Tweak by ±1 until centered.

## "/dev/lirc0" doesn't exist (TV remote setup)

- Did you add `dtoverlay=gpio-ir-tx,gpio_pin=27` to `/boot/firmware/config.txt`?
- Did you reboot after editing config.txt?
- Verify the GPIO pin matches your wiring

## TV doesn't respond to IR commands

- Confirm with phone camera: aim phone at IR LED, fire a code (`ir-ctl -d /dev/lirc0 --send=ir-codes/tv-power.txt`). You should see a faint purple flash on the camera (most Android phones; iPhones generally won't show IR).
- Verify the IR codes were recorded for YOUR TV (each TV brand uses different IR protocols)
- Check aim — IR LEDs are directional, point at the TV's IR receiver window
- Move closer to test (most hobby modules have ~3-5m range; see [README.md](../README.md) for upgrade options)

## Service auto-stops or fails

```bash
sudo journalctl -u ajazz.service -n 50
```

This shows the last 50 log lines. The error will tell you what went wrong.

Common issues:
- Wrong path to `ajazz_replay_essential.bin` in the service file
- Wrong username — service tries to run as user `ramtic` by default; edit `/etc/systemd/system/ajazz.service` to match your username
- Missing dependencies — `pip install --break-system-packages pyusb evdev Pillow`

## Service doesn't auto-start on plug-in

Check the udev trigger rule installed:
```bash
ls -l /etc/udev/rules.d/99-ajazz-trigger.rules
```

Test with the device plugged in:
```bash
sudo udevadm test /sys/bus/usb/devices/1-2 2>&1 | grep -iE "systemd|ajazz"
```

You should see `SYSTEMD_WANTS=ajazz.service`. If not, the rule has a syntax error or the device path is different on your system.

## Still stuck?

Open an issue with:
- Output of `lsusb`
- Output of `ls -l /dev/hidraw* /dev/lirc*`
- Output of `sudo journalctl -u ajazz.service -n 50` (if using the service)
- Description of what's happening visually on the device's screen
