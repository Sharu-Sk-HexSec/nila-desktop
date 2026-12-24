#!/bin/bash
set -eu
echo "Nila • Ollama setup"
if command -v ollama >/dev/null; then
    ollama --version || true
else
    echo "This downloads the official Linux installer from https://ollama.com/install.sh."
    echo "It installs Ollama system-wide. You may need sudo. No model is downloaded here."
    read -r -p "Continue? [y/N] " decision
    if [[ "$decision" != y && "$decision" != Y ]]; then exit 0; fi
    dir=$(mktemp -d)
    trap 'rm -f "$dir/install.sh"; rmdir "$dir"' EXIT
    curl --proto '=https' --proto-redir '=https' -fsSL https://ollama.com/install.sh -o "$dir/install.sh"
    sh "$dir/install.sh"
fi
read -r -p "Press Enter, then choose Refresh in Nila. "
