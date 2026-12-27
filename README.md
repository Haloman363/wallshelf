<p align="center">
  <img src="docs/assets/icon.svg" width="96" alt="Wallshelf icon">
</p>

<h1 align="center">Wallshelf</h1>

<p align="center">
  <b>Every wallpaper on the right shelf: sorted by screen shape and resolution.</b>
</p>

<p align="center">
  <a href="https://wallshelf.haloman.meme">Website</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#how-it-sorts">How it sorts</a> ·
  <a href="#duplicates">Duplicates</a> ·
  <a href="#safety">Safety</a> ·
  <a href="https://wallshelf.haloman.meme/app/">Browser version</a>
  <br><br>
  <a href="https://github.com/Haloman363/wallshelf/actions/workflows/ci.yml"><img alt="ci" src="https://github.com/Haloman363/wallshelf/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-ff6f86">
  <img alt="GTK 4 + libadwaita" src="https://img.shields.io/badge/GTK4-libadwaita-3584e4">
  <img alt="Python 3" src="https://img.shields.io/badge/python-3-yellow">
  <img alt="Linux and Windows" src="https://img.shields.io/badge/runs%20on-Linux%20%7C%20Windows-5b6270">
</p>

<p align="center">
  <img src="docs/assets/main.png" width="560" alt="Wallshelf listing the folder each wallpaper will go to, with thumbnails">
</p>

Point Wallshelf at a messy wallpaper folder. It reads every image, works out which screens it suits,
and shows you the folders it would make before touching anything. Then copy the sorted set, or move it.
Nothing is uploaded and nothing is ever overwritten.

## Quick start

**Linux (AppImage):** download `Wallshelf-x86_64.AppImage` from the
[latest release](https://github.com/Haloman363/wallshelf/releases/latest), then:

```bash
chmod +x Wallshelf-x86_64.AppImage
./Wallshelf-x86_64.AppImage
```

It knows its GitHub update source, so Gear Lever can update it.

**Windows 10 and 11:** download
[`Wallshelf-x86_64.exe`](https://github.com/Haloman363/wallshelf/releases/latest/download/Wallshelf-x86_64.exe)
and run it. It is a single portable program with everything inside, so there is nothing to install. It is not
code signed, so SmartScreen may warn you: **More info**, then **Run anyway**. The first start takes a few
seconds while it unpacks.

**From source (Linux):**

```bash
git clone https://github.com/Haloman363/wallshelf.git
cd wallshelf
./wallshelf.py
```

There is nothing to build and nothing to pip install. It uses your system's Python 3.11+, GTK 4,
libadwaita 1.5+ and PyGObject:

| Distro | Install the dependencies |
|--------|--------------------------|
| Fedora (incl. Bazzite, Kinoite) | `sudo dnf install python3-gobject gtk4 libadwaita` |
| Ubuntu 24.04+, Debian 13+ | `sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1` |
| Arch, Manjaro | `sudo pacman -S python-gobject gtk4 libadwaita` |

## How to use it

1. **Choose your wallpaper folder.** Any depth of subfolders is fine.
2. **Check the plan.** Every destination folder is listed with a thumbnail. Open one to see its images.
3. **Press Copy to…** and pick a destination. Everything goes under `Wallshelf/` there.

| I want to... | Turn on or open |
|--------------|-----------------|
| Sort inside my own categories | **Keep my subfolders** (on by default) |
| Leave out identical files | **Skip exact duplicates** (on by default) |
| Only take images big enough for my monitor | **Only images that cover my screen** |
| Not keep two copies on disk | **Move instead of copy** |
| Find resized or re-saved copies | **Check these**, at the bottom |

The screen filter starts at your first monitor's size; change the width and height for any other screen.

<p align="center">
  <img src="docs/assets/screen-filter.png" width="520" alt="Screen filter opened, with width and height">
</p>

## How it sorts

Output is `Wallshelf/<your folders>/<shape>/<resolution>/<image>`.

| Shape | Width ÷ height | Typical screens |
|-------|----------------|-----------------|
| `superwide` | 3 or more | 32:9 |
| `ultrawide` | 2 to 3 | 21:9 |
| `landscape` | 1 to 2 | 16:9, 16:10, 4:3 |
| `portrait` | under 1 | phones, rotated monitors |

Resolution is the largest screen class the image fully covers, judged on its **short side**, so
ultrawide and portrait images rank correctly:

| Folder | `5K` | `4K` | `1440p` | `1080p` | `720p` | `small` |
|--------|------|------|---------|---------|--------|---------|
| Short side at least | 2880 | 2160 | 1440 | 1080 | 720 | under 720 |

It reads JPEG, PNG, GIF, BMP and TIFF. WebP, AVIF, HEIC and JPEG XL need your distro's GdkPixbuf
loader for that format (for WebP: `webp-pixbuf-loader`). Files that cannot be decoded go to
`_unreadable`, so nothing silently goes missing.

## Duplicates

- **Exact duplicates** are files with identical contents. One is sorted, the rest are skipped.
- **Look-alikes** are pictures that match after resizing or re-encoding. They are only listed, never
  skipped: you decide which to keep.

<p align="center">
  <img src="docs/assets/lookalikes.png" width="520" alt="A full size wallpaper and its smaller copy listed as look-alikes">
</p>

## Safety

- **You see the plan first.** Nothing is written until you pick a destination.
- **Nothing is overwritten.** An identical file is left as it is; a different file with the same name is
  saved as `name (2)`. Running it again is safe.
- **Move is verified.** An original is deleted only after its copy is read back and matches. Skipped
  duplicates and unreadable files stay where they are.
- **Overlapping folders are refused**, so a move cannot eat its own output.
- **Symlinks are ignored.**

<p align="center">
  <img src="docs/assets/move.png" width="520" alt="Confirmation before moving 8 images">
</p>

## FAQ

**Why are there fewer images in the plan than in my folder?** Exact duplicates are skipped, and the
screen filter leaves out images that are too small. The duplicates are listed under **Check these**.

**Why did a 1920×1200 image go to `1080p`?** It covers a 1080p screen, not a 1440p one.

**Is there a macOS version, or one I do not have to download?** The
[browser version](https://wallshelf.haloman.meme/app/) sorts the same way. Chrome and Edge can copy and
move; Firefox and Safari give you a ZIP.

**Can I script it?** `./wallshelf.py --list <folder>` prints each image and where it would go,
tab-separated, without opening a window.

## Limits

- A folder row shows its first 200 thumbnails. All of its images are still sorted.
- Look-alike detection skips flat, featureless images, and can miss heavily cropped or edited copies.
- New: it has been tested with generated sample images, not yet with large real libraries.
- The Windows build is tested only by CI (tests, then launching the program); it has not been used by hand on a PC.

## For developers

It is a single file, `wallshelf.py`. The sorting and file rules need no display, so the tests run anywhere.

```bash
python3 -m unittest discover -s tests -v   # sorting, duplicates, copy and move safety
./wallshelf.py --demo                      # generated sample wallpapers
./wallshelf.py --demo --shot out.png       # save a screenshot of the window and quit
node tests/web.mjs                         # the browser version in docs/app/
./build-appimage.sh                        # needs appimagetool and zsync
```

CI runs the tests on Ubuntu, Fedora, Arch and Windows, and builds the Windows program with PyInstaller
(`wallshelf.spec`, under MSYS2). Pushing a `v*` tag publishes a release with the AppImage and the `.exe`.

## License

[MIT](LICENSE).
