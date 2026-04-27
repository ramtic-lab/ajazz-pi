# IR Codes

Place your recorded IR command files here, in the format produced by `ir-ctl --record`.

## Required for the included TV remote example

The example `smart-remote.py` references these files:

- `tv-power.txt` — power button
- `tv-channelup.txt` — channel up
- `tv-channeldown.txt` — channel down
- `tv-fav.txt` — favorites or input/HDMI switch
- `tv-back.txt` — back/exit button
- `tv-123.txt` — numeric input button
- `tv-ok.txt` — OK / select
- `tv-left.txt` — directional left
- `tv-right.txt` — directional right

You'll need a GPIO IR receiver to record these. See [docs/SETUP.md](../docs/SETUP.md) section 9 for the procedure.

## Custom commands

Drop in any other `.txt` files you record and reference them in the `KEY_ACTIONS` dictionary in `smart-remote.py`:

```python
KEY_ACTIONS = {
    0x01: lambda: send_ir("tv-volumeup.txt"),
    # ...
}
```

## File format

Files are plain-text dumps of pulse/space timings — what `ir-ctl --record` produces. Don't edit them by hand. To record a new code:

```bash
ir-ctl -d /dev/lirc1 -r > my-code.txt
```

(`/dev/lirc1` is the receiver. The transmitter is usually `/dev/lirc0`.)

Press the button on the original remote, then Ctrl+C to stop. Test the recording:

```bash
ir-ctl -d /dev/lirc0 --send=my-code.txt
```

If the TV doesn't respond, try recording again (sometimes you need to hold the button longer or shorter).
