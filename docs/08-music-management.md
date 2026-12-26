# 08 · Gestión de música

*[English](08-music-management.en.md) · Español*

Tres vías para cargar canciones, combinables: **desde otro pendrive**, **en el mismo pendrive de la rocola** y
**precargada en la imagen**.
La biblioteca vive en una **partición de datos persistente** (`/music`).

## Dónde vive la música

| Contexto | Ruta | Persiste |
|----------|------|----------|
| Live (pendrive) | `/music`: la música de muestra, la del mismo pendrive (`/music/Pendrive`) y lo que se copie de otro, que queda en RAM | solo la del mismo pendrive; el instalador pregunta si lleva el resto al disco |
| Instalado | partición **`/music`** (ext4, separada de ROOT) | **sí** |

MPD apunta su `music_directory` a `/music`. Separarla de ROOT permite **reinstalar/actualizar el SO
sin perder las canciones**.

## Desde otro pendrive

1. Enchufá un pendrive con tus canciones, sueltas o en carpetas, con la rocola andando o antes de
   prenderla. Sirven FAT32, exFAT, NTFS y ext2/3/4.
2. En cualquier pantalla aparece «Copiando música: 300 de 800. No saques el pendrive».
3. Al terminar dice cuántas sumó, cuántas ya estaban y que se puede sacar. También avisa si se acabó
   el lugar, si no encontró música o si alguien lo sacó antes: al enchufarlo de nuevo, sigue.

Se copian mp3, flac, ogg, m4a, wav, opus y aac, y las tapas de cada carpeta. Dos canciones distintas con
el mismo nombre quedan las dos, y una que ya estaba no se repite. El pendrive se monta de solo lectura: la rocola nunca
le escribe.

```
pendrive ──udev──► rocola-usb-music@sdX1 ──► rocola.importer (como `rocola`) ──► /music ──► MPD ──► pantalla
```

## En el mismo pendrive de la rocola

El [programa para Windows y Linux](15-programa-pc.md) deja en el pendrive de la rocola una partición
común con la carpeta `Música`. No se copia a la memoria: la rocola la usa desde ahí. Se le pueden
sumar canciones desde cualquier computadora sin volver a grabar nada.

## Música de muestra

Cuando no hay otra, la rocola toca unas pocas grabaciones de dominio público, para que se pueda probar
apenas prende. Desaparecen al entrar la primera canción propia y no se copian al disco. La lista, con el
origen de cada una, está en [`samples/`](../samples/README.md).

## Precargada en la imagen

Para armar tu propia imagen con música adentro, ponela en `os/rootfs-overlay/opt/rocola/music/` (git la
ignora) y construí con `make rootfs WITH_MUSIC=1`. Sin esa opción no entra, así una imagen para publicar no
lleva música por error. En el pendrive se usa desde ahí, sin copiarla a la memoria.

## Borrar

Ajustes → **Música** muestra cuánto ocupa cada artista y cada álbum, y los borra manteniendo Elegir.

## Organización recomendada

```
/music/
  Artista/
    Álbum/
      01 - Tema.flac
      cover.jpg
```

La portada de un álbum es el `cover.jpg` (o `.png`/`.webp`) de su carpeta, o la imagen embebida
en los archivos. MPD solo encuentra `cover.*` escrito así; el import desde USB le agrega un
`cover.<ext>` (enlace duro, sin ocupar lugar) a cada carpeta que trae solo `Folder.jpg`,
`COVER.JPG` o parecidos.

No es obligatorio: MPD indexa cualquier carpeta. La UI agrupa por los **tags** (artista, álbum,
título y número de pista) y completa con el lugar del archivo solo lo que falta:

- **Dos carpetas o más**, `Artista/Álbum/01 - Tema.mp3`: la primera es el artista, la última el álbum, y el número
  de adelante, la pista. Las carpetas de disco (`CD1`, `Disco 2`) y una carpeta general como `Música` no cuentan.
- **Una sola carpeta**: es el artista.
- **Un archivo suelto**: el artista y el título salen del nombre, `Artista - Tema.mp3`; si el nombre no trae el
  artista, el tema queda en «(sin artista)».

Lo que dice el tag manda siempre sobre las carpetas, y los archivos no se modifican. Ver [07](07-rocola-app.md).

## Re-escanear manualmente

Desde la rocola, en Ajustes → **Música** → **Buscar canciones nuevas**, o, por consola, `mpc update`.

Siguiente: [09 · Branding](09-branding-theming.md).
