# Nila Desktop

A private Kali Linux desktop assistant for Sharu. Local Ollama models handle chat. Firebase unlocks the app and syncs history. The desktop interface uses warm cream, forest green, coral and a frosted login card.

## Browser option

Run `python3 web_server.py` in this folder to open [Nila Web](http://localhost:17865/) on your laptop. Sign in with the same Google account to use your synced chats. The local server must be running before the link works. See [Nila Web setup](WEB.md) for the portable launcher and optional menu shortcut.

## First-time setup

**Kali package.** Save the supplied package in Downloads, then run these commands as your usual desktop user.

```bash
cd ~/Downloads
sudo apt install ./Nila-Desktop-1.3.1.deb
nila-desktop
```

**From this repository.** Download the source ZIP, extract it and open a terminal in the folder containing this guide. For Kali with the dependencies already installed, run `bash start.sh`. To install a menu launcher from this source, use the following commands.

```bash
bash build-deb.sh
sudo apt install ./Nila-Desktop.deb
nila-desktop
```

1. Click **Continue with Google** and select the Google account that owns the Firebase project. Sign-in requires internet access. Allow pop-ups for the temporary localhost page if prompted. Close the browser tab after signing in.
2. For coding, type `/setup` in the chat box. You can also open **Coding agents → Install All** or **Models & tools → Install All**. Check the list, then click **Install All** to start. For a smaller chat-only setup use **Models & tools → Install Ollama**, refresh and download **Chat · qwen3:1.7b** instead.
3. After setup, open **Models & tools**. If the service is stopped, click **Start Ollama**, then **Refresh**. Select a local model and click **Done**.
4. Choose **Auto**, **Tanglish**, **Tamil** or **English**. Try “What is a subnet mask? Explain it with a simple example.” To reopen the app, search for **Nila Desktop** in the applications menu.

## Tanglish replies

Choose **Tanglish** in the chat bar to keep explanations in spoken Tamil written with English letters. Try “Oru folder-a rename panna enna seiyanum?” Nila asks the model to preserve commands, code and error messages, and assumes Kali Linux for help with this laptop unless you specify another system. Start a new chat if previous replies keep affecting the style.

**Auto** recognizes common spelling variations and checks recent questions in the same chat for short follow-ups like “Next?” For a document in another language, specify the language in your request. In Auto, “English la ezhuthu” selects English.

For short Tanglish answers, Nila can request spoken Tamil and convert the Tamil words to English letters while the reply arrives. It skips backtick-delimited code and links, and uses no translation service. Romanized spellings and the model’s phrasing can vary. To keep Tamil script, select **தமிழ்**.

The desktop chat, **Ask Nila** and Nila Web share the same reply instructions. The built-in Kali guide also includes locally written Tanglish descriptions for common tools. The quality of generated text depends on the selected Ollama model. External coding agents have their own settings.

## Faster replies on a laptop

**Settings & memory → Fast chat** is on by default unless extra thinking is enabled. It asks for a concise answer and uses at most the last two exchanges for short, ordinary chat questions. Saved history stays intact. Turn Fast chat off for more context. File analysis, web searches, study, coding and explicit requests for detailed steps keep the longer prompt.

In Fast chat, a **Tanglish guide** label identifies a built-in answer to a simple definition question such as “DNS na enna?” or “RAM na enna?” These 21 short explanations require no model request. Add a specific follow-up, switch to Study or disable Fast chat to ask the model.

1. Open **Models & tools**, choose an installed model and click **Load now** to load it before sending a question. This desktop action sends no chat content. It can take time and uses RAM. Fast chat asks Ollama to keep the model loaded for ten minutes after a reply. A first load can still be slow.
2. If the selected model is too slow, try **Quick chat · qwen3:1.7b**. The optional download is about 1.4 GB. Select it from the list once downloaded. A smaller model can make more language or reasoning mistakes. Nila never changes your model just because you enabled Fast chat.

## Install All

Nila Desktop 1.3.1 checks the commands on this computer and asks local Ollama which models are available. Opening the panel only checks status. Already installed items are skipped. Uncheck anything you want to leave out and choose **Install selected**. You can use the globe beside each item to review its source.

| Component | Installer or model |
| --- | --- |
| [Ollama](https://docs.ollama.com/linux) | Official Linux installer. It may request sudo and create a system service. |
| [Qwen 3.5](https://ollama.com/library/qwen3.5:4b) | Local `qwen3.5:4b` download through Ollama, about 4 GB. |
| [Claude Code](https://code.claude.com/docs/en/setup) | Anthropic's native installer |
| [Codex CLI](https://developers.openai.com/codex/cli/) | OpenAI's standalone Linux installer |
| [OpenCode](https://opencode.ai/docs/) | OpenCode's Linux installer |
| [Droid](https://docs.ollama.com/integrations/droid) | Factory's CLI installer |

**During setup.** Keep the terminal open. Nila downloads the official installer scripts over HTTPS and runs them one at a time. They can modify your PATH and download additional software. Allow extra space beyond the model size. Enter your password only at an expected system prompt in the terminal. If needed, the model download starts Ollama on the loopback interface. The service can keep running after you close Nila. The installer does not launch any coding agents, sign you into them or provide paid accounts.

**Progress and retry.** Use **Run in background** to return to Nila, then type `/setup` to see progress again. **Stop after this step** leaves completed installations in place. Ctrl+C in the terminal interrupts the current installer. Signing out cancels queued steps while the current step can still finish. Failed steps appear in the panel. Review the terminal message and click **Retry selected**. If the model could not be checked, start Ollama and choose **Check again**. Existing binaries are detected by name. Check their versions separately if a command is outdated.

## Features

- Streaming replies, stop, edit or regenerate in a new branch, Markdown and code copy, read aloud, writing canvas and text or PDF exports.
- Search, rename, pin, delete, project folders, temporary chats and a manually editable memory in Settings.
- Drag in supported documents and pictures, paste a screenshot, chat with the selected local vision model and optionally create pictures through ComfyUI.
- See the [tools guide](TOOLS.md) for image creation, microphone dictation and file limits. See [Web search and updates](#web-search-and-updates) for current information and version checks. No paid model API is required.
- Ctrl+N starts a chat. Ctrl+K searches. Ctrl+B toggles the sidebar. Ctrl+O attaches files. Ctrl+, opens Settings. Shift+Enter adds a new line. Esc stops a reply.
- ChatGPT-specific hosted models, voice calls, video generation, scheduled agents, connectors and managed deep research are not included. Nila chat displays suggested code without running it. External coding agents have their own permissions.

## Coding agents on desktop

After sign-in, click **Coding agents**, press **Ctrl+Shift+A** or type `/agents` in a desktop chat. Open a trusted project or use **New** to create a folder. Recent folders are kept for this sign-in session. The small close button beside **Project** forgets the folder and leaves its files intact.

Use **Models & setup** to install or start Ollama and select an installed model. You can download [qwen3.5:4b](https://ollama.com/library/qwen3.5:4b) there if you want a model with tool support. Allow about 4 GB for the download and additional memory while it runs. For agents, Ollama recommends a [context window of at least 64K](https://docs.ollama.com/context-length). Increasing this setting uses more memory. Nila leaves the setting under your control.

### Ask Nila about code or a terminal error

Select **Ask Nila** for a temporary conversation with a local model. Check up to four UTF-8 text files, then click **Review code** or **Write tests** and edit the prompt before sending. For terminal help, choose **Terminal error** and paste the error without passwords or tokens. For example, ask “Indha Python error yen varudhu? Simple-a explain pannu.” Nila follows your reply language setting.

This panel sends your question, recent panel messages and excerpts from checked files to local Ollama. It keeps these messages out of the main chat and Firebase backup. It never runs commands or edits files. Clearing the conversation or switching projects discards the panel history. Each file can be up to 1 MB. Excerpts come from the first 48,000 characters. The tree displays up to 500 entries per directory and skips hidden items, symlinks, common build folders and some sensitive filenames. Check files for secrets yourself before sending.

### Open a coding agent in a terminal

1. Pick a local model with tool support. Select an agent. If it is missing, use **Install All** or open its **Setup guide** for a manual installation. Choose **Refresh** after installing a command-line tool.
2. Select **Review launch**. Verify the folder and exact command. Click **Open terminal** to start the interactive session. Enter your task in the terminal, for example “Explain the project structure before changing any files.”
3. Review the agent's permission prompts and any proposed changes. Exit the agent and close the terminal when done.

Nila uses [Ollama's launcher](https://docs.ollama.com/cli) with the selected local model. The package does not include these external tools, model weights or paid model access. When the launcher is unavailable, check that Ollama is up to date and that `x-terminal-emulator` works.

**Agent permissions.** The checkboxes only select files for **Ask Nila**. An external agent runs as your Linux user and can read other files, edit code, execute commands and use online services according to its configuration. It can keep its own history. Nila passes the project directory and launch arguments without forwarding your chat. Signing out of Nila does not terminate the separate terminal. The web app has no agent launcher or project file browser.

## Kali tools on this PC

Nila Desktop builds a searchable guide in the background after you sign in. Open **Kali tools** in the sidebar, press **Ctrl+Shift+K** or type `/tools`. Search by name, package or purpose. The filters show all known Kali entries, installed tools, entries missing from dpkg, or every installed package. Choose **Ask Nila in chat** to prepare a question. Press Enter to send it.

Try these in a desktop chat with **Web** off.

- “Wireshark pathi sollu” gives the purpose and installation status in Tanglish.
- “Wireshark vs tcpdump” compares two tools.
- “What version is installed?” follows up on the previous tool.
- `/tool file` looks up a name that also has an everyday meaning. `/tool` requests use local records even if Web was selected.

The guide reads the Kali menu, dpkg status, installed package file lists and available local Kali APT metadata. Package names appear first. Additional command names become searchable as background indexing finishes. Nila checks for changes to package records every minute. Use **Refresh** to rescan immediately.

An installed badge describes a package in dpkg. Multiple menu entries can share one package. A manually copied binary, a private environment or a tool installed outside dpkg can be missing. Menu entries and package versions do not establish whether a program works. The guide never launches the listed tools, scans network devices or installs anything.

After sign-in, basic descriptions and package versions work without Ollama. Some common tools include short English and Tanglish notes. Select a local Ollama model for more detail in your preferred language. Only the matching records for up to two tools are added to the model request alongside your usual chat context. The full index stays in memory on this PC. Ordinary chats sync as usual, including any versions mentioned in a reply. Use **Temporary** for unsaved questions. The tool browser is a desktop feature.

## Web search and updates

A downloaded model does not automatically learn about new events. Use **Web** for current information, update a model when a new revision is available, and update Ollama to get changes to the software that runs your models.

### Search the web for one question

**One-time setup.** For the installed Kali package, run this command as your usual desktop user, without `sudo`.

```bash
bash /usr/share/nila-desktop/enable-web.sh
```

If you run Nila from source, use `bash enable-web.sh` in the repository folder instead. The script installs the optional `ddgs` search library in a private Python environment. If Python reports that `venv` is missing, run `sudo apt install python3-venv` and retry the setup.

1. Restart Nila Desktop or the portable [Nila Web launcher](WEB.md), whichever you use. If you run the browser version directly from source, start it with `~/.local/share/nila/web-venv/bin/python web_server.py` so it can load the search library.
2. Connect to the internet, open a chat and click **Web** next to the message box. Try “What changed in the latest Kali Linux release? Include the release date and official source.”
3. Open the source links below the answer and check each page’s publication date. Nila uses search result snippets, which may be incomplete or outdated. **Web turns off after each message.** Click it again for another search.

You can also ask about recent cybersecurity news, new technology, software versions, local weather or current events. A search supplies context for that reply without retraining the model.

**Privacy.** Search providers receive the question you type when **Web** is on. Nila keeps attachment contents out of the search query. Leave out passwords, private logs and personal details, even in a temporary chat.

### Update a local model

Run `ollama ls` to see installed model names and tags. To update the suggested chat model, run the following command with Ollama running and internet access available.

```bash
ollama pull qwen3:1.7b
```

For photo and screenshot analysis, use `ollama pull qwen3-vl:2b`. [Pulling the same tag](https://docs.ollama.com/api/pull) downloads any missing files for that revision. To switch to a new tag, pull it by name. In **Models & tools**, click **Refresh** on desktop or **Refresh models** in the browser, then select the model.

### Update Ollama on Kali Linux

Check the installed version with `ollama --version`. If you used the [official Linux installer](https://docs.ollama.com/linux#updating), review the [install script](https://ollama.com/install.sh) before running it again. It can request administrator privileges.

```bash
curl -fsSL https://ollama.com/install.sh | sh
ollama --version
```

If you installed Ollama through a package manager, use that package manager to update it. Updating Ollama leaves the Nila application and downloaded model versions unchanged.

### Offline use and future ideas

Downloaded models can answer offline while your Nila session is valid and **Web** is off. Sign-in, token renewal, Firebase backup, web searches and downloads require internet access. If the session expires while offline, reconnect to sign in again.

Nila currently leaves searches and updates under your control. The following ideas are **not implemented**.

- Daily update checks and notifications for new models and software releases.
- Optional automatic web searches for time-sensitive questions.
- A cybersecurity news feed with links to original sources.
- Automatic fallback to local answers when a search loses connectivity.

## Privacy and storage

**Public source, single-owner access.** Google sign-in uses a random, short-lived localhost callback and in-memory credentials. Nila verifies the signed Firebase ID token, provider, issuer, project and email verification status. The deployed Realtime Database rules check the owner’s email and matching user ID. Before unlocking local tools, the app checks permission to read an empty child of that protected account. If Firebase denies access or cannot be reached, sign-in fails. The email shown in Settings comes from the signed-in session.

The existing installation uses the published rules and needs no changes. For maintenance, [database.rules.example.json](database.rules.example.json) is a template. Copy it to the ignored `database.rules.json` and replace `__OWNER_EMAIL__` privately before deploying rules. Keep that file, personalized installers and credentials out of Git. Never publish the placeholder as your live rules. The Firebase web configuration identifies the app and carries no admin privileges.

You need internet at sign-in, for token renewal and for backup. Model requests go to 127.0.0.1:11434. Nila rejects models marked as remote or cloud. Avoid exposing Ollama or ComfyUI to a network. They operate independently of the Nila account lock. Do not share your Linux login.

Text, attachment names, answers, canvas notes and preferences sync in an encrypted snapshot. A local encrypted copy lives in **~/.local/share/nila/**. The encryption key is stored in the owner's private Firebase path and held in memory during a session. This is not end-to-end encryption against Firebase administrators. Never delete the key to reset the app. It also protects saved images.

Original documents and input photos are held in memory for the session. Generated images are stored locally, encrypted, outside the synced text snapshot. AI replies may restate file contents and will be backed up unless you use Temporary mode. External services such as a search provider, a browser, Ollama or ComfyUI may keep their own history. Exports and clipboard copies are ordinary unencrypted data.

Use **Temporary** for an unsaved chat without memory. Wait for **Synced** before closing if you want the newest cloud backup immediately. Pending changes are saved locally and retried on the next sign-in. A conflicting update prompts you for a choice and preserves an encrypted recovery copy. This is a single-laptop app, with a 7 MB compressed encrypted backup limit. For long histories export and prune older conversations.

## Checks and development

```bash
python3 -m unittest discover -s tests -v
node tests/web_ui.cjs
```

Tests use temporary local profiles, harmless installer fixtures and simulated Ollama, ComfyUI and Firebase responses. They do not sign in or download models. The desktop application requires no public hosting.

To remove the installed launcher and program, run **sudo apt remove nila-desktop**. This leaves the encrypted user profile, Firebase data, optional tools, Ollama and downloaded models in place.
