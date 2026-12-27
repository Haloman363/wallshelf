<p align="center"><img src="docs/assets/icon.svg" width="96" alt="Wallshelf icon"></p>
<h1 align="center">Wallshelf</h1>
<p align="center"><b>Sort your wallpapers by screen shape and resolution.</b><br>
Shows the plan first. Never overwrites.<br>
<a href="https://wallshelf.haloman.meme">Website</a> · <a href="https://github.com/Haloman363/wallshelf/releases/latest">Download</a> ·
<a href="https://wallshelf.haloman.meme/app/">Browser version</a></p>
<p align="center"><img src="docs/assets/main.png" width="560" alt="Wallshelf window listing destination folders with thumbnails"></p>

## Install

Download `Wallshelf-x86_64.AppImage` from the [latest release](https://github.com/Haloman363/wallshelf/releases/latest), then:

```bash
chmod +x Wallshelf-x86_64.AppImage
./Wallshelf-x86_64.AppImage
```

It uses your system's Python 3.11+, GTK 4, libadwaita 1.5+ and PyGObject.

| Distro | Dependencies |
|--------|--------------|
| Fedora (incl. Bazzite, Kinoite) | `sudo dnf install python3-gobject gtk4 libadwaita` |
| Ubuntu 24.04+, Debian 13+ | `sudo apt install python3-gi gir1.2-gtk-4.0 gir1.2-adw-1` |
| Arch | `sudo pacman -S python-gobject gtk4 libadwaita` |

WebP, AVIF, HEIC and JPEG XL need your distro's GdkPixbuf loader for that format (for WebP: `webp-pixbuf-loader`).

## Use

1. Choose your wallpaper folder.
2. Check the plan. Open a folder to see what goes in it, and look through **Check these**.
3. Press **Copy to…** and pick a destination. Output goes to `Wallshelf/<your folders>/<shape>/<resolution>/`.

| Shape | Width ÷ height | | Resolution | Short side at least |
|---|---|---|---|---|
| superwide | 3 | | 5K | 2880 |
| ultrawide | 2 | | 4K | 2160 |
| landscape | 1 | | 1440p | 1440 |
| portrait | under 1 | | 1080p | 1080 |
| | | | 720p | 720 |

Smaller images go to `small`, and files that cannot be decoded to `_unreadable`. **Move instead of copy** deletes an
original only after its copy is verified; skipped duplicates and unreadable files stay where they are.

## Develop

```bash
./wallshelf.py --demo                     # generated sample wallpapers
./wallshelf.py --list ~/Pictures          # print the plan, no window
python3 -m unittest discover -s tests -v
node tests/web.mjs                        # the browser version in docs/app/
./build-appimage.sh                       # needs appimagetool and zsync
```

Pushing a `v*` tag builds the AppImage and publishes a release.

MIT licensed.
