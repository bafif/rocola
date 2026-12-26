# Modelines

*[English](README.en.md) · Español*

`15khz.conf` tiene los modelines de respaldo para monitores de tubo de 15 kHz. La señal la calcula switchres a medida
del tubo; estos se usan solo si switchres no puede, o si se pide uno por su nombre con `PREFERRED_RES`. Los monitores de
PC no necesitan ninguno: Xorg toma sus modos del EDID.

## Cambiar uno

Al tocar un modeline hay que revisar dos frecuencias:

- **Horizontal**: el reloj dividido por el total horizontal. Tiene que quedar entre 15,0 y 16,5 kHz, que es lo que
  `rocola-display-setup` le declara a Xorg.
- **Vertical**: la horizontal dividida por el total vertical, y el doble si es entrelazado. Tiene que quedar entre 49 y
  61 Hz.

Fuera de esos rangos, Xorg descarta el modeline sin avisar.

Cómo se elige la señal, qué placas la dan y cómo se acomoda la imagen está en
[Video: monitores, TV y tubos de 15 kHz](../../docs/05-display-crt-15khz.md).
