# 15 · El programa para Windows y Linux

*[English](15-programa-pc.en.md) · Español*

Prepara el pendrive de la rocola, le pone música y claves, e instala por la red una rocola que ya
arrancó. Tiene una ventana y también una versión para la terminal; las dos hacen lo mismo.

## Abrirlo

| Sistema | Cómo |
|---------|------|
| Windows 10 u 11 | bajar `Rocola.exe` de [Releases](https://github.com/bafif/rocola/releases/latest) y abrirlo. Pide permiso de administrador, porque escribe discos. No está firmado: Windows avisa que no lo conoce (Más información → Ejecutar de todas formas) |
| Linux | bajar [`rocola_pc.py`](../desktop/rocola_pc.py) y correr `python3 rocola_pc.py` |
| La terminal, en cualquiera de los dos | `python3 rocola_pc.py --tui` |

Es un solo archivo de Python (3.9 o posterior), sin nada más que instalar. En Linux la ventana usa Tk
(`python3-tk` en Debian y Ubuntu, `tk` en Arch); si falta, se abre la versión de terminal.

## Preparar un pendrive

1. **La rocola.** Baja la última versión y comprueba que sea la publicada, o usa un ISO que ya tengas.
2. **La música.** Las carpetas que elijas, con todo lo que tengan adentro.
3. **Las claves.** Opcional: sirven para entrar a la rocola por la red. Puede crear una para esta computadora.
4. **El pendrive.** Solo aparecen pendrives y tarjetas; el disco de la computadora no se ofrece nunca. Cada
   uno dice su nombre, su tamaño y qué tiene adentro.
5. **Confirmar.** Si tiene algo, hay que escribir su nombre para borrarlo. Si está vacío alcanza con un botón.

Graba, vuelve a leer lo grabado para comprobarlo y avisa. En Linux pide la contraseña en ese momento
(`pkexec` o `sudo`): solo la parte que escribe corre con permiso, y vuelve a mirar que el pendrive sea el elegido.

Al final el pendrive tiene la rocola y una partición común, `ROCOLA_DATA`, con las carpetas `Música` y
`claves`. Se ve como cualquier pendrive y se le pueden sumar canciones sin volver a grabar.

## Ponerle música o claves a un pendrive

Las copia a uno cualquiera, o al de la rocola, sin borrar nada de lo que tenga. Con uno común, la rocola copia
la música al enchufarlo y pregunta antes de aceptar las claves.

## Instalar por la red

Sirve para una PC sin comodidad para manejarla ahí mismo. Tiene que haber arrancado con un pendrive que lleve la
clave de esta computadora, y estar en la misma red.

1. Lista las rocolas que encuentra («Rocola 7F · desde el pendrive»). **Hacer sonar** la hace sonar, para saber
   cuál es. Si no aparece, se escribe su dirección, que está en Información.
2. Se elige el disco, viendo qué tiene. Si ya había una rocola, ofrece actualizarla sin perder nada.
3. La rocola muestra «Me están instalando desde otra computadora. NO LA APAGUES», y el avance se ve en los dos
   lados. Si se corta la red, ella sigue sola.

Usa el cliente OpenSSH, que Windows 10 y 11 traen. No se comprueba la identidad de la rocola, que desde el
pendrive cambia en cada arranque: no se le manda ninguna contraseña ni nada secreto.

## Cómo funciona

- El ISO va al principio del disco tal como es, y a su tabla de particiones se le suma la de datos. Esa partición
  es FAT32 y se arma en una sola pasada, sin montarla. Las canciones de más de 4 GB quedan afuera.
- El primer megabyte se escribe al final: si algo se corta en el medio, el pendrive no arranca a medias.
- Las rocolas se encuentran preguntando a toda la red por UDP (puerto 47377). Contestan solo las que
  tienen el acceso por red prendido, y dicen el nombre, la versión y si corren desde un pendrive.
- `make pc-test` corre sus tests. El `.exe` lo arma GitHub Actions con cada versión (`desktop.yml`).

## Qué está probado

Está en [12 · Verificación](12-verificacion.md).
