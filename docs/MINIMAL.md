# Minimal Setup — AKP153E driver only

If you just want to read button presses from the AKP153E and do something with them (anything other than the TV remote example), follow this guide instead of [SETUP.md](SETUP.md).

## 1. Install dependencies

```bash
sudo apt install -y python3-pip libusb-1.0-0
pip install --break-system-packages pyusb evdev Pillow
```

(Pillow is only needed if you want custom icons; skip it otherwise.)

## 2. Install USB permissions rule

```bash
sudo cp udev/61-ajazz-libusb.rules /etc/udev/rules.d/
sudo udevadm control --reload-rules
sudo udevadm trigger
```

Replug the Ajazz.

## 3. Use the test script

```bash
python3 scripts/test_buttons.py ajazz_replay_essential.bin
```

This prints `Key X DOWN / Key X UP` for each button press and a key-id table at startup.

## 4. Adapt to your needs

Use `scripts/test_buttons.py` as a template. The button-press detection logic is:

```python
data = dev.read(EP_IN, 512, timeout=1000)
if data[0:3] != [0x41, 0x43, 0x4b]:    # not an ACK packet
    continue
key_id = data[9]                       # button 1..15
pressed = data[10] == 0x01             # press vs release
```

For full implementation including custom icons, see `smart-remote.py`.

## Hot tip

If you want each button to act as a virtual keyboard key (like the original Windows app does), the simplest path is `python-evdev` to create a `UInput` device. The TV-remote example skips this because IR commands are more useful than keyboard shortcuts in that context, but for general use a virtual keyboard is the way.
