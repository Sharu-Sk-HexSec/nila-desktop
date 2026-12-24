# Nila Web

Use Nila in a browser on your Kali laptop. This is a separate interface. It does not replace Nila Desktop, modify the Ollama service, or expose your model to the internet.

## Quick start for Sharu

**Already installed Nila Desktop?** The laptop has the Python dependencies. From the folder holding the supplied launcher, run the following command without sudo.

```bash
python3 Nila-Web.pyz
```

The browser opens [Nila Web on this laptop](http://localhost:17865/). Keep the terminal open. To also add a shortcut under Applications, start it once with **python3 Nila-Web.pyz --install**. The menu shortcut starts the same local website. Press Ctrl+C in its terminal to stop it.

**From this repository**, open a terminal in the project folder. Use **python3 web_server.py** to start directly. Use **python3 build_web.py** to make your own portable launcher. No npm or cloud hosting is required.

1. **Continue with Google** click panni Nila Desktop-ku use pannina adhe Google account select pannunga. Google login-ukkum history sync-ukkum internet venum.
2. **Models & tools** open pannunga. Ollama innum install pannalaina, Nila Desktop-la Install Ollama use pannalaam. From this repository you can also run **bash setup-ollama.sh**. Review the installer prompts before proceeding.
3. Ollama service stop aagirundha, vera terminal-la **ollama serve** run pannunga. Already running-na indha step skip pannunga.
4. **Refresh models** click pannitu installed model select pannunga. First time use-ku **qwen3:1.7b** download pannalaam. Photo analysis-ku **qwen3-vl:2b** choose pannunga.
5. Type your message and press Enter. Shift+Enter adds a new line. The language menu includes Tanglish, Tamil and English. Use Ctrl+K to search, Ctrl+B for the sidebar and Esc to stop a reply.

## What travels where

- Google sign-in and encrypted chat history use the same Firebase project as Nila Desktop. Firebase rules limit the database to the verified owner and matching user ID. The browser uses in-memory auth. Sign in again after a reload.
- Ollama, document extraction, images and voice dictation use the laptop. Local Nila Web binds only to 127.0.0.1. Use the exact **localhost** URL above. Do not forward its port or the Ollama port.
- Chat text, file names, notes, preferences and project names are synced. Temporary chats skip memory and backup. File bodies stay in session memory unless reproduced by the model. ComfyUI, web search providers and other tools may retain their own data. Browser exports are plain files.
- Use the **Synced** button before switching between the desktop and browser. Unsaved desktop changes are not visible on the website. If both interfaces edit history simultaneously, a conflicting cloud write is rejected. Export the unsynced version before reloading. The app never merges by overwriting a newer snapshot.
- The optional online front end requires a trusted deployment URL and its own Firebase authorized domain. Once configured, close any earlier helper and use **python3 Nila-Web.pyz --site YOUR_EXACT_NILA_HTTPS_ORIGIN** to allow only that one hosted origin for this session. Never use someone else’s site. Without this option only the localhost site is allowed. It can display saved history without a running model. For private laptop tools, use the local helper on the same machine. Some browsers may prompt for local network access. If the browser blocks it, open the local URL.
- Click **Models & tools** for setup. See [TOOLS.md](TOOLS.md) for optional ComfyUI, Whisper and web search dependencies. Browser voice recording needs FFmpeg, microphone permission, a supported MediaRecorder and the local Whisper model. Read-aloud uses local browser voices. No external model API is needed.
- This interface does not run model-generated commands, scrape the laptop, or connect to another computer. It is designed for personal use on one laptop.

## Checks

Run these commands from the repository root. The tests use simulated model and database responses, fixtures for the HTTP request handlers, and independent desktop/browser encryption compatibility checks.

```bash
python3 -m unittest discover -s tests -v
node tests/web_ui.cjs
python3 build_web.py
python3 Nila-Web.pyz --check
```

Use a recent Firefox or Chromium browser and Python 3.10 or newer. The optional menu shortcut is stored at **~/.local/share/applications/nila-web.desktop**. Its private launcher and icon are in **~/.local/share/nila/**. Keep this directory private. Removing either app does not delete your cloud data.
