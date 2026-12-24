#!/bin/bash
set -euo pipefail
if [[ $(id -u) == 0 ]]; then
    echo "Run as your own desktop user, without sudo."
    exit 1
fi
target="$HOME/.local/share/nila/web-venv"
umask 077
echo "This optional feature installs ddgs from PyPI in a private virtual environment."
echo "Only questions sent with Web enabled will go to search providers."
/usr/bin/python3 -m venv --system-site-packages "$target"
"$target/bin/python" -m pip install 'ddgs>=9,<10'
"$target/bin/python" -c 'from ddgs import DDGS; import PyQt6, google.auth, cryptography'
echo "Ready. Close and reopen Nila to enable Web."
