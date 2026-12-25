#!/bin/bash
set -euo pipefail
umask 022
cd -- "$(dirname -- "$0")"
out="$(realpath -m "${1:-Nila-Desktop.deb}")"
stage="$(mktemp -d)"
trap 'rm -rf -- "$stage"' EXIT
mkdir -p "$stage/DEBIAN" "$stage/usr/share/nila-desktop/ui" "$stage/usr/share/applications" "$stage/usr/share/icons/hicolor/scalable/apps" "$stage/usr/bin"
install -m 644 package/control "$stage/DEBIAN/control"
install -m 644 package/nila-desktop.desktop "$stage/usr/share/applications/"
install -m 644 package/nila-desktop.svg "$stage/usr/share/icons/hicolor/scalable/apps/"
install -m 755 start.sh "$stage/usr/bin/nila-desktop"
install -m 644 nila.py look.py engine.py reply_language.py tanglish.py vault.py kali_guide.py guide_view.py coding.py coding_view.py tool_setup.py setup_view.py README.md TOOLS.md "$stage/usr/share/nila-desktop/"
install -m 755 setup-ollama.sh enable-web.sh "$stage/usr/share/nila-desktop/"
install -m 644 ui/login.html "$stage/usr/share/nila-desktop/ui/"
if command -v desktop-file-validate >/dev/null; then
    desktop-file-validate package/nila-desktop.desktop
fi
dpkg-deb --root-owner-group --build "$stage" "$out"
