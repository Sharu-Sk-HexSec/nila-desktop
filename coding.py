"""Local coding projects and interactive Ollama integrations for Nila Desktop.

The isolated terminal entry point relies only on the standard library.
"""
from dataclasses import dataclass
import os
from pathlib import Path
import re
import shlex
import shutil
import stat
import subprocess
import sys


@dataclass(frozen=True)
class Agent:
    title: str
    docs: str
    setup_prompt: bool = False


AGENTS = {
    "claude": Agent("Claude Code", "claude-code", True),
    "codex": Agent("Codex", "codex"),
    "opencode": Agent("OpenCode", "opencode", True),
    "droid": Agent("Droid", "droid"),
}
MODEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]*(?:/[A-Za-z0-9][A-Za-z0-9_.-]*){0,3}(?::[A-Za-z0-9][A-Za-z0-9_.-]*)?")
SKIP = {"node_modules", "venv", "__pycache__", "target", "vendor", "dist", "build"}
PRIVATE = {"credentials.json", "secrets.json", "secrets.toml", "id_rsa", "id_ed25519",
           "id_ecdsa", "id_dsa", "service-account.json", "database.rules.private.json"}
SECRET_SUFFIX = {".pem", ".key", ".pfx", ".p12", ".jks", ".kdbx", ".env"}
MAX_FILES = 4


class Issue(Exception):
    pass


def valid_model(name):
    return (isinstance(name, str) and 0 < len(name) <= 180 and
            "cloud" not in name.casefold() and bool(MODEL.fullmatch(name)))


def check_model(name):
    import engine
    if not valid_model(name):
        raise Issue("Choose a local Ollama model.")
    info = engine.read_json(engine.OLLAMA + "/api/show", {"model":name}, timeout=6)
    if info.get("remote_host") or info.get("remote_model"):
        raise Issue("Choose a model installed on this PC.")
    return "tools" in (info.get("capabilities") or [])


def local_models():
    import engine
    return [m for m in engine.available() if valid_model(m)]


def project(folder):
    if not folder or not Path(folder).is_absolute() or not str(folder).isprintable():
        raise Issue("Choose a project folder.")
    try:
        root = Path(folder).resolve(strict=True)
        if root.is_dir() and os.access(root, os.R_OK | os.X_OK) and str(root).isprintable():
            return root
    except (OSError, RuntimeError):
        pass
    raise Issue("This folder is unavailable. Choose another project.")


def new_project(parent, name):
    name = name.strip()
    if not name or name.startswith(".") or "/" in name or not name.isprintable():
        raise Issue("Enter a single folder name without slashes or a leading dot.")
    target = project(parent) / name
    try:
        target.mkdir(mode=0o700)
    except FileExistsError:
        raise Issue("That name already exists. Open it or choose a different name.") from None
    except OSError:
        raise Issue("Cannot create this folder. Check its name and parent folder.") from None
    return target


def visible(name):
    return (name.isprintable() and not name.startswith(".") and name not in SKIP and
            name.casefold() not in PRIVATE and Path(name).suffix.casefold() not in SECRET_SUFFIX)


def _folder_fd(root, relative):
    # Walk components without following a link that appeared after the tree was shown.
    if relative.is_absolute() or not all(visible(n) for n in relative.parts):
        raise Issue("Choose a visible file inside this project.")
    flags = os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW
    fd = os.open(root, flags)
    try:
        for name in relative.parts:
            child = os.open(name, flags, dir_fd=fd)
            os.close(fd)
            fd = child
        return fd
    except BaseException:
        os.close(fd)
        raise


def children(root, relative=Path()):
    items = []
    try:
        fd = _folder_fd(root, relative)
        try:
            with os.scandir(fd) as entries:
                for entry in entries:
                    if not visible(entry.name):
                        continue
                    folder = entry.is_dir(follow_symlinks=False)
                    if folder or entry.is_file(follow_symlinks=False):
                        items.append((folder, entry.name))
                        if len(items) > 500:
                            break
        finally:
            os.close(fd)
    except OSError:
        raise Issue("Cannot read this folder. Try refreshing the project.") from None
    return sorted(items[:500], key=lambda x:(not x[0], x[1].casefold())), len(items) > 500


def read_files(root, paths):
    """Read only user-checked files. Never pass the project path to the model."""
    if len(paths) > MAX_FILES:
        raise Issue("Select up to four files.")
    files = []
    for relative in map(Path, paths):
        if relative.is_absolute() or not visible(relative.name) or not relative.name:
            raise Issue("Select a project text file.")
        try:
            fd = _folder_fd(root, relative.parent)
            try:
                file_fd = os.open(relative.name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=fd)
            finally:
                os.close(fd)
            with os.fdopen(file_fd, "rb") as stream:
                info = os.fstat(stream.fileno())
                if not stat.S_ISREG(info.st_mode) or info.st_size > 1024 * 1024:
                    raise Issue("Choose regular text files up to 1 MB each.")
                raw = stream.read(1024 * 1024 + 1)
            text = raw.decode("utf-8-sig")
        except (OSError, UnicodeError):
            raise Issue("A selection is missing, linked or unreadable. Choose UTF-8 text files.") from None
        if "\0" in text or len(raw) > 1024 * 1024 or not text.strip():
            raise Issue("Select nonempty UTF-8 text or code files up to 1 MB each.")
        if re.search(r"-----BEGIN [A-Z0-9 ]*PRIVATE KEY-----", text):
            raise Issue("A selected file contains a private key. Uncheck it and try again.")
        files.append({"name": str(relative), "text": text[:48000], "truncated": len(text) > 48000})
    return files


def executable_path():
    # A desktop launcher often starts without the user's shell startup files.
    paths = [p for p in os.get_exec_path() if os.path.isabs(p)]
    paths += [str(Path.home() / p) for p in (".local/bin", ".opencode/bin", ".npm-global/bin", "bin")]
    paths.extend(["/usr/local/bin", "/usr/bin", "/bin"])
    return os.pathsep.join(dict.fromkeys(paths))


def installed():
    path = executable_path()
    return {name:shutil.which(name, path=path) for name in (*AGENTS, "ollama", "x-terminal-emulator")}


def command(agent, model):
    if agent not in AGENTS or not valid_model(model):
        raise Issue("Choose a supported agent and local model.")
    return ["ollama", "launch", agent, "--model", model]


def preview(agent, model):
    return shlex.join(command(agent, model))


def launch(agent, model, folder):
    command(agent, model)
    root = project(folder)
    if str(root) != str(folder):
        raise Issue("The selected project has moved. Reopen it before launching.")
    bins = installed()
    if not bins["ollama"] or not bins["x-terminal-emulator"]:
        raise Issue("Install Ollama and a terminal emulator, then refresh.")
    if not bins[agent] and not AGENTS[agent].setup_prompt:
        raise Issue("Install the selected agent first, then refresh.")
    # Use an isolated interpreter and an argv list. Never run chat text via a shell.
    runner = [bins["x-terminal-emulator"], "-e", "/usr/bin/python3", "-I",
              str(Path(__file__).resolve()), agent, model, str(root)]
    try:
        return subprocess.Popen(runner, cwd=root, start_new_session=True)
    except OSError:
        raise Issue("Could not open a terminal. Check the project folder and terminal setup.") from None


def terminal(agent, model, folder):
    args = command(agent, model)
    root = project(folder)
    if str(root) != str(folder):
        raise Issue("The project path changed. Reopen the folder.")
    env = dict(os.environ, PATH=executable_path(), OLLAMA_HOST="127.0.0.1:11434", OLLAMA_NO_CLOUD="1")
    for key in ("OPENAI_API_KEY", "OPENAI_BASE_URL", "ANTHROPIC_API_KEY",
                "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_BASE_URL", "OLLAMA_API_KEY"):
        env.pop(key, None)
    executable = shutil.which("ollama", path=env["PATH"])
    if not executable:
        raise Issue("Ollama is missing from PATH.")
    print("Nila  /  "+AGENTS[agent].title+"  /  "+str(root), flush=True)
    return subprocess.run([executable, *args[1:]], cwd=root, env=env).returncode


if __name__ == "__main__":
    try:
        code = terminal(*sys.argv[1:]) if len(sys.argv) == 4 else 2
    except (OSError, Issue) as error:
        print(error)
        code = 1
    if code and sys.stdin.isatty():
        try:
            input("Agent stopped. Check the setup messages above. Press Enter to close.")
        except EOFError:
            pass
    raise SystemExit(code)
