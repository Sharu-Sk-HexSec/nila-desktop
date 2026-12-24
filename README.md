# Nila Desktop

A private Kali Linux desktop assistant for Sharu. Local Ollama models handle chat. Firebase unlocks the app and syncs history. The desktop interface uses warm cream, forest green, coral and a frosted login card.

## Browser option

Run **python3 web_server.py** in this folder to open [Nila Web](http://localhost:17865/) on your laptop. Sign in with the same Google account to use your synced chats. The local server must be running before the link works. See [Nila Web setup](WEB.md) for the portable launcher and optional menu shortcut.

## Mudhal murai setup

**Kali package.** Save the supplied package in Downloads, then run these commands as your usual desktop user.

```bash
cd ~/Downloads
sudo apt install ./Nila-Desktop.deb
nila-desktop
```

**From this private repository.** Download the source ZIP, extract it and open a terminal in the folder containing this guide. For Kali with the dependencies already installed, run **bash start.sh**. To install a menu launcher from this source, use the following commands.

```bash
bash build-deb.sh
sudo apt install ./Nila-Desktop.deb
nila-desktop
```

1. **Continue with Google** click pannunga. Default browser-la unga Firebase project owner Gmail account select pannunga. Login-ku internet venum. Allow pop-ups for the temporary localhost page if asked. After sign-in, close that browser tab.
2. **Models & tools** open pannunga. Ollama illaina **Install Ollama** click pannunga. Read the terminal prompt. The [official Linux installer](https://docs.ollama.com/linux) may require sudo, and may create a local system service. Enter your password only in your own terminal. If already installed, skip this step.
3. **Refresh** click pannunga. Service off-a irundha **Start Ollama**, then **Refresh**. If the desktop terminal doesn't launch, run **bash /usr/share/nila-desktop/setup-ollama.sh** for the installed package or **bash setup-ollama.sh** in this folder.
4. **Chat · qwen3:1.7b** download pannunga (about 1.4 GB for the model). Existing local chat models work too. Select the model and click **Done**. First reply-ku konjam time aagum.
5. Reply language **Auto**, **Tanglish**, **தமிழ்** or **English** choose pannalaam. Try “Subnet mask-na enna? Simple example sollu.” App menu-la **Nila Desktop** search panni thirumba open pannalaam.

## Features

- Streaming replies, stop, edit or regenerate in a new branch, Markdown and code copy, read aloud, writing canvas and text or PDF exports.
- Search, rename, pin, delete, project folders, temporary chats and a manually editable memory in Settings.
- Drag in supported documents and pictures, paste a screenshot, chat with the selected local vision model and optionally create pictures through ComfyUI.
- The **[tools guide](TOOLS.md)** covers limits and dependencies for optional image creation, microphone dictation and Web search. In the installed app, run **bash /usr/share/nila-desktop/enable-web.sh** in your terminal to enable optional search. No paid model API is required.
- Ctrl+N starts a chat. Ctrl+K searches. Ctrl+B toggles the sidebar. Ctrl+O attaches files. Ctrl+, opens Settings. Shift+Enter adds a new line. Esc stops a reply.
- ChatGPT-specific hosted models, voice calls, video generation, scheduled agents, connectors and managed deep research are not included. Nila never runs commands or programs written by the model.

## Privacy and storage

**Keep this repository and installer private.** This app is configured for the Nila Desktop Firebase project. Google sign-in uses a random, short-lived localhost callback and in-memory credentials. The desktop checks signed Firebase ID tokens, provider, issuer, project and verified owner email. Realtime Database rules independently enforce that same owner and the matching user ID. User registration at Google/Firebase alone does not grant access to Nila. Do not add service account files or passwords. The Firebase web configuration identifies the app and carries no admin privileges.

You need internet at sign-in, for token renewal and for backup. Model requests go to 127.0.0.1:11434. Nila rejects models marked as remote or cloud. Avoid exposing Ollama or ComfyUI to a network. They operate independently of the Nila account lock. Do not share your Linux login.

Text, attachment names, answers, canvas notes and preferences sync in an encrypted snapshot. A local encrypted copy lives in **~/.local/share/nila/**. The encryption key is stored in the owner's private Firebase path and held in memory during a session. This is not end-to-end encryption against Firebase administrators. Never delete the key to reset the app. It also protects saved images.

Original documents and input photos are held in memory for the session. Generated images are stored locally, encrypted, outside the synced text snapshot. AI replies may restate file contents and will be backed up unless you use Temporary mode. External services such as a search provider, a browser, Ollama or ComfyUI may keep their own history. Exports and clipboard copies are ordinary unencrypted data.

Use **Temporary** for an unsaved chat without memory. Wait for **Synced** before closing if you want the newest cloud backup immediately. Pending changes are saved locally and retried on the next sign-in. A conflicting update prompts you for a choice and preserves an encrypted recovery copy. This is a single-laptop app, with a 7 MB compressed encrypted backup limit. For long histories export and prune older conversations.

## Checks and development

```bash
python3 -m unittest discover -s tests -v
```

Tests use temporary local profiles and simulated Ollama, ComfyUI and Firebase responses. They do not sign in or download models. The matching Firebase configuration and Realtime Database security rules are included here for review. The desktop application requires no public hosting.

To remove the installed launcher and program, run **sudo apt remove nila-desktop**. This leaves the encrypted user profile, Firebase data, optional tools, Ollama and downloaded models in place.
