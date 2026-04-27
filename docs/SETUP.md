# Setup Guide

This is the full end-to-end setup for the Ajazz AKP153E on a Raspberry Pi 5, including the TV-remote example with GPIO IR.

If you only want to drive the keypad (no IR / no TV stuff), see [MINIMAL.md](MINIMAL.md).

## 1. Prerequisites

- Raspberry Pi 5 with Raspberry Pi OS (Bookworm or later) installed and updated
- Ajazz AKP153E plugged into USB
- (Optional, for TV control) A GPIO IR transmitter on GPIO 27

Update everything:
```bash
sudo apt update && sudo apt upgrade -y
```

## 2. Clone this repo

```bash
cd ~
git clone https://github.com/YOUR_USERNAME/ajazz-pi.git
cd ajazz-pi
```

(After forking/cloning, replace `YOUR_USERNAME` with your GitHub username.)

## 3. Install dependencies

```bash
sudo apt install -y python3-pip libhidapi-hidraw0 libusb-1.0-0 ir-keytable
pip install --break-system-packages pyusb evdev Pillow
```

## 4. Verify the device is detected

```bash
lsusb | grep -i 0300
```

Expected output:
```
Bus 001 Device 003: ID 0300:3010 Ajazz HOTSPOTEKUSB HID DEMO
```

If you don't see this line, the device isn't being detected. Check the USB cable and try a different port.

## 5. Set up USB permissions (run script without sudo)

Install the udev rule for libusb access:
```bash
sudo cp udev/61-ajazz-libusb.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger
```

Replug the Ajazz. After this, your user can talk to the device without `sudo`.

## 6. Test the keypad (no IR yet)

```bash
python3 scripts/test_buttons.py ajazz_replay_essential.bin
```

You should see:
1. Replay completes in ~2 seconds
2. The device shows my icons (don't worry, you'll replace them)
3. Pressing buttons prints `Key 1 DOWN / Key 1 UP` etc.

If this works, the AKP153E driver is functional. Press Ctrl+C to exit.

If it fails, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md).

## 7. Add your custom icons (optional but recommended)

```bash
mkdir -p icons
```

Put your icon images in the `icons/` folder, named:
- `key01.png` — top-right button
- `key02.png` — middle-right
- `key03.png` — bottom-right
- `key04.png` — etc.
- ...
- `key15.png` — bottom-left button

Layout reference:
```
| 13 | 10 |  7 |  4 |  1 |
| 14 | 11 |  8 |  5 |  2 |
| 15 | 12 |  9 |  6 |  3 |
```

Supported formats: PNG, JPG, JPEG, WebP, BMP, GIF. The script automatically resizes and crops to 85×85.

**Centering tip:** the AKP153E's display has a slight offset. The default `ICON_SHIFT_X = -5, ICON_SHIFT_Y = 4` works well on the unit this repo was developed against, but yours may differ. If icons look off-center, edit those constants near the top of `smart-remote.py`.

## 8. (TV remote only) Set up the GPIO IR transmitter

Connect your IR transmitter to:
- DAT/IN → GPIO 27 (Pin 13)
- VCC/+5V → 5V (Pin 2)
- GND → GND (Pin 14)

Enable the kernel IR overlay:
```bash
sudo nano /boot/firmware/config.txt
```

Add at the end:
```
dtoverlay=gpio-ir-tx,gpio_pin=27
```

Save (Ctrl+O, Enter, Ctrl+X), then reboot:
```bash
sudo reboot
```

After reboot, verify `/dev/lirc0` exists:
```bash
ls -l /dev/lirc0
```

## 9. (TV remote only) Record IR codes from your old remote

You'll need a separate GPIO IR **receiver** module (like a TSOP1738) to record codes. Connect it to GPIO 18, then add another overlay line to `config.txt`:
```
dtoverlay=gpio-ir,gpio_pin=18
```

Reboot, then for each button on your old remote, run:
```bash
ir-ctl -d /dev/lirc1 -r > ir-codes/tv-power.txt
```

Press the button on the remote, then Ctrl+C to stop. Repeat for each key you want to map.

Required files for the example TV remote:
- `tv-power.txt` — power button
- `tv-channelup.txt` — channel up
- `tv-channeldown.txt` — channel down
- `tv-fav.txt` — input/HDMI/favorites button
- `tv-back.txt` — back/exit button
- `tv-123.txt` — numeric input button
- `tv-ok.txt` — OK / select
- `tv-left.txt` — directional left
- `tv-right.txt` — directional right

After recording, you can disconnect the receiver — only the transmitter is needed for normal operation.

## 10. Customize button → action mapping

Edit `smart-remote.py` and find the `KEY_ACTIONS` dictionary. Each entry maps a button ID (`0x01` to `0x0f`) to an action.

Examples:
```python
KEY_ACTIONS = {
    0x01: lambda: send_ir("tv-channelup.txt"),         # button 1 = channel up
    0x02: lambda: send_ir("tv-channeldown.txt"),       # button 2 = channel down
    0x03: lambda: power_on_with_fav(),                 # button 3 = power on + switch HDMI
    0x04: lambda: send_channel("130"),                 # button 4 = jump to channel 130
    # ... etc
}
```

## 11. Test the full script

```bash
python3 smart-remote.py ajazz_replay_essential.bin
```

Press buttons, verify TV responds. Ctrl+C to exit when satisfied.

## 12. Install as systemd service (auto-start on plug-in)

This makes the service:
- Auto-start when the Ajazz is plugged in
- Auto-stop when unplugged (no crash-looping)
- Survive reboots

Install the service file (edit it first to match your username/paths if different):
```bash
sudo cp systemd/ajazz.service /etc/systemd/system/
```

Edit it to match your home directory:
```bash
sudo nano /etc/systemd/system/ajazz.service
```

Replace `ramtic` with your username throughout.

Install the udev trigger:
```bash
sudo cp udev/99-ajazz-trigger.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo systemctl daemon-reload
```

## 13. Activate

Unplug and replug the Ajazz. The service should start automatically. Verify:
```bash
sudo systemctl status ajazz.service
```

Watch logs live:
```bash
sudo journalctl -u ajazz.service -f
```

Press buttons. Done.

## 14. (Optional) Test reboot survival

```bash
sudo reboot
```

After it comes back up (with Ajazz plugged in), wait ~30 seconds, press a button. Should work without manual intervention.

## Done

Your TV remote setup is complete. To change channels/buttons later, just edit `smart-remote.py` and run:
```bash
sudo systemctl restart ajazz.service
```
