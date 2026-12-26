# Modelines

*English · [Español](README.md)*

`15khz.conf` holds the fallback modelines for 15 kHz tube monitors. switchres works the signal out for each tube; these
are used only if switchres cannot, or if one is asked for by name with `PREFERRED_RES`. PC monitors need none: Xorg takes
their modes from the EDID.

## Changing one

When you touch a modeline, two frequencies have to be checked:

- **Horizontal**: the clock divided by the horizontal total. It has to be between 15.0 and 16.5 kHz, which is what
  `rocola-display-setup` declares to Xorg.
- **Vertical**: the horizontal one divided by the vertical total, and double if it is interlaced. It has to be between 49
  and 61 Hz.

Outside those ranges, Xorg discards the modeline without saying so.

How the signal is chosen, which cards give it and how the picture is adjusted is in
[Video: monitors, TVs and 15 kHz tubes](../../docs/05-display-crt-15khz.en.md).
