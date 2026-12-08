#!/usr/bin/env bash
# Installs the built Peersive (dist/Peersive or dist/Peersive/Peersive) for your user only: no sudo needed.
#   ./packaging/linux/install.sh            install
#   ./packaging/linux/install.sh --uninstall
set -e
HERE="$(cd "$(dirname "$0")/../.." && pwd)"
BIN="$HOME/.local/bin"; APPS="$HOME/.local/share/applications"; ICONS="$HOME/.local/share/icons/hicolor/256x256/apps"; DEST="$HOME/.local/opt/peersive"
if [ "$1" = "--uninstall" ]; then
  rm -rf "$DEST" "$BIN/peersive" "$APPS/peersive.desktop" "$ICONS/peersive.png" "$HOME/.config/autostart/peersive.desktop"
  echo "Peersive removed. Your data in ~/.local/share/Peersive is kept; delete that folder too if you want it gone."; exit 0
fi
if   [ -d "$HERE/dist/Peersive" ]; then SRC="$HERE/dist/Peersive"; EXE="$DEST/Peersive"
elif [ -f "$HERE/dist/Peersive" ]; then SRC="$HERE/dist/Peersive"; EXE="$DEST/Peersive"
else echo "Build first:  ./build_unix.sh   (see docs/BUILDING.md)"; exit 1; fi
mkdir -p "$DEST" "$BIN" "$APPS" "$ICONS"
if [ -d "$SRC" ]; then cp -a "$SRC/." "$DEST/"; else cp "$SRC" "$DEST/Peersive"; fi
chmod +x "$DEST/Peersive"; ln -sf "$DEST/Peersive" "$BIN/peersive"
cp "$HERE/packaging/peersive.png" "$ICONS/peersive.png"
sed "s|^Exec=.*|Exec=$DEST/Peersive|" "$HERE/packaging/linux/peersive.desktop" > "$APPS/peersive.desktop"
command -v update-desktop-database >/dev/null && update-desktop-database "$APPS" || true
echo "Installed. Find Peersive in your application menu, or run: peersive"
echo "Window tracking needs one of: xdotool (X11), Sway/Hyprland (built in), kdotool (KDE Wayland), the 'Window Calls' extension (GNOME Wayland)."
