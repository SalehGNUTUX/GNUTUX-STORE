#!/bin/sh
# GNUTUX Store desktop app: install for the current user (no administrator
# rights), or for the whole system when run as root or with PREFIX.
#   sh app/install.sh            install        sh app/install.sh --remove   remove
#   curl -fsSL https://raw.githubusercontent.com/SalehGNUTUX/GNUTUX-STORE/main/app/install.sh | sh
# Needs Python 3, GTK 4 and libadwaita with their Python bindings:
#   Debian/Ubuntu: python3-gi gir1.2-gtk-4.0 gir1.2-adw-1
#   Fedora: python3-gobject gtk4 libadwaita      Arch: python-gobject gtk4 libadwaita
set -eu
RAW=https://raw.githubusercontent.com/SalehGNUTUX/GNUTUX-STORE/main/app
if [ -z "${PREFIX:-}" ]; then
    if [ "$(id -u)" = 0 ]; then PREFIX=/usr/local; else PREFIX="$HOME/.local"; fi
fi
BIN="$PREFIX/bin/gnutux-store"
MENU="$PREFIX/share/applications/org.gnutux.Store.desktop"
ICON="$PREFIX/share/icons/hicolor/scalable/apps/org.gnutux.Store.svg"
if [ "${1:-}" = --remove ]; then
    rm -f "$BIN" "$MENU" "$ICON"
    echo "GNUTUX Store removed from $PREFIX (apps you installed with it stay)."
    exit 0
fi
here="$(cd "$(dirname "$0")" 2>/dev/null && pwd || echo .)"
get() {  # get FILE DESTINATION MODE: the copy next to this script, else from GitHub
    mkdir -p "$(dirname "$2")"
    if [ -f "$here/gnutux-store" ] && [ -f "$here/$1" ]; then cp "$here/$1" "$2.new"
    else curl -fsSL "$RAW/$1" -o "$2.new"; fi
    chmod "$3" "$2.new" && mv "$2.new" "$2"
}
get gnutux-store "$BIN" 755
get org.gnutux.Store.desktop "$MENU" 644
get org.gnutux.Store.svg "$ICON" 644
sed -i "s|^Exec=.*|Exec=\"$BIN\"|" "$MENU"
update-desktop-database "$PREFIX/share/applications" 2>/dev/null || :
gtk-update-icon-cache -q -t -f "$PREFIX/share/icons/hicolor" 2>/dev/null || :
python3 -c 'import gi; gi.require_version("Gtk","4.0"); gi.require_version("Adw","1"); from gi.repository import Adw' 2>/dev/null \
    || echo "Note: install GTK 4, libadwaita and their Python bindings first (see the top of this script)."
echo "GNUTUX Store is installed in $PREFIX; it is in the application menu."
