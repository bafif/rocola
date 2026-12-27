"""The jukebox's texts in Spanish and English, and which language to show.

Every text on screen comes from CATALOG through t(). The language is picked at start
(detect) and changed from the menu; the choice is saved in /etc/rocola/language.conf,
next to audio.conf. The same rule in bash is /usr/local/bin/rocola-lang
(os/rootfs-overlay), which the installer and the console scripts use: keep both in
step (tests/test_i18n.py runs them side by side).
"""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path

LANGUAGES = ("es", "en")
FALLBACK = "en"  # a system whose preferred languages include no Spanish gets English

# Written by the menu (and by the installer on the disk it installs to). The image
# ships it empty and owned by `rocola` (os/Containerfile), like audio.conf.
LANGUAGE_CONF = Path(os.environ.get("ROCOLA_LANGUAGE_CONF", "/etc/rocola/language.conf"))
# rocola.lang=en on the kernel command line: the "English" entry of the USB stick's
# boot menu (image/build-image.sh), where nothing saved survives a reboot.
CMDLINE = Path(os.environ.get("ROCOLA_CMDLINE", "/proc/cmdline"))

CATALOG: dict[str, dict[str, str]] = {
    # Headers
    "header.library": {"es": "BIBLIOTECA", "en": "LIBRARY"},
    "header.nowplaying": {"es": "REPRODUCIENDO", "en": "NOW PLAYING"},
    "header.menu": {"es": "MENÚ", "en": "MENU"},
    "header.audio": {"es": "SALIDA DE AUDIO", "en": "AUDIO OUTPUT"},
    "header.info": {"es": "INFORMACIÓN", "en": "SYSTEM INFO"},
    "header.owner": {"es": "AJUSTES", "en": "SETTINGS"},
    "header.queue": {"es": "LA FILA", "en": "THE QUEUE"},
    "header.search": {"es": "BUSCAR", "en": "SEARCH"},
    "header.music": {"es": "MÚSICA", "en": "MUSIC"},
    "header.delete": {"es": "BORRAR MÚSICA", "en": "DELETE MUSIC"},
    "header.use": {"es": "USO DE LA ROCOLA", "en": "HOW IT IS USED"},
    "header.name": {"es": "NOMBRE DE LA ROCOLA", "en": "NAME OF THE JUKEBOX"},
    "header.code": {"es": "CÓDIGO", "en": "CODE"},
    "header.wizard": {"es": "CONFIGURAR BOTONES", "en": "SET UP THE BUTTONS"},
    "header.off": {"es": "APAGAR", "en": "TURN OFF"},
    "header.inputtest": {"es": "CONTROLES", "en": "CONTROLS"},
    "header.bluetooth": {"es": "BLUETOOTH", "en": "BLUETOOTH"},
    # Library
    "library.empty": {"es": "Falta la música", "en": "No music yet"},
    "library.waiting": {
        "es": "El reproductor se está reiniciando",
        "en": "The player is restarting",
    },
    "library.waiting_detail": {
        "es": "Vuelve solo en unos segundos. Si sigue así un minuto, apagá y prendé la rocola.",
        "en": "It comes back in seconds. Still here in a minute? Turn the jukebox off and on.",
    },
    "library.starting": {"es": "Preparando la música", "en": "Getting the music ready"},
    "library.starting_detail": {
        "es": "Tarda unos segundos al prender. Si sigue así un minuto, apagá y prendé la rocola.",
        "en": "It takes a few seconds. Still here in a minute? Turn the jukebox off and on.",
    },
    "library.play": {"es": "Reproducir todo", "en": "Play it all"},
    "library.mix": {"es": "Mezclar", "en": "Shuffle"},
    # With no music: what to do, step by step
    "welcome.plug": {
        "es": "Enchufá un pendrive con música: las canciones aparecen solas.",
        "en": "Plug in a USB stick with music: the songs show up by themselves.",
    },
    "welcome.kinds": {
        "es": "Sirven mp3, flac, ogg, m4a, wav, opus y aac, con las carpetas como las tengas.",
        "en": "It takes mp3, flac, ogg, m4a, wav, opus and aac, in whatever folders you have.",
    },
    "welcome.speakers": {
        "es": "Con Elegir probás los parlantes: suena una voz.",
        "en": "Choose lets you try the speakers: you will hear a voice.",
    },
    "welcome.owner": {
        "es": "Mantené Menú 3 segundos para abrir los ajustes.",
        "en": "Hold Menu for 3 seconds to open the settings.",
    },
    "library.all_songs": {"es": "Todas las canciones", "en": "All songs"},
    "library.all_by": {"es": "Todas de {artist}", "en": "All by {artist}"},
    "library.unknown_artist": {"es": "(sin artista)", "en": "(no artist)"},
    "library.unknown_album": {"es": "(sin álbum)", "en": "(no album)"},
    "library.unknown_song": {"es": "(desconocido)", "en": "(unknown)"},
    "library.one_song": {"es": "1 canción", "en": "1 song"},
    "library.songs": {"es": "{n} canciones", "en": "{n} songs"},
    "library.page": {"es": "Página {page} de {pages}", "en": "Page {page} of {pages}"},
    # The attraction mode: nobody has touched anything and there is no music
    "attract.invite": {"es": "¡ELEGÍ UNA CANCIÓN!", "en": "PICK A SONG!"},
    # The legend of the buttons, at the bottom of the jukebox's screens
    "legend.move": {"es": "Mover", "en": "Move"},
    "legend.page": {"es": "Página", "en": "Page"},
    "legend.choose": {"es": "Elegir", "en": "Choose"},
    "legend.back": {"es": "Atrás", "en": "Back"},
    "legend.menu": {"es": "Menú", "en": "Menu"},
    "legend.pause": {"es": "Pausa", "en": "Pause"},
    "legend.play": {"es": "Seguir", "en": "Play"},
    "legend.next": {"es": "Siguiente", "en": "Next"},
    "legend.pause_skip": {"es": "Pausa (mantener: siguiente)", "en": "Pause (hold: next)"},
    "legend.queue": {"es": "Fila", "en": "Queue"},
    "legend.change": {"es": "Cambiar", "en": "Change"},
    "legend.choose_test": {"es": "Elegir y probar", "en": "Choose and test"},
    "legend.pair": {"es": "Emparejar", "en": "Pair"},
    "legend.speakers": {"es": "Probar parlantes", "en": "Try the speakers"},
    "legend.letter": {"es": "Elegir letra", "en": "Pick the letter"},
    "legend.digit": {"es": "Número", "en": "Number"},
    "legend.next_digit": {"es": "Siguiente", "en": "Next"},
    "legend.hold_remove": {"es": "Quitar (mantener)", "en": "Take out (hold)"},
    "legend.hold_delete": {"es": "Borrar (mantener)", "en": "Delete (hold)"},
    "legend.hold_off": {"es": "Apagar (mantener)", "en": "Turn off (hold)"},
    "legend.key_space": {"es": "Espacio", "en": "Space"},
    "legend.volume": {"es": "Volumen", "en": "Volume"},
    "legend.library": {"es": "Biblioteca", "en": "Library"},
    # Now playing
    "status.play": {"es": "Reproduciendo", "en": "Playing"},
    "status.pause": {"es": "En pausa", "en": "Paused"},
    "status.stop": {"es": "Detenido", "en": "Stopped"},
    "nowplaying.volume": {"es": "Volumen", "en": "Volume"},
    "nowplaying.next": {"es": "A continuación: {song}", "en": "Up next: {song}"},
    "nowplaying.picked": {
        "es": "La rocola elige sola: elegí una canción y suena a continuación",
        "en": "The jukebox is choosing: pick a song and it plays next",
    },
    # What the keys of a keyboard are called
    "keys.space": {"es": "Esp", "en": "Space"},
    "keys.delete": {"es": "Bor.", "en": "Del"},
    # Signs over any screen
    "notice.playing": {"es": "Suena: {song}", "en": "Playing: {song}"},
    "notice.playing_many": {"es": "Suenan {n} canciones", "en": "Playing {n} songs"},
    "notice.added": {"es": "Agregada: {song}", "en": "Added: {song}"},
    "notice.added_many": {"es": "Agregadas: {n} canciones", "en": "Added: {n} songs"},
    "notice.after_one": {"es": "Suena después de esta", "en": "It plays after this one"},
    "notice.after": {"es": "Suena después de {n} canciones", "en": "It plays after {n} songs"},
    "notice.waiting": {
        "es": "Esa canción ya está en la fila",
        "en": "That song is already in the queue",
    },
    "notice.full": {"es": "La fila está llena", "en": "The queue is full"},
    "notice.full_detail": {
        "es": "Entra otra cuando termine la que suena",
        "en": "There is room when this song ends",
    },
    "notice.failed": {"es": "No pude poner esa canción", "en": "I could not play that song"},
    "notice.no_credit": {"es": "Poné una ficha para elegir", "en": "Insert a coin to choose"},
    "notice.credit_one": {"es": "Te queda 1 canción", "en": "1 song left"},
    "notice.credits": {"es": "Te quedan {n} canciones", "en": "{n} songs left"},
    "notice.no_credits": {"es": "No te quedan canciones", "en": "No songs left"},
    "notice.coin": {"es": "Ficha aceptada", "en": "Coin accepted"},
    "notice.not_guests": {"es": "Eso lo maneja el dueño", "en": "Only the owner can do that"},
    "notice.board": {
        "es": "¿Los botones no hacen lo que dicen?",
        "en": "Buttons not doing what they say?",
    },
    "notice.board_detail": {
        "es": "Mantené dos 5 segundos, o uno solo 8, para configurarlos",
        "en": "Hold two for 5 seconds, or just one for 8, to set them up",
    },
    "notice.off_failed": {"es": "No pude apagar: {detail}", "en": "I could not turn off: {detail}"},
    # The queue
    "queue.now": {"es": "Suena ahora: {song}", "en": "Playing now: {song}"},
    "queue.empty": {"es": "No hay nada en la fila", "en": "The queue is empty"},
    "queue.minutes": {"es": "en {n} min", "en": "in {n} min"},
    "queue.soon": {"es": "ya", "en": "now"},
    "queue.removed": {"es": "Quitada de la fila", "en": "Taken out of the queue"},
    # The search, the name and the code
    "search.nothing": {"es": "No encontré nada", "en": "Nothing found"},
    "name.hint": {
        "es": "Vacío: el nombre del tema. OK para guardar.",
        "en": "Empty: the theme's name. OK to save.",
    },
    "code.ask": {
        "es": "Para abrir los ajustes, el código de cuatro números",
        "en": "To open the settings, the four-digit code",
    },
    "code.set": {
        "es": "Elegí cuatro números para abrir los ajustes",
        "en": "Pick four digits to open the settings",
    },
    "code.wrong": {"es": "Ese no es el código", "en": "That is not the code"},
    "code.wait": {
        "es": "Tres intentos: esperá {seconds} segundos",
        "en": "Three tries: wait {seconds} seconds",
    },
    "code.saved": {"es": "Los ajustes ahora piden código", "en": "The settings now ask for a code"},
    "code.saved_detail": {
        "es": "Anotalo: sin él hay que instalar de nuevo",
        "en": "Write it down: without it you have to install again",
    },
    # Hold a button to do something that cannot be undone
    "hold.hint": {
        "es": "Mantené Elegir {seconds} segundos",
        "en": "Hold Choose for {seconds} seconds",
    },
    "hold.release": {"es": "Soltá para cancelar", "en": "Let go to cancel"},
    "off.question": {"es": "¿Apagar la rocola?", "en": "Turn the jukebox off?"},
    "off.detail": {
        "es": "Se corta la música. La fila queda guardada.",
        "en": "The music stops. The queue is kept.",
    },
    # Music on the disk
    "music.room": {
        "es": "Quedan {free} libres de {total}: entran unas {songs} canciones más.",
        "en": "{free} left of {total}: room for about {songs} more songs.",
    },
    "music.update": {"es": "Buscar canciones nuevas", "en": "Look for new songs"},
    "music.updating": {"es": "Buscando canciones nuevas", "en": "Looking for new songs"},
    "music.record": {"es": "Borrar: {name}", "en": "Delete: {name}"},
    "music.everything": {"es": "Borrar todo", "en": "Delete everything"},
    "music.frees": {"es": "{n} canciones · libera {size}", "en": "{n} songs · frees {size}"},
    "music.no_way_back": {
        "es": "Lo borrado no vuelve, salvo que lo tengas en otro lado.",
        "en": "There is no way back, unless you have it somewhere else.",
    },
    "music.deleting": {"es": "Borrando...", "en": "Deleting..."},
    "music.deleted": {"es": "Listo: borré {n} canciones", "en": "Done: {n} songs deleted"},
    "music.not_deleted": {"es": "No pude borrar {n}", "en": "I could not delete {n}"},
    "info.room": {"es": "Espacio para música", "en": "Room for music"},
    "info.room_left": {"es": "{free} libres de {total}", "en": "{free} left of {total}"},
    # How the jukebox is used
    "yes": {"es": "Sí", "en": "Yes"},
    "no": {"es": "No", "en": "No"},
    "use.use": {"es": "Uso", "en": "Use"},
    "use.home": {"es": "Casa", "en": "Home"},
    "use.venue": {"es": "Local, con fichas", "en": "Venue, with coins"},
    "use.venue_note": {
        "es": "En un local, la música que suena paga derechos: en Argentina, SADAIC y AADI-CAPIF.",
        "en": "In a venue, playing music means paying royalties: ask who collects them.",
    },
    "use.songs_per_coin": {"es": "Canciones por ficha", "en": "Songs per coin"},
    "use.guests_skip": {"es": "Los invitados saltan temas", "en": "Guests can skip songs"},
    "use.guests_pause": {"es": "Los invitados pausan", "en": "Guests can pause"},
    "use.guests_volume": {
        "es": "Los invitados cambian el volumen",
        "en": "Guests can change the volume",
    },
    "use.coins": {"es": "Fichas contadas", "en": "Coins counted"},
    "use.queue_limit": {"es": "Canciones en la fila", "en": "Songs in the queue"},
    "use.no_limit": {"es": "Sin límite", "en": "No limit"},
    "use.after_queue": {"es": "Al terminar la fila", "en": "When the queue ends"},
    "use.after_azar": {"es": "Al azar, sin parar", "en": "Shuffle, non-stop"},
    "use.after_silencio": {"es": "Silencio", "en": "Silence"},
    "use.start_sound": {"es": "Sonido al prender", "en": "Sound when it turns on"},
    "use.name": {"es": "Nombre en la marquesina", "en": "Name on the marquee"},
    "use.name_theme": {"es": "El del tema", "en": "The theme's"},
    "use.code": {"es": "Código para los ajustes", "en": "Code for the settings"},
    "use.code_set": {"es": "Puesto", "en": "Set"},
    # The buttons
    "wizard.push": {"es": "Mové la palanca hacia", "en": "Move the stick"},
    "wizard.press": {
        "es": "Apretá el botón que querés para",
        "en": "Press the button you want for",
    },
    "wizard.skip": {
        "es": "¿No tenés ese botón? Esperá {seconds} segundos y lo salteo.",
        "en": "Not there? Wait {seconds} seconds and I skip it.",
    },
    "wizard.cancel": {
        "es": "Este hace falta. Sin tocar nada, salgo en {seconds} segundos.",
        "en": "This one is needed. Touch nothing and I leave in {seconds} seconds.",
    },
    "wizard.taken": {
        "es": "Ese ya lo usaste para otra cosa: probá con otro.",
        "en": "That one is already taken: try another.",
    },
    "wizard.saved": {
        "es": "Listo: los botones quedaron guardados",
        "en": "Done: the buttons are saved",
    },
    "wizard.nothing": {"es": "No cambié ningún botón", "en": "No button was changed"},
    "wizard.one_button": {
        "es": "Con un botón: toque elige, mantener vuelve, 2 segundos abre el menú",
        "en": "One button: tap chooses, hold goes back, 2 seconds opens the menu",
    },
    "wizard.no_menu": {
        "es": "Sin botón de menú: mantené Atrás 2 segundos",
        "en": "No menu button: hold Back for 2 seconds",
    },
    "wizard.up": {"es": "Arriba", "en": "Up"},
    "wizard.down": {"es": "Abajo", "en": "Down"},
    "wizard.left": {"es": "Izquierda", "en": "Left"},
    "wizard.right": {"es": "Derecha", "en": "Right"},
    "wizard.select": {"es": "Elegir", "en": "Choose"},
    "wizard.back": {"es": "Atrás", "en": "Back"},
    "wizard.menu": {"es": "Menú", "en": "Menu"},
    "wizard.playpause": {"es": "Pausa", "en": "Pause"},
    "wizard.voldown": {"es": "Bajar el volumen", "en": "Volume down"},
    "wizard.volup": {"es": "Subir el volumen", "en": "Volume up"},
    "wizard.coin": {"es": "Ficha (monedero)", "en": "Coin slot"},
    "wizard.owner": {"es": "Llave del dueño", "en": "Owner's key switch"},
    "wizard.short.up": {"es": "Arriba", "en": "Up"},
    "wizard.short.down": {"es": "Abajo", "en": "Down"},
    "wizard.short.left": {"es": "Izq.", "en": "Left"},
    "wizard.short.right": {"es": "Der.", "en": "Right"},
    "wizard.short.select": {"es": "Elegir", "en": "Choose"},
    "wizard.short.back": {"es": "Atrás", "en": "Back"},
    "wizard.short.menu": {"es": "Menú", "en": "Menu"},
    "wizard.short.playpause": {"es": "Pausa", "en": "Pause"},
    "wizard.short.voldown": {"es": "Vol. –", "en": "Vol. –"},
    "wizard.short.volup": {"es": "Vol. +", "en": "Vol. +"},
    "wizard.short.coin": {"es": "Ficha", "en": "Coin"},
    "wizard.short.owner": {"es": "Llave", "en": "Key"},
    # Menu
    "menu.audio": {"es": "Salida de audio", "en": "Audio output"},
    "menu.info": {"es": "Información del sistema", "en": "System info"},
    "menu.inputtest": {"es": "Probar controles", "en": "Test controls"},
    "menu.queue": {"es": "Ver la fila", "en": "See the queue"},
    "menu.search": {"es": "Buscar", "en": "Search"},
    "menu.owner": {"es": "Ajustes", "en": "Settings"},
    "menu.music": {"es": "Música", "en": "Music"},
    "menu.use": {"es": "Uso", "en": "Use"},
    "menu.wizard": {"es": "Configurar botones", "en": "Set up the buttons"},
    "menu.off": {"es": "Apagar", "en": "Turn off"},
    "menu.theme": {"es": "Tema", "en": "Theme"},
    # Both words, so whoever does not read the current language still finds it.
    "menu.language": {"es": "Idioma / Language", "en": "Language / Idioma"},
    "menu.language_name": {"es": "Español", "en": "English"},
    "header.install": {"es": "INSTALAR EN DISCO", "en": "INSTALL TO DISK"},
    "header.installing": {"es": "INSTALANDO", "en": "INSTALLING"},
    "header.installed": {"es": "LISTO", "en": "DONE"},
    "header.screen": {"es": "TIPO DE PANTALLA", "en": "TYPE OF SCREEN"},
    "header.keys": {"es": "ACCESO POR RED", "en": "NETWORK ACCESS"},
    "menu.screen": {"es": "Tipo de pantalla", "en": "Type of screen"},
    "legend.hold_install": {"es": "Instalar (mantener)", "en": "Install (hold)"},
    "legend.hold_accept": {"es": "Aceptar (mantener)", "en": "Accept (hold)"},
    "legend.hold_remove_key": {"es": "Quitar (mantener)", "en": "Remove (hold)"},
    "legend.restart": {"es": "Reiniciar", "en": "Restart"},
    "legend.keys": {"es": "Ver las claves", "en": "See the keys"},
    "install.looking": {
        "es": "Mirando qué hay en cada disco…",
        "en": "Looking at what is on each disk…",
    },
    "install.which": {
        "es": "Elegí el disco donde va a vivir la rocola. El pendrive no aparece.",
        "en": "Choose the disk the jukebox will live on. The USB stick is not listed.",
    },
    "install.no_disks": {
        "es": "No encontré ningún disco además del pendrive.",
        "en": "I found no disk besides the USB stick.",
    },
    "install.no_probe": {
        "es": "No pude mirar los discos. Apagá, prendé y probá de nuevo.",
        "en": "I could not look at the disks. Turn off, turn on and try again.",
    },
    "install.empty": {"es": "vacío", "en": "empty"},
    "install.unread": {"es": "algo que no pude leer", "en": "something I could not read"},
    "install.used": {"es": "{size} ocupados", "en": "{size} used"},
    "install.small": {"es": "muy chico", "en": "too small"},
    "install.small_detail": {
        "es": "Hace falta un disco de 14 GB o más.",
        "en": "A disk of 14 GB or more is needed.",
    },
    "install.found": {
        "es": "En este disco ya hay una rocola: versión {version}, con {n} canciones.",
        "en": "There is a jukebox on this disk already: version {version}, with {n} songs.",
    },
    "install.found_cut": {
        "es": "En este disco quedó una rocola a medio actualizar, con {n} canciones.",
        "en": "There is a half updated jukebox on this disk, with {n} songs.",
    },
    "install.keeps": {
        "es": "Actualizar conserva la música y los ajustes: botones, parlantes, pantalla y tema.",
        "en": "Updating keeps the music and the settings: buttons, speakers, screen and theme.",
    },
    "install.update": {"es": "Actualizar esta rocola", "en": "Update this jukebox"},
    "install.update_detail": {"es": "conserva todo", "en": "keeps everything"},
    "install.new": {"es": "Instalar de cero", "en": "Install from scratch"},
    "install.new_detail": {"es": "borra todo", "en": "erases everything"},
    "install.music": {
        "es": "Cargaste {n} canciones mientras probabas. ¿Las llevamos a la rocola instalada?",
        "en": "You loaded {n} songs while trying it. Shall we take them to the installed jukebox?",
    },
    "install.music_yes": {"es": "Sí, copiarlas al disco", "en": "Yes, copy them to the disk"},
    "install.music_no": {"es": "No, empezar sin música", "en": "No, start without music"},
    "install.music_no_update": {
        "es": "No, dejar las que ya tiene",
        "en": "No, leave the ones it has",
    },
    "install.will_erase": {"es": "Se va a borrar entero.", "en": "It will be erased completely."},
    "install.inside": {"es": "Adentro tiene: {what}", "en": "Inside there is: {what}"},
    "install.will_use_empty": {
        "es": "Está vacío: no se pierde nada.",
        "en": "It is empty: nothing is lost.",
    },
    "install.will_update": {
        "es": "Se cambia el programa por el de este pendrive.",
        "en": "The program is replaced by the one on this stick.",
    },
    "install.step.partition": {"es": "Preparando el disco", "en": "Getting the disk ready"},
    "install.step.format": {"es": "Preparando el disco", "en": "Getting the disk ready"},
    "install.step.copy": {
        "es": "Copiando la rocola al disco",
        "en": "Copying the jukebox to the disk",
    },
    "install.step.music": {"es": "Copiando la música", "en": "Copying the music"},
    "install.step.music_n": {
        "es": "Copiando la música: {done} de {total}",
        "en": "Copying the music: {done} of {total}",
    },
    "install.step.boot": {
        "es": "Dejando el disco listo para arrancar",
        "en": "Making the disk ready to start",
    },
    "install.remote": {
        "es": "Me están instalando desde otra computadora",
        "en": "Another computer is installing me",
    },
    "install.short_name": {"es": "Rocola {name}", "en": "Jukebox {name}"},
    "install.keep_on": {"es": "NO LA APAGUES", "en": "DO NOT TURN IT OFF"},
    "install.left": {"es": "faltan unos {n} minutos", "en": "about {n} minutes left"},
    "install.left_one": {"es": "falta un minuto", "en": "one minute left"},
    "install.done": {"es": "La rocola quedó instalada", "en": "The jukebox is installed"},
    "install.done_do": {
        "es": "Sacá el pendrive y apretá Elegir para reiniciar.",
        "en": "Take the USB stick out and press Choose to restart.",
    },
    "install.failed": {"es": "No se pudo instalar", "en": "It could not be installed"},
    "install.failed_do": {
        "es": "Probá de nuevo o con otro disco. Si se repite, sacale una foto a esta pantalla.",
        "en": "Try again or with another disk. If it happens again, take a photo of this screen.",
    },
    "install.no_start": {"es": "El instalador no arrancó.", "en": "The installer did not start."},
    "screen.intro": {
        "es": "Se reconoce sola. Si elegís otra y no ves nada, esperá 15 segundos: vuelve.",
        "en": "It is recognized by itself. If you pick another and see nothing, wait 15 seconds.",
    },
    "screen.auto": {"es": "Automática", "en": "Automatic"},
    "screen.vga": {"es": "Monitor de PC", "en": "PC monitor"},
    "screen.crt15_60": {"es": "Arcade o TV de tubo, 60 Hz", "en": "Arcade or tube TV, 60 Hz"},
    "screen.crt15_50": {"es": "Arcade o TV de tubo, 50 Hz", "en": "Arcade or tube TV, 50 Hz"},
    "screen.tv": {"es": "TV con un conversor de VGA", "en": "TV with a VGA converter"},
    "screen.current": {"es": "en uso", "en": "in use"},
    "screen.failed": {
        "es": "No se pudo cambiar la pantalla.",
        "en": "The screen could not be changed.",
    },
    "screen.safe_mode": {
        "es": "La rocola arrancó en modo seguro. Apagala, prendela y elegilo de nuevo.",
        "en": "The jukebox started in safe mode. Turn it off and on, and choose it again.",
    },
    "screen.card": {
        "es": "¿Se ve bien? Apretá cualquier botón",
        "en": "Does it look right? Press any button",
    },
    "screen.card_wait": {
        "es": "Si no, en {seconds} segundos vuelve sola",
        "en": "If not, it goes back by itself in {seconds} seconds",
    },
    "keys.intro": {
        "es": "Quien tenga una de estas claves puede entrar a esta rocola por la red.",
        "en": "Whoever has one of these keys can enter this jukebox over the network.",
    },
    "keys.none": {
        "es": "No hay claves: nadie puede entrar por la red.",
        "en": "There are no keys: nobody can enter over the network.",
    },
    "keys.remove": {"es": "quitar", "en": "remove"},
    "keys.remove_detail": {
        "es": "No va a poder entrar más por la red.",
        "en": "It will not be able to enter over the network any more.",
    },
    "keys.removed": {"es": "Clave quitada", "en": "Key removed"},
    "keys.accepted": {
        "es": "Clave aceptada: ya puede entrar por la red",
        "en": "Key accepted: it can enter over the network now",
    },
    "keys.refused": {"es": "Clave rechazada", "en": "Key refused"},
    "keys.failed": {
        "es": "No se pudo cambiar el acceso por red.",
        "en": "The network access could not be changed.",
    },
    "keys.offer": {"es": "Este pendrive trae esta clave.", "en": "This USB stick brings this key."},
    "keys.offer_detail": {
        "es": "Quien la tenga va a poder entrar a esta rocola por la red y cambiar cualquier cosa.",
        "en": "Whoever has it can enter this jukebox over the network and change anything.",
    },
    "info.access": {"es": "Acceso por red", "en": "Network access"},
    "info.access_on": {"es": "PRENDIDO: {names}", "en": "ON: {names}"},
    "info.off": {"es": "APAGADO", "en": "OFF"},
    "notice.samples": {"es": "Esta es música de muestra", "en": "This is sample music"},
    "notice.samples_detail": {
        "es": "Enchufá un pendrive y aparece la tuya",
        "en": "Plug in a USB stick and yours shows up",
    },
    "import.copying": {
        "es": "Copiando música: {done} de {total}",
        "en": "Copying music: {done} of {total}",
    },
    "import.wait": {"es": "No saques el pendrive", "en": "Do not pull the stick out"},
    "import.done": {"es": "Listo: sumé una canción", "en": "Done: one song added"},
    "import.done_many": {"es": "Listo: sumé {new} canciones", "en": "Done: {new} songs added"},
    "import.nothing_new": {
        "es": "Todo lo del pendrive ya estaba",
        "en": "Everything on the stick was here already",
    },
    "import.pull": {"es": "Podés sacar el pendrive", "en": "You can pull the stick out"},
    "import.same": {
        "es": "{same} ya estaban. Podés sacar el pendrive",
        "en": "{same} were here already. You can pull the stick out",
    },
    "import.some_failed": {
        "es": "{failed} no se pudieron leer. Podés sacar el pendrive",
        "en": "{failed} could not be read. You can pull the stick out",
    },
    "import.full": {
        "es": "No hay más lugar: entraron {new} de {total}",
        "en": "There is no more room: {new} of {total} went in",
    },
    "import.full_live": {
        "es": "En el pendrive hay poco lugar: instalada en un disco entra todo",
        "en": "There is little room on the stick: installed on a disk everything fits",
    },
    "import.full_disk": {
        "es": "Hacé lugar en Ajustes, Música",
        "en": "Make room in Settings, Music",
    },
    "import.removed": {
        "es": "Sacaste el pendrive antes de tiempo: entraron {new} de {total}",
        "en": "The stick was pulled out too soon: {new} of {total} went in",
    },
    "import.removed_detail": {
        "es": "Enchufalo de nuevo y sigue",
        "en": "Plug it in again and it goes on",
    },
    "import.nothing": {
        "es": "No encontré música en el pendrive",
        "en": "I found no music on the stick",
    },
    "import.nothing_detail": {
        "es": "Sirven mp3, flac, ogg, m4a, wav, opus y aac",
        "en": "It takes mp3, flac, ogg, m4a, wav, opus and aac",
    },
    "menu.install": {"es": "Instalar en disco", "en": "Install to disk"},
    "menu.back": {"es": "Volver", "en": "Back"},
    "audio.pair": {"es": "+  Emparejar Bluetooth...", "en": "+  Pair Bluetooth..."},
    "audio.unavailable": {
        "es": "PipeWire no responde todavía. Reintentá en unos segundos.",
        "en": "PipeWire is not answering yet. Try again in a few seconds.",
    },
    "audio.kind.bluetooth": {"es": "Bluetooth", "en": "Bluetooth"},
    "audio.kind.usb": {"es": "USB", "en": "USB"},
    "audio.kind.hdmi": {"es": "HDMI/Digital", "en": "HDMI/Digital"},
    "audio.kind.analog": {"es": "Analógica", "en": "Analog"},
    "audio.kind.other": {"es": "Audio", "en": "Audio"},
    # System info
    "info.audio_output": {"es": "Salida de audio", "en": "Audio output"},
    "info.audio_driver": {"es": "Driver de audio", "en": "Audio driver"},
    "info.video_driver": {"es": "Driver de video", "en": "Video driver"},
    "info.resolution": {"es": "Resolución", "en": "Resolution"},
    "info.display_mode": {"es": "Modo de pantalla", "en": "Display mode"},
    "info.hostname": {"es": "Equipo", "en": "Hostname"},
    "info.ip": {"es": "IP", "en": "IP"},
    "info.kernel": {"es": "Kernel", "en": "Kernel"},
    "info.no_pipewire": {"es": "— (PipeWire no disponible)", "en": "— (PipeWire not available)"},
    "info.kms": {"es": "con KMS", "en": "with KMS"},
    "info.no_kms": {"es": "sin KMS (fbdev)", "en": "no KMS (fbdev)"},
    # Controls test
    "input.intro": {"es": "Apretá teclas o botones.", "en": "Press keys or buttons."},
    "input.waiting": {"es": "Esperando...", "en": "Waiting..."},
    "input.key": {"es": "Tecla «{name}»", "en": 'Key "{name}"'},
    "input.button": {
        "es": "Joystick {joy} · botón {button}",
        "en": "Joystick {joy} · button {button}",
    },
    "input.hat": {"es": "Joystick {joy} · cruceta {value}", "en": "Joystick {joy} · D-pad {value}"},
    "input.axis": {
        "es": "Joystick {joy} · eje {axis} ({value:+.1f})",
        "en": "Joystick {joy} · axis {axis} ({value:+.1f})",
    },
    "input.no_action": {"es": "sin acción", "en": "no action"},
    "input.hint": {
        "es": "Volver: Atrás dos veces o {seconds} s sin tocar nada",
        "en": "To leave: Back twice, or {seconds} s without touching anything",
    },
    # Bluetooth pairing
    "bt.scanning": {
        "es": "Buscando dispositivos... ({seconds}s)",
        "en": "Looking for devices... ({seconds}s)",
    },
    "bt.choose": {
        "es": "Elegí un dispositivo:",
        "en": "Choose a device:",
    },
    "bt.connecting": {
        "es": "Conectando con {name}... ({seconds}s)",
        "en": "Connecting to {name}... ({seconds}s)",
    },
    "bt.connected": {
        "es": "Conectado: {name}\n\nElegilo como salida.",
        "en": "Connected: {name}\n\nChoose it as the output.",
    },
    "bt.failed": {
        "es": "No se pudo conectar a {name}.\n\nReintentá.",
        "en": "Could not connect to {name}.\n\nTry again.",
    },
    "bt.empty": {
        "es": "No se encontraron dispositivos.\n\nPoné el parlante en"
        " modo emparejamiento y reintentá.",
        "en": "No devices found.\n\nPut the speaker in pairing mode and try again.",
    },
    "bt.noadapter": {
        "es": "No hay adaptador Bluetooth.\n\nMuchas PCs no traen BT: conectá un dongle USB.",
        "en": "No Bluetooth adapter.\n\nMany PCs do not have one: plug in a USB dongle.",
    },
}

_current = FALLBACK


def t(key: str, **fields: object) -> str:
    """The text for `key` in the current language, with `fields` filled in."""
    text = CATALOG[key][_current]
    return text.format(**fields) if fields else text


def language() -> str:
    return _current


def set_language(lang: str) -> None:
    global _current
    if lang not in LANGUAGES:
        raise ValueError(f"unknown language {lang!r}")
    _current = lang


def next_language(lang: str) -> str:
    return LANGUAGES[(LANGUAGES.index(lang) + 1) % len(LANGUAGES)]


def normalize(value: str | None) -> str | None:
    """Language code of a locale or a setting: es_AR.UTF-8 -> es, en-US -> en, else None."""
    code = "".join(c for c in value or "" if not c.isspace() and c not in "\"'").lower()
    for sep in "_.@-":
        code = code.split(sep, 1)[0]
    return code if code in LANGUAGES else None


def from_locale(environ: Mapping[str, str]) -> str:
    """Spanish if any of the preferred languages is Spanish, English otherwise.

    The preferred languages are GNU's LANGUAGE list plus the first of LC_ALL,
    LC_MESSAGES and LANG that is set (the one that decides the messages).
    """
    prefs = environ.get("LANGUAGE", "").split(":")
    messages = (environ[k] for k in ("LC_ALL", "LC_MESSAGES", "LANG") if environ.get(k))
    prefs.append(next(messages, ""))
    return "es" if any(normalize(p) == "es" for p in prefs) else FALLBACK


def saved(path: Path | None = None) -> str | None:
    """The language chosen in the menu or the installer (LANGUAGE= in language.conf)."""
    value = None
    try:
        with open(path or LANGUAGE_CONF, encoding="utf-8") as fh:
            for line in fh:
                s = line.strip()
                if s.startswith("LANGUAGE="):
                    value = s.split("=", 1)[1]
    except OSError:
        return None
    return normalize(value)


def from_cmdline(path: Path | None = None) -> str | None:
    """rocola.lang=<es|en> on the kernel command line."""
    try:
        words = Path(path or CMDLINE).read_text(encoding="utf-8").split()
    except OSError:
        return None
    values = [w.split("=", 1)[1] for w in words if w.startswith("rocola.lang=")]
    return normalize(values[-1]) if values else None


def detect(
    environ: Mapping[str, str] | None = None,
    conf: Path | None = None,
    cmdline: Path | None = None,
) -> str:
    """The language to start in. First wins:

    1. ROCOLA_LANG (development and tests, like the other ROCOLA_* variables);
    2. the choice saved from the menu or the installer;
    3. rocola.lang= on the kernel command line;
    4. the system locale.
    """
    env = os.environ if environ is None else environ
    return (
        normalize(env.get("ROCOLA_LANG"))
        or saved(conf)
        or from_cmdline(cmdline)
        or from_locale(env)
    )


def save(lang: str, path: Path | None = None) -> bool:
    """Rewrite LANGUAGE= in language.conf (see save_value)."""
    return save_value(path or LANGUAGE_CONF, "LANGUAGE", lang)


def save_value(target: Path, name: str, value: str) -> bool:
    """Rewrite `name`= in a .conf of /etc/rocola, keeping its comments. Best-effort, like
    audio.conf: the file is rewritten in place because `rocola` owns the file but not
    /etc/rocola, so it cannot replace it."""
    lines: list[str] = []
    found = False
    try:
        if os.path.exists(target):
            with open(target, encoding="utf-8") as fh:
                for line in fh:
                    if line.strip().startswith(f"{name}="):
                        if not found:
                            lines.append(f"{name}={value}\n")
                        found = True
                    else:
                        lines.append(line)
        if not found:
            lines.append(f"{name}={value}\n")
        with open(target, "w", encoding="utf-8") as fh:
            fh.writelines(lines)
    except OSError:
        return False
    return True
