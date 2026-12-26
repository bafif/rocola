# Qué viene

*[English](ROADMAP.en.md) · Español*

Rocola está en beta. Este es el orden de lo que sigue y por qué. Lo que ya salió está en las
[notas de cada versión](https://github.com/bafif/rocola/releases), y lo que se probó, en
[Verificación](docs/12-verificacion.md).

## 0.2.0

Es la versión que deja de necesitar una consola. Un programa para Windows y Linux prepara el pendrive con
la música adentro, y todo lo demás se hace desde la pantalla de la rocola: instalarla, actualizarla,
configurar los botones apretándolos y elegir el tipo de pantalla. También suma la fila, la búsqueda y el
uso con fichas para un local.

## 1.0: probada en una PC de verdad

Hasta ahora casi todo se probó en una PC simulada. La 1.0 sale cuando una PC vieja, de punta a punta:

- [ ] arranca del pendrive y se ve bien;
- [ ] suena por sus parlantes y por uno Bluetooth;
- [ ] copia la música de un segundo pendrive;
- [ ] se instala en el disco y arranca sola de ahí;
- [ ] se actualiza y conserva la música, el tema y las claves;
- [ ] se apaga con el botón.

El programa para Windows también espera su prueba ahí, grabando un pendrive de verdad.

**Se puede ayudar.** Si la probás, contá en [Issues](https://github.com/bafif/rocola/issues) qué PC es, qué
placa de video tiene y qué viste. Sirve tanto lo que anduvo como lo que no.

## Mejoras de uso

Van entrando con las versiones que siguen, sin esperar a la prueba.

En la rocola:

- [ ] Más botoneras. Que las que se presentan como un teclado sirvan también para escribir en «Buscar» y
      que las ayudas muestren siempre el botón del gabinete.
- [ ] Bibliotecas grandes. Copiar colecciones enteras por un USB viejo, comparar la música con el lugar
      del disco antes de instalar y mostrar mejor cuánto falta.
- [ ] El motor de audio, vigilado: que vuelva solo si se detiene y que la pantalla lo diga.

En el programa para la PC:

- [ ] Avisar antes de grabar cuántas canciones entran en el pendrive elegido, y releer la música al
      terminar.
- [ ] Reconocer mejor los discos externos y los de más de 2 TB.
- [ ] Poder cancelar en cualquier momento, también mientras baja la rocola.
- [ ] Claves de acceso de varias computadoras en el mismo pendrive.

## Tubo de 15 kHz y botonera

La señal de 15 kHz y la lectura de una botonera ya están. Falta probarlas con un monitor de arcade, una
tele de tubo y una placa de botones reales. Con eso adelante siguen dos cosas:

- [ ] Acomodar la imagen desde la carta de ajuste, con la palanca. Hoy se hace en el monitor.
- [ ] Elegir la norma de color de una tele: PAL-N, NTSC, PAL o PAL-M. Hoy se elige entre 50 y 60 Hz.

## Más adelante

- [ ] Pasar de Debian a Alpine. Debian dejó de publicar versiones nuevas para PCs de 32 bits y Alpine
      sigue. Debian 12 recibe correcciones hasta junio de 2028, así que el cambio puede esperar a que la
      1.0 esté probada. Falta resolver el costo: Alpine necesita un Pentium 4 o posterior, y el
      kernel de hoy cubre también procesadores más viejos.
