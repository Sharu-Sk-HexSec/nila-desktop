"""Nila's opt-in Linux setup. The terminal runs a fixed list of vendor installers."""
from dataclasses import dataclass
import fcntl
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import sys
import tempfile
import time
from threading import Thread

if __name__ == "__main__":
    # python -I ignores the working directory and Python environment variables.
    sys.path.insert(0, str(Path(__file__).resolve().parent))

import coding
import engine


@dataclass(frozen=True)
class Item:
    title: str
    source: str
    shell: str = ""
    args: tuple = ()


ITEMS = {
    "ollama": Item("Ollama", "https://ollama.com/install.sh", "/bin/sh"),
    "model": Item("Qwen 3.5 · 4B", "https://ollama.com/library/"+engine.CODER),
    "claude": Item("Claude Code", "https://claude.ai/install.sh", "/bin/bash"),
    "codex": Item("Codex CLI", "https://chatgpt.com/codex/install.sh", "/bin/sh"),
    "opencode": Item("OpenCode", "https://opencode.ai/v2/install", "/bin/bash", ("--no-modify-path",)),
    "droid": Item("Droid", "https://app.factory.ai/cli", "/bin/sh"),
}
STATES = {"waiting", "running", "installed", "skipped", "failed", "stopped", "blocked"}


class SetupError(Exception):
    pass


def ordered(keys):
    requested = set(keys)
    if not requested or requested.difference(ITEMS):
        raise SetupError("Select at least one supported component.")
    return [key for key in ITEMS if key in requested]


def models():
    try:
        return engine.available()
    except (engine.Problem, OSError, ValueError, AttributeError, TypeError):
        return None


def inventory():
    bins = coding.installed()
    names = models()
    result = {key:bool(bins[key]) for key in ITEMS if key!="model"}
    result["model"] = None if names is None else engine.CODER in names
    return result


def environment():
    env = {k:v for k,v in os.environ.items() if k in (
        "HOME","USER","LOGNAME","LANG","LANGUAGE","SHELL","TERM","COLORTERM","TMPDIR",
        "XDG_RUNTIME_DIR","DISPLAY","WAYLAND_DISPLAY","DBUS_SESSION_BUS_ADDRESS",
        "HTTPS_PROXY","HTTP_PROXY","NO_PROXY","https_proxy","http_proxy","no_proxy"
    ) or k.startswith("LC_")}
    env.update(PATH=coding.executable_path(), OLLAMA_HOST="127.0.0.1:11434", OLLAMA_NO_CLOUD="1")
    return env


def install_program(key):
    item = ITEMS[key]
    if not item.shell:
        raise SetupError("Invalid installer selection.")
    env = environment()
    print("Downloading", item.source, flush=True)
    with tempfile.TemporaryDirectory(prefix="nila-vendor-") as tmp:
        script = Path(tmp)/"install.sh"
        fetch = ["/usr/bin/curl", "-q", "--proto", "=https", "--proto-redir", "=https",
                 "--fail", "--show-error", "--silent", "--location", "--max-redirs", "8",
                 "--connect-timeout", "20", "--max-time", "120", "--retry", "2",
                 "--max-filesize", "2097152", "--output", str(script), item.source]
        subprocess.run(fetch, cwd=tmp, env=env, check=True)
        if not 0 < script.stat().st_size <= 2097152:
            raise SetupError("The installer download was incomplete.")
        prefix = script.read_bytes()[:512].lstrip().lower()
        if not prefix.startswith(b"#") or b"<html" in prefix or b"<!doctype" in prefix:
            raise SetupError("The download was not a shell installer.")
        # Syntax-check before running. Keep stdin attached for the vendor's prompts.
        subprocess.run([item.shell, "-n", str(script)], cwd=tmp, env=env, check=True)
        subprocess.run([item.shell, str(script), *item.args], cwd=tmp, env=env, check=True)
    if not coding.installed().get(key):
        raise SetupError("The installer ended but the command was not found. Check its installation path.")


def ensure_service(binary, keep_going):
    if models() is not None:
        return True
    print("Starting the local Ollama service on 127.0.0.1…", flush=True)
    process = subprocess.Popen([binary,"serve"], cwd=Path.home(), env=environment(),
                               stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                               stderr=subprocess.DEVNULL, start_new_session=True)
    for _ in range(25):
        if not keep_going():
            return False
        time.sleep(0.6)
        if models() is not None:
            return True
        if process.poll() is not None:
            break
    raise SetupError("Ollama did not start. Start it in Models & tools and retry the model.")


def install_model(keep_going):
    binary = coding.installed()["ollama"]
    if not binary:
        return "blocked"
    if not ensure_service(binary,keep_going) or not keep_going():
        return "stopped"
    names = models()
    if names is None:
        raise SetupError("Local Ollama is unavailable.")
    if engine.CODER in names:
        return "skipped"
    print("Downloading", engine.CODER, "through local Ollama…", flush=True)
    subprocess.run([binary,"pull",engine.CODER],cwd=Path.home(),env=environment(),check=True)
    if engine.CODER not in (models() or []):
        raise SetupError("Ollama did not report the downloaded local model. Try updating Ollama.")
    return "installed"


def perform(keys,report,keep_going):
    sequence = ordered(keys)
    states = dict.fromkeys(sequence,"waiting")
    for n,key in enumerate(sequence,1):
        if not keep_going():
            break
        print(f"\n[{n}/{len(sequence)}] {ITEMS[key].title}",flush=True)
        states[key] = "running"
        report(states,False)
        try:
            if key == "model":
                result = install_model(keep_going)
            elif coding.installed()[key]:
                result = "skipped"
            else:
                install_program(key)
                result = "installed"
        except KeyboardInterrupt:
            states[key] = "stopped"
            break
        except (SetupError, OSError, subprocess.SubprocessError) as exc:
            print("Setup failed.", str(exc), flush=True)
            result = "failed"
        states[key] = result
        if result == "blocked":
            print("Install or start Ollama before downloading the model.")
        print(ITEMS[key].title, result,flush=True)
        report(states,False)
        if result == "stopped":
            break
    for key in states:
        if states[key] in ("waiting","running"):
            states[key] = "stopped"
    report(states,True)
    return states


def terminal(directory,keys):
    folder = Path(directory)
    info = folder.lstat()
    if (os.geteuid()==0 or not folder.is_absolute() or not stat.S_ISDIR(info.st_mode)
            or info.st_uid!=os.geteuid() or info.st_mode & 0o077):
        raise SetupError("Open setup as your normal desktop user.")
    with (folder/"active").open("r+") as active:
        fcntl.flock(active,fcntl.LOCK_EX|fcntl.LOCK_NB)
        def keep_going():
            return (folder/"continue").is_file()
        def report(states,done):
            if not folder.exists():
                return
            draft = folder/"progress.tmp"
            draft.write_text(json.dumps({"states":states,"done":done}))
            draft.replace(folder/"progress.json")
        print("Nila Desktop  /  Tool setup",flush=True)
        print("Only enter a password at an expected system prompt. Ctrl+C interrupts setup.")
        result = perform(keys,report,keep_going)
    ok = all(value in ("skipped","installed") for value in result.values())
    print("\nSetup complete." if ok else "\nSetup ended. Check the results in Nila and retry any missing tools.")
    if not ok and sys.stdin.isatty():
        try:
            input("Press Enter to close this terminal. ")
        except (EOFError,KeyboardInterrupt):
            pass
    return 0 if ok else 1


class Session:
    """Private per-run status. No terminal output, passwords, or project data."""
    def __init__(self,keys):
        self.keys = ordered(keys)
        emulator = coding.installed()["x-terminal-emulator"]
        if not emulator:
            raise SetupError("Install a terminal emulator and try again.")
        self.temp = tempfile.TemporaryDirectory(prefix="nila-setup-")
        self.folder = Path(self.temp.name)
        (self.folder/"active").touch(mode=0o600)
        (self.folder/"continue").touch(mode=0o600)
        self.started = time.monotonic()
        self.states = dict.fromkeys(self.keys,"waiting")
        try:
            self.process = subprocess.Popen(
                [emulator,"-e","/usr/bin/python3","-I",str(Path(__file__).resolve()),
                 str(self.folder),*self.keys],cwd=Path.home(),start_new_session=True)
            Thread(target=self.process.wait,daemon=True).start()
        except OSError:
            self.temp.cleanup()
            raise SetupError("Could not open the setup terminal.") from None

    def stop(self):
        (self.folder/"continue").unlink(missing_ok=True)

    def snapshot(self):
        try:
            data = json.loads((self.folder/"progress.json").read_text())
            states = data["states"]
            if isinstance(states,dict) and set(states)==set(self.keys) and all(v in STATES for v in states.values()):
                self.states = states
                return data.get("done") is True
        except (ValueError, KeyError, OSError, TypeError, AttributeError):
            pass
        return False

    def read(self):
        if self.snapshot():
            return True
        # Some terminal emulators hand the task to a broker and exit immediately.
        if time.monotonic()-self.started < 12 and not (self.folder/"progress.json").exists():
            return False
        with (self.folder/"active").open("r+") as active:
            try:
                fcntl.flock(active,fcntl.LOCK_EX|fcntl.LOCK_NB)
            except BlockingIOError:
                return False
        if not self.snapshot():
            for key,value in self.states.items():
                if value in ("waiting","running"):
                    self.states[key] = "stopped"
        return True

    def close(self):
        self.stop()
        self.temp.cleanup()


if __name__=="__main__":
    try:
        raise SystemExit(terminal(sys.argv[1],sys.argv[2:]))
    except (IndexError,SetupError,OSError,KeyboardInterrupt) as exc:
        print("Setup interrupted.",str(exc))
        raise SystemExit(1)
