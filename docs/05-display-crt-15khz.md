# 05 · Video: monitores, TV y tubos de 15 kHz

*[English](05-display-crt-15khz.en.md) · Español*

La rocola reconoce sola qué pantalla tiene enchufada y le da la señal que esa pantalla acepta. Cuando no
puede estar segura, prueba y pregunta: si nadie contesta, vuelve sola a la señal de antes.

## El problema

- Un monitor de PC dice por el cable qué es y qué acepta (su **EDID**).
- Un arcade o un TV de tubo no dice nada y trabaja a **15 kHz**, menos de la mitad que un monitor de PC.
  Esa señal hay que calcularla a propósito.
- La señal de PC en un tubo de 15 kHz no se ve, y si dura puede dañarlo. Al revés, los 15 kHz en un monitor de PC
  dan solo un cartel de «fuera de rango».

## Qué hace en cada arranque

`rocola-display-setup` mira qué hay conectado:

| Lo que encuentra | Qué hace |
|------------------|----------|
| Un monitor que se presenta | usa sus modos; en uno de muchas líneas, uno más liviano (1280×720 o parecido), para que una PC vieja no dibuje de más |
| Un monitor de tubo de PC | 800×600 o 640×480, con la variante del tema para tubos |
| Una salida de TV de la placa (compuesto, S-Video) | la señal de TV, con la variante del tema para TV |
| Algo en la salida VGA que no dice qué es | casi siempre un TV o un arcade: prueba 15 kHz y muestra la **carta de ajuste** |
| Nada que pueda leer | la señal de un monitor de PC |

La **carta de ajuste** tiene un marco en los bordes, un círculo que se tiene que ver redondo y una escala de grises.
«¿Se ve bien? Apretá cualquier botón»: con un botón, esa señal queda elegida. Si en quince segundos nadie aprieta, vuelve la de
un monitor de PC.

## Elegirlo a mano

Ajustes → **Tipo de pantalla**: Automática, Monitor de PC, Arcade o TV de tubo a 60 Hz (NTSC), a 50 Hz (PAL) y TV con
un conversor de VGA. La elegida queda a prueba con la misma carta de ajuste, así que un error no deja a nadie sin imagen; si se
corta la luz en el medio, también vuelve la anterior.

La elección se guarda en `/etc/rocola/display.conf`:

| Línea | Valores |
|-------|---------|
| `MODE` | `auto`, `vga`, `crt15`, `tv` |
| `TV_STANDARD` | `ntsc` (640×480 entrelazado a 60 Hz) o `pal` (768×576 entrelazado a 50 Hz) |
| `PREFERRED_RES` | otra resolución de 15 kHz: `320x240_60`, `640x480i_60`, `384x288_50`, `768x576i_50` |
| `MONITOR` | el tipo de tubo con el que switchres hace la cuenta, por ejemplo `arcade_15`; de fábrica, `generic_15` |

## De dónde sale la señal de 15 kHz

La calcula [switchres](https://github.com/antonioginer/switchres) para la resolución y la frecuencia pedidas. Si no
puede, se usan los modelines fijos de `display/modelines/15khz.conf`.

Cada tubo muestra la imagen un poco distinta. Si queda corrida, se acomoda con los controles de ancho y de posición del
monitor, y si no alcanza, con otro tipo de tubo en `MONITOR`.

## Driver de video

- Lo normal es que el kernel maneje la placa (KMS) y Xorg use `modesetting`. Hace falta para reconocer la pantalla y
  para dar 15 kHz.
- El driver `amdgpu` queda afuera (`modprobe.blacklist=amdgpu`) porque en i386 cuelga varias placas. Esas PC, y las que
  el kernel no conoce, usan `fbdev` sobre la imagen que deja el firmware (por ejemplo, 800×600).
- Si por BIOS no hay esa imagen o es de 24 bits, que Xorg no acepta, se usa `vesa`. Por UEFI ese driver no anda.
- El **modo seguro** (`nomodeset`) no toca la placa. En el pendrive es una entrada del menú; en el disco entra solo
  después de dos arranques sin imagen ([03](03-boot-and-live.md)). Sin KMS no se puede reconocer la pantalla
  ni dar 15 kHz, y «Tipo de pantalla» lo avisa.

## Componentes

- `display/rocola-display-setup`: decide y escribe la config de Xorg. Deja en `/run/rocola-system/display.json` qué
  pantalla encontró, que es de donde la app saca la variante del tema.
- `display/rocola-edid`: lee el EDID de cada conector (`--kind` dice si es plana, de tubo o de 15 kHz).
- `rocola-display-apply`: lo que corre cuando se cambia desde la pantalla (`try`, `confirm`, `revert`).

## El límite del hardware

Los 15 kHz no andan en cualquier máquina: hacen falta una placa y un driver que acepten esa señal por la salida
correcta, normalmente la VGA. Las que mejor se portan son las que documenta la comunidad de arcade (GroovyArcade,
CRT_EmuDriver). En las demás, la rocola anda igual con un monitor de PC.

Los 15 kHz todavía no se probaron en un tubo real (ver [12](12-verificacion.md)).

## La app y la baja resolución

La interfaz dibuja directamente a 320×240 o 640×480, sin escalados, y todo queda dentro del margen que un tubo no
recorta.

Siguiente: [06 · Controles de arcade](06-arcade-controls.md).
