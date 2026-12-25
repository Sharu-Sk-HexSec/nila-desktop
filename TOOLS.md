## Install All

Enter **/setup** in a desktop chat or select **Coding agents → Install All**. Review the checklist for Ollama, Qwen 3.5 4B, Claude Code, Codex CLI, OpenCode and Droid. Already installed tools are skipped. The local model alone needs about 4 GB of downloads. Check the official sources with the globe buttons.

Click **Install All** to start, or uncheck items and click **Install selected**. Keep the terminal open and review any system prompts there. You can choose **Run in background**, return with **/setup**, stop after the current step or retry failed items. Installed tools remain on your computer. Setup does not include paid model access.

## Coding agents

Open **Coding agents** or press **Ctrl+Shift+A**. Open an existing project or create one with **New**. Choose **Models & setup** to install or start Ollama. Select a local model. A model with tool support such as **qwen3.5:4b** is needed for an agent.

- **Ask Nila** answers in a temporary panel without running code. Check up to four text files, or paste a terminal error. Review files for secrets first. Only excerpts are sent to the local model. Close the panel to discard the conversation.
- **Agent terminal** opens Claude Code, Codex, OpenCode or Droid. Use **Install All** or the **Setup guide** for a missing CLI, then **Refresh**. Click **Review launch**, check the folder and command, then **Open terminal**. Enter the task there.

The agent can access files beyond your selection and project, run commands, use online services and retain its own records. Review its prompts and close the terminal separately when you finish. Nila sign-out leaves that terminal open.

## Kali tools

Open **Kali tools** or press **Ctrl+Shift+K** to browse this computer’s package records. Search by tool name or purpose. Choose **Ask Nila in chat** and press Enter, or ask “Wireshark pathi sollu” in Chat. Use **/tool file** for an ambiguous name. Use **Refresh** after a package change.

Basic details work after sign-in even if Ollama is off. Only package records are read. A manually installed tool may be missing. A local model can explain a tool in more detail. Use **Temporary** to keep questions and versions out of synced chat history.

## Chat and photo analysis

In **Models & tools**, use **Install Ollama** if needed. The official installer uses the terminal and may need sudo. After setup, click **Refresh**. Use **Start Ollama** if the service is stopped. Download **qwen3:1.7b** for chat or **qwen3-vl:2b** to ask about images. Pick the model in the list. The first response may take a minute.

## Create an image on Kali

This optional tool uses **ComfyUI**, separate from Ollama. It needs additional downloads, memory and disk space. On 8 GB RAM with integrated graphics, it may be very slow or run out of memory. Close other heavy apps before trying.

1. Follow the [official Linux installation guide](https://docs.comfy.org/installation/manual_install) in a separate environment. CPU mode works without a supported GPU.
2. Choose a trusted Stable Diffusion 1.5 checkpoint in safetensors format that you have permission to use. Place it under **ComfyUI/models/checkpoints** with **sd15** or **v1-5** in the filename. Nila uses the first matching checkpoint.
3. In the ComfyUI folder, with its environment active, run **python3 main.py --cpu --listen 127.0.0.1 --port 8188**. Keep this terminal open.
4. Select **Create image** in Nila. Describe the scene in English, then save the PNG. The built-in workflow is 512×512. ComfyUI may keep its own queue, history or temporary files, even for temporary chats. Stopping the app's wait does not cancel an already queued job.

## Voice

Read aloud uses eSpeak. For local dictation, install [whisper.cpp](https://github.com/ggml-org/whisper.cpp) following its build guide. Put **whisper-cli** on PATH. From the whisper.cpp directory run **bash models/download-ggml-model.sh base**. Copy **models/ggml-base.bin** into **~/.local/share/nila/**. Make sure PipeWire's **pw-record** is available. Click the mic, speak, then click it again to see the transcript before sending. Recordings stop after 90 seconds. Tamil and mixed-language accuracy depend on the model.

## Web and files

Web is opt-in for each message. It sends your typed search question to external providers via the optional ddgs library. It uses result snippets and shows source links. Install the extra with **bash enable-web.sh** from the extracted source folder or run **bash /usr/share/nila-desktop/enable-web.sh** for the installed package. Relaunch Nila. The search providers can see what you type in Web mode.

Use the paperclip or drag in up to four files (12 MB each). Nila samples relevant excerpts from the first 48,000 characters and up to the first 45 PDF pages. Scanned pages need photo analysis. Files can be referenced again in the current session. Reattach after sign-out. Avoid personal data in filenames, as these sync with chat messages. For a new topic, start a new chat.
