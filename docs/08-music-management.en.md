# 08 · Music management

*English · [Español](08-music-management.md)*

There are three ways to load songs, and you can combine them: **from another USB stick**, **on the jukebox's own
stick** and **preloaded in the image**. The library lives on a **persistent data partition** (`/music`).

## Where the music lives

| Context | Path | Persists |
|---------|------|----------|
| Live (USB stick) | `/music`: the sample music, the music on the same stick (`/music/Pendrive`) and whatever is copied from another one, which stays in RAM | only the one on the same stick; the installer asks whether to take the rest to the disk |
| Installed | **`/music`** partition (ext4, separate from ROOT) | **yes** |

MPD points its `music_directory` at `/music`. Keeping it apart from ROOT lets you **reinstall/upgrade the OS
without losing your songs**.

## From another USB stick

1. Plug in a stick with your songs, loose or in folders, while the jukebox is running or before turning it on. FAT32,
   exFAT, NTFS and ext2/3/4 all work.
2. On whatever screen, it says "Copying music: 300 of 800. Do not pull the stick out".
3. When it ends it says how many were added, how many were here already, and that it can be pulled out. It also tells
   if there is no more room, if it found no music or if somebody pulled it out too soon: plug it in again and it goes
   on.

It copies mp3, flac, ogg, m4a, wav, opus and aac, and the cover of each folder. Two different songs with the same name
are both kept, and one that was already there is not repeated. The stick is mounted read-only: the jukebox never
writes to it.

```
stick ──udev──► rocola-usb-music@sdX1 ──► rocola.importer (as `rocola`) ──► /music ──► MPD ──► screen
```

## On the jukebox's own stick

The [program for Windows and Linux](15-programa-pc.en.md) leaves an ordinary partition on the jukebox's stick, with a
folder called `Música`. It is not copied to memory: the jukebox plays it from there. Songs can be added from any
computer without writing the stick again.

## Sample music

When there is no other, the jukebox plays a few public domain recordings, so it can be tried as soon as it turns on.
They go away when the first song of your own comes in, and are not copied to the disk. The list, with where each one
comes from, is in [`samples/`](../samples/README.en.md).

## Preloaded in the image

To build your own image with music inside, put it in `os/rootfs-overlay/opt/rocola/music/` (git ignores it) and build
with `make rootfs WITH_MUSIC=1`. Without that option it does not go in, so an image to be published carries no music by
mistake. On the stick it is played from there, without copying it to memory.

## Deleting

Settings → **Music** shows how much room each artist and album takes, and deletes them by holding Choose.

## Recommended layout

```
/music/
  Artista/
    Álbum/
      01 - Tema.flac
      cover.jpg
```

An album's cover is the `cover.jpg` (or `.png`/`.webp`) in its folder, or the image embedded
in the files. MPD only finds `cover.*` spelled exactly like that; the USB import adds a
`cover.<ext>` (a hard link, taking up no space) to every folder that only has `Folder.jpg`,
`COVER.JPG` or similar.

It's not mandatory: MPD indexes any folder. The UI groups by **tags** (artist, album, title and
track number) and takes only what is missing from where the file is:

- **Two folders or more**, `Artist/Album/01 - Song.mp3`: the first one is the artist, the last one the album, and the
  number in front, the track. Disc folders (`CD1`, `Disc 2`) and a general folder such as `Music` do not count.
- **A single folder**: it is the artist.
- **A loose file**: the artist and the title come from the name, `Artist - Song.mp3`; if the name has no artist, the
  song goes to "(no artist)".

What the tag says always wins over the folders, and the files are not changed. See [07](07-rocola-app.en.md).

## Rescanning manually

On the jukebox, in Settings → **Music** → **Look for new songs**, or, from the console, `mpc update`.

Next: [09 · Branding](09-branding-theming.en.md).