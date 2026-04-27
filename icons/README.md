# Icons

Place your custom button icons here, named:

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

## Format

- Supported file types: `.png`, `.jpg`, `.jpeg`, `.webp`, `.bmp`, `.gif`
- Any input dimension — the script resizes to 85×85 automatically
- Recommended: design at 256×256 or larger for cleaner downscaling

## Tips

- Bold, high-contrast designs read best at the native 85×85 size
- The script samples the corner pixel as the background color for any padding, so icons with solid corner colors (logos on solid backgrounds) look cleaner
- All icons are rotated 90° CCW automatically (the device displays JPEGs rotated). Don't pre-rotate your sources.

## Centering

If your icons appear off-center, edit these constants near the top of `smart-remote.py`:

```python
ICON_SHIFT_X = -5   # negative = shift left
ICON_SHIFT_Y = 4    # positive = shift down
```

The default values work on the unit this repo was developed against. Yours may differ slightly. Test with a single icon first, then dial in the values, then place the rest.

## Re-applying icons

After adding/changing icons, restart the service to upload them:
```bash
sudo systemctl restart ajazz.service
```
