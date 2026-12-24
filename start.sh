#!/bin/bash
set -euo pipefail
if [[ $(id -u) == 0 ]]; then
    echo "Open Nila as your desktop user, without sudo."
    exit 1
fi
base="$(cd -- "$(dirname -- "$0")" && pwd)"
if [[ ! -f "$base/nila.py" ]]; then
    base=/usr/share/nila-desktop
fi
python=/usr/bin/python3
extra="$HOME/.local/share/nila/web-venv/bin/python"
if [[ -x "$extra" ]] && "$extra" -c 'from ddgs import DDGS; import PyQt6, google.auth, cryptography' 2>/dev/null; then
    python="$extra"
fi
if ! "$python" -c 'import requests,google.oauth2.id_token,cryptography.fernet,PyQt6.QtWidgets' 2>/dev/null; then
    echo "Install the desktop requirements, then reopen Nila."
    echo "sudo apt install python3-pyqt6 python3-cryptography python3-google-auth python3-requests poppler-utils"
    exit 1
fi
exec "$python" -B "$base/nila.py"
