#!/usr/bin/env python3
"""Nila Web. A loopback-only browser interface for the desktop Ollama engine."""
import argparse
import base64
import binascii
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import webbrowser
import zipfile
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import engine
from engine import Problem
import vault

PORT = 17865
HOST = "localhost:" + str(PORT)
ORIGIN = "http://" + HOST
# Optional hosted front end. Set only to a single verified HTTPS origin.
HOSTED = ""
SOURCES = {ORIGIN} | ({HOSTED} if HOSTED else set())
ASSETS = {"/":"index.html", "/index.html":"index.html","/app.css":"app.css","/app.js":"app.js",
          "/scenery.js":"scenery.js", "/vault.js":"vault.js", "/icon.svg":"icon.svg", "/favicon.ico":"icon.svg"}
MEDIA = {".html":"text/html", ".css":"text/css", ".js":"text/javascript",".svg":"image/svg+xml"}
POLICY = ("default-src 'none'; base-uri 'none'; frame-ancestors 'none'; object-src 'none'; form-action 'none'; "
          "script-src 'self' https://www.gstatic.com https://apis.google.com https://www.googleapis.com; "
          "style-src 'self' 'unsafe-inline'; img-src 'self' data: blob: https://*.googleusercontent.com; "
          "connect-src 'self' https://*.googleapis.com https://nila-desktop.firebaseapp.com; "
          "frame-src https://nila-desktop.firebaseapp.com https://accounts.google.com; font-src 'self'")
MAX_BODY = 19 * 1024 * 1024
WORK = {}
ACCOUNTS = {}
GUARD = threading.RLock()


def asset(filename):
    if getattr(sys.modules[__name__].__loader__, "archive", None):
        with zipfile.ZipFile(sys.modules[__name__].__loader__.archive) as z:
            return z.read("web/" + filename)
    return (Path(__file__).resolve().parent / "web" / filename).read_bytes()


def owner(token):
    if not isinstance(token, str) or not 20 <= len(token) < 16384:
        raise Problem("Sign in with the Google account that owns Nila.")
    with GUARD:
        for stale in [s for s, user in ACCOUNTS.items() if user.expiry <= time.time()]:
            ACCOUNTS.pop(stale)
        if token in ACCOUNTS:
            return ACCOUNTS[token]
    uid, expiry, _ = vault.verified(token)
    account = vault.Vault(uid, token, "", expiry)
    # The desktop's pending encrypted file belongs exclusively to the desktop.
    # The browser only reads committed cloud versions, never writes that file.
    account.path = account.root / "web-cache.bin"
    account.sync = threading.RLock()
    with GUARD:
        while len(ACCOUNTS) >= 6:
            ACCOUNTS.pop(next(iter(ACCOUNTS)))
        return ACCOUNTS.setdefault(token, account)


def open_store(account):
    with account.sync:
        key, tag = account.remote("key")
        if not key:
            if (account.root / "history.bin").exists() or not tag:
                raise Problem("The original vault key is unavailable. Open Nila Desktop first.")
            key = vault.Fernet.generate_key().decode()
            account.remote("key", key, tag)
        account.cipher = vault.Fernet(key.encode())
        cloud, account.etag = account.remote("history")
        if not account.etag:
            raise Problem("Could not confirm the Firebase version. Sign in again.")
        state = account.decode(cloud.encode()) if cloud else vault.empty()
        if state.get("version") != 1:
            raise Problem("A different version of Nila is required for this history.")
        return {"data":state, "revision":account.etag}


def check_state(state):
    if not isinstance(state,dict) or state.get("version")!=1:
        raise Problem("Unknown history format.")
    chats=state.get("chats")
    if not isinstance(chats, dict) or not isinstance(state.get("settings"),dict) or not isinstance(state.get("projects"),list):
        raise Problem("Incomplete chat history.")
    if any(not isinstance(p,str) for p in state["projects"]):
        raise Problem("Invalid project name.")
    for key,c in chats.items():
        if not re.fullmatch(r"[0-9a-f]{24}",key) or not isinstance(c,dict) or not isinstance(c.get("title"),str) or not isinstance(c.get("turns"),list) or not isinstance(c.get("time"),(int,float)):
            raise Problem("Invalid conversation.")
        for turn in c["turns"]:
            if turn.get("role") not in ("user","assistant") or not isinstance(turn.get("text"),str):
                raise Problem("Invalid message.")


def save_store(account, state, revision):
    check_state(state)
    with account.sync:
        if not account.cipher:
            open_store(account)
        if not revision or account.etag != revision:
            raise Problem("The backup changed. Download your draft before reloading.")
        blob=account.encode(state)
        account.etag,_=account.push(blob,0)
        return {"revision":account.etag}


def unpack_file(body):
    name=Path(body["name"]).name[:170]
    data=base64.b64decode(body["data"],validate=True)
    if not data or len(data)>engine.LIMIT:
        raise Problem("Choose a non-empty file up to 12 MB.")
    suffix=Path(name).suffix.lower()
    if not re.fullmatch(r"\.[a-z0-9]{1,12}",suffix):
        suffix=".txt"
    with tempfile.TemporaryDirectory(prefix="nila-web-") as tmp:
        location=Path(tmp)/("attachment"+suffix)
        location.write_bytes(data)
        doc=engine.document(location)
        doc["name"]=name
        return doc


def dictate(body):
    raw=base64.b64decode(body["data"],validate=True)
    if len(raw)>engine.LIMIT or not shutil.which("ffmpeg"):
        raise Problem("Local dictation requires FFmpeg and a recording under 12 MB.")
    with tempfile.TemporaryDirectory(prefix="nila-mic-") as tmp:
        wav=str(Path(tmp)/"voice.wav")
        job=subprocess.run(["ffmpeg","-v","error","-protocol_whitelist","pipe","-i","pipe:0","-t","90",
                            "-vn","-ac","1","-ar","16000","-f","wav",wav],input=raw,timeout=35,capture_output=True)
        if job.returncode:
            raise Problem("Recording could not be converted. Try again.")
        return {"text": engine.transcribe(wav, body.get("lang","Auto"))}


def current_models():
    try:
        models=engine.available()
        online=True
    except (Problem, ValueError, OSError):
        models=[]
        online=False
    return {"models": models, "online": online, "installed": bool(shutil.which("ollama")),
            "dictation":bool(shutil.which("ffmpeg") and shutil.which("whisper-cli") and (engine.HOME/"ggml-base.bin").is_file())}


def inference(account, path, obj, emit, stop):
    if path=="/api/pull":
        engine.pull(obj["model"],emit,stop)
        return current_models()
    turns=obj["turns"]
    if not isinstance(turns,list) or not turns or turns[-1].get("role")!="user":
        raise Problem("Enter a message.")
    if any(not isinstance(m.get("text"),str) or m.get("role") not in ("assistant","user") for m in turns):
        raise Problem("Invalid chat message.")
    question=turns[-1]["text"]
    if not 0<len(question.strip())<=8000:
        raise Problem("Use 1 to 8,000 characters.")
    if path=="/api/image":
        output=engine.create_image(question,emit,stop)
        if not output.get("image"):
            return {}
        raw=output["image"]
        if obj.get("temporary"):
            return {"image":base64.b64encode(raw).decode()}
        if not account.cipher:
            open_store(account)
        return {"picture":account.asset(raw)}
    files=obj.get("files",[])
    if not isinstance(files,list) or len(files)>4:
        raise Problem("Up to four files per message.")
    prefs=obj.get("prefs",{})
    if obj.get("temporary"):
        prefs["memory"]=""
    local=engine.quick_definition(question, turns[:-1], files, prefs)
    if local and not stop.is_set():
        emit(local)
        return {"source":"Tanglish guide"}
    return engine.chat(obj["model"], turns[-21:], files, prefs, emit, stop)


class Handler(BaseHTTPRequestHandler):
    server_version="NilaWeb"
    sys_version=""
    def log_message(self,*args):
        pass

    def setup(self):
        super().setup()
        self.connection.settimeout(40)

    def allowed(self, require_origin=False):
        host=self.headers.get("Host")
        origin=self.headers.get("Origin")
        return host==HOST and (origin in SOURCES if origin or require_origin else True)

    def headers_for(self,status=200,mime="application/json; charset=utf-8",length=None):
        self.send_response(status)
        self.send_header("Content-Type", mime)
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Cache-Control","no-store")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Frame-Options","DENY")
        self.send_header("Content-Security-Policy", POLICY)
        self.send_header("Permissions-Policy","camera=(), geolocation=(), microphone=(self)")
        if length is not None:
            self.send_header("Content-Length",str(length))
        if self.allowed(True) and self.headers.get("Origin")==HOSTED:
            self.send_header("Access-Control-Allow-Origin",HOSTED)
            self.send_header("Vary","Origin")
            self.send_header("Access-Control-Allow-Methods","POST, GET, OPTIONS")
            self.send_header("Access-Control-Allow-Headers","Content-Type, Authorization, X-Nila-Web")
            self.send_header("Access-Control-Allow-Private-Network","true")
        self.end_headers()

    def reply(self,obj,status=200):
        data=json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode()
        self.headers_for(status,length=len(data))
        self.wfile.write(data)

    def do_OPTIONS(self):
        if not self.allowed(True) or not self.path.startswith("/api/"):
            return self.reply({"error":"Unknown origin."},403)
        self.headers_for(204,length=0)

    def do_GET(self):
        if not self.allowed():
            return self.reply({"error":"Open Nila through localhost."},403)
        path=urllib.parse.urlsplit(self.path).path
        if path=="/api/config":
            return self.reply({"config":vault.CONFIG,"app":"Nila Web","version":1})
        if path not in ASSETS:
            return self.reply({"error":"Not found."},404)
        name=ASSETS[path]
        data=asset(name)
        self.headers_for(200,MEDIA[Path(name).suffix]+"; charset=utf-8",len(data))
        self.wfile.write(data)

    def do_POST(self):
        if (not self.allowed(True) or self.headers.get("X-Nila-Web")!="1"
            or self.headers.get_content_type()!="application/json" or self.headers.get("Transfer-Encoding")):
            return self.reply({"error":"Invalid request origin."},403)
        auth=self.headers.get("Authorization","")
        if not auth.startswith("Bearer "):
            return self.reply({"error":"Google sign-in required."},401)
        try:
            user=owner(auth[7:])
        except Problem as ex:
            return self.reply({"error":str(ex)},403)
        try:
            size=int(self.headers.get("Content-Length",0))
            if not 0<size<=MAX_BODY:
                return self.reply({"error":"This request is too large. Use fewer files."},413)
            obj=json.loads(self.rfile.read(size))
            if not isinstance(obj,dict):
                raise ValueError()
            path=self.path
            if path=="/api/load":
                return self.reply(open_store(user))
            if path=="/api/save":
                return self.reply(save_store(user,obj["data"],obj["revision"]))
            if path=="/api/logout":
                with GUARD:
                    ACCOUNTS.pop(auth[7:],None)
                return self.reply({"ok":True})
            if path=="/api/models":
                return self.reply(current_models())
            if path=="/api/file":
                return self.reply(unpack_file(obj))
            if path=="/api/dictate":
                return self.reply(dictate(obj))
            if path=="/api/picture":
                if not user.cipher:
                    open_store(user)
                pic=user.read_asset(obj["id"])
                return self.reply({"image":base64.b64encode(pic).decode() if pic else None})
            if path=="/api/stop":
                with GUARD:
                    event=WORK.get((user.uid,obj["id"]))
                    if event:
                        event.set()
                return self.reply({"ok":True})
            if path in ("/api/chat","/api/image","/api/pull"):
                return self.stream(user,path,obj)
            return self.reply({"error":"Not found."},404)
        except Problem as ex:
            return self.reply({"error":str(ex)},409 if "changed" in str(ex) else 400)
        except (BrokenPipeError,ConnectionResetError):
            return
        except (KeyError, ValueError, TypeError, AttributeError, IndexError, binascii.Error, zipfile.BadZipFile):
            return self.reply({"error":"Check your file or message and try again."},400)
        except Exception:
            return self.reply({"error":"Could not complete this operation. Check the local service or Firebase connection."},500)

    def stream(self,user,path,obj):
        ident=obj.get("id","")
        if not re.fullmatch(r"[0-9a-f-]{18,48}",ident):
            raise Problem("Invalid job ID.")
        key=(user.uid,ident)
        with GUARD:
            if key in WORK or len(WORK)>=3:
                return self.reply({"error":"Wait for the last job to finish."},429)
            stop=threading.Event()
            WORK[key]=stop
        def write(item):
            self.wfile.write(json.dumps(item,ensure_ascii=False).encode()+b"\n")
            self.wfile.flush()
        try:
            self.headers_for(200,"application/x-ndjson")
            try:
                done=inference(user,path,obj,lambda t:write({"text":t}),stop)
                write({"done":True,"stopped":stop.is_set(),"result":done or {}})
            except Problem as ex:
                write({"error":str(ex)})
            except (BrokenPipeError, ConnectionResetError):
                stop.set()
            except Exception:
                write({"error":"The local model stopped responding. Check available memory and try again."})
        except OSError:
            stop.set()
        finally:
            with GUARD:
                WORK.pop(key,None)


def install_launcher():
    if not zipfile.is_zipfile(sys.argv[0]):
        raise SystemExit("Use the packaged Nila-Web.pyz with --install.")
    import vault
    target=engine.HOME/"Nila-Web.pyz"
    if target.exists() and target.read_bytes()!=Path(sys.argv[0]).read_bytes():
        raise SystemExit("A different Nila Web version is installed. Back it up before replacing it.")
    vault.safe_write(target,Path(sys.argv[0]).read_bytes())
    logo=engine.HOME/"web-icon.svg"
    vault.safe_write(logo,asset("icon.svg"))
    file=Path.home()/".local/share/applications/nila-web.desktop"
    command=f'/usr/bin/python3 "{target}"'
    content=("[Desktop Entry]\nType=Application\nName=Nila Web\nComment=Open Nila in the browser\n"
             f"Exec={command}\nIcon={logo}\nTerminal=true\nCategories=Utility;\n")
    if file.exists() and file.read_text()!=content:
        raise SystemExit("An unrelated Nila Web launcher already exists.")
    vault.safe_write(file,content.encode())
    print("Installed a personal Nila Web menu shortcut.")


def trusted_site(value):
    if not re.fullmatch(r"https://[a-z][a-z0-9-]{0,62}\.onrender\.com",value):
        raise argparse.ArgumentTypeError("Use the exact Nila HTTPS origin on Render, without a path.")
    return value


def main():
    global HOSTED
    os.umask(0o077)
    parser=argparse.ArgumentParser(description="Nila Web for Kali Linux")
    parser.add_argument("--no-browser",action="store_true")
    parser.add_argument("--site",type=trusted_site,help="Optional single trusted Nila Render origin for this session")
    parser.add_argument("--check",action="store_true",help="Check files and Ollama without starting the website")
    parser.add_argument("--install",action="store_true",help="Add Nila Web to the application menu for your own login")
    args=parser.parse_args()
    if args.site:
        if HOSTED:
            SOURCES.discard(HOSTED)
        HOSTED=args.site
        SOURCES.add(HOSTED)
    if args.check:
        for file in set(ASSETS.values()):
            if not asset(file):
                raise SystemExit("Missing "+file)
        print("Nila Web files OK.")
        print("Ollama installed." if shutil.which("ollama") else "Install Ollama before chatting.")
        return
    if args.install:
        install_launcher()

    try:
        server=ThreadingHTTPServer(("127.0.0.1",PORT),Handler)
    except OSError as e:
        import errno
        if e.errno==errno.EADDRINUSE:
            try:
                obj=engine.read_json(ORIGIN+"/api/config",timeout=2)
            except Exception:
                obj={}
            if obj.get("config")==vault.CONFIG and obj.get("app")=="Nila Web":
                print("Nila Web is already running at "+ORIGIN)
                if not args.no_browser:
                    webbrowser.open(HOSTED or ORIGIN)
                return
        raise SystemExit("Can't bind localhost port 17865. Run Nila Web from your normal Kali session and check that the port is available.") from None
    print("Nila Web  "+ORIGIN+"   |   Stop with Ctrl+C",flush=True)
    with server:
        if not args.no_browser:
            threading.Timer(.3,webbrowser.open,args=(HOSTED or ORIGIN,)).start()
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            pass


if __name__=="__main__":
    main()
