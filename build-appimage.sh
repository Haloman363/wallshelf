#!/usr/bin/env bash
# Build dist/Wallshelf-x86_64.AppImage. Needs appimagetool (or $APPIMAGETOOL) and zsyncmake. Runs on the host's Python, GTK 4 and libadwaita.
# ponytail: GTK is not bundled; bundle it if distros without libadwaita 1.5 must be supported.
set -euo pipefail
tool="${APPIMAGETOOL:-appimagetool}"
command -v "$tool" >/dev/null || { echo "appimagetool not found: https://github.com/AppImage/appimagetool/releases" >&2; exit 1; }
command -v zsyncmake >/dev/null || { echo "zsyncmake not found: install zsync" >&2; exit 1; }
here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
id=io.github.haloman363.Wallshelf
dir="$(mktemp -d)"
trap 'rm -rf "$dir"' EXIT
chmod 755 "$dir"
mkdir -p "$here/dist"
cp "$here/wallshelf.py" "$here/data/$id.svg" "$dir/"
cat > "$dir/AppRun" <<'RUN'
#!/bin/sh
# /usr/bin/python3 on purpose: a brew or pyenv python has no PyGObject
exec /usr/bin/python3 "$APPDIR/wallshelf.py" "$@"
RUN
chmod +x "$dir/AppRun"
cat > "$dir/$id.desktop" <<DESKTOP
[Desktop Entry]
Type=Application
Name=Wallshelf
Comment=Sort wallpapers by screen shape and resolution
Exec=AppRun
Icon=$id
Categories=Utility;Graphics;
Terminal=false
X-AppImage-Version=$(python3 "$here/wallshelf.py" --version | awk '{print $NF}')
DESKTOP
# -u lets Gear Lever and AppImageUpdate find new releases; the .zsync lands in the current directory
cd "$here/dist"
ARCH=x86_64 "$tool" -u "gh-releases-zsync|Haloman363|wallshelf|latest|Wallshelf-x86_64.AppImage.zsync" \
    "$dir" Wallshelf-x86_64.AppImage
