"""Firebase Google sign-in, session verification and encrypted single-owner sync."""
import hashlib
import json
import os
import re
import secrets
import threading
import time
import urllib.parse
import webbrowser
import zlib
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import requests
from google.auth.transport.requests import Request
from google.oauth2 import id_token
from cryptography.fernet import Fernet, InvalidToken
from engine import HOME, Problem

# Firebase Web SDK identifiers are public client config. No privileged keys here.
CONFIG = {"apiKey":"AIzaSyD9J3vzhXQAwEfFH7lqfS4UKFYYrdKbxIM",
          "projectId":"nila-desktop","authDomain":"nila-desktop.firebaseapp.com",
          "appId":"1:438627551335:web:b8e8c3547b4fc4dc592cc2"}
DB = "https://nila-desktop-default-rtdb.asia-southeast1.firebasedatabase.app"


def check(claims, uid=None):
    sub = claims.get("sub", "")
    if not (claims.get("iss") == "https://securetoken.google.com/" + CONFIG["projectId"]
            and claims.get("aud") == CONFIG["projectId"]
            and isinstance(claims.get("email"), str) and "@" in claims["email"]
            and claims.get("email_verified") is True
            and claims.get("firebase", {}).get("sign_in_provider") == "google.com"
            and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", sub)
            and (uid is None or sub == uid)
            and time.time() < claims.get("exp", 0)
            and 0 < claims.get("auth_time", 0) <= time.time() + 45):
        raise Problem("Only the verified Google owner can unlock this app.")
    return sub


def verified(token, uid=None):
    try:
        claims = id_token.verify_firebase_token(token, Request(), audience=CONFIG["projectId"])
        subject = check(claims, uid)
        # A verified Google account is necessary but insufficient. The published
        # database rules check the private owner address and the matching UID.
        # Probe an empty child of the protected vault, never the key or chats.
        # Authorize before any desktop session or browser API can be used.
        Vault(subject, token, "", claims["exp"]).remote("access")
        return subject, claims["exp"], claims["email"]
    except Problem:
        raise
    except Exception:
        raise Problem("Could not verify Firebase sign-in. Check your clock and internet, then retry.") from None


def sign_in(emit, stop):
    path = "/login/" + secrets.token_urlsafe(32)
    nonce = secrets.token_urlsafe(24)
    page = (Path(__file__).parent / "ui/login.html").read_text().replace("FIREBASE_CONFIG", json.dumps(CONFIG)).replace("NONCE_VALUE", nonce).encode()
    result = []
    class Callback(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass
        def setup(self):
            super().setup()
            self.connection.settimeout(3)
        def valid(self):
            return self.path == path and self.headers.get("Host") == host and not stop.is_set()
        def answer(self, code, body=b""):
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("X-Frame-Options", "DENY")
            self.send_header("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; style-src 'unsafe-inline'; script-src 'nonce-" + nonce + "' https://www.gstatic.com https://apis.google.com https://www.googleapis.com; frame-src https://nila-desktop.firebaseapp.com https://accounts.google.com; connect-src 'self' https://*.googleapis.com https://nila-desktop.firebaseapp.com; img-src data: https://*.googleusercontent.com")
            self.end_headers()
            self.wfile.write(body)
        def do_GET(self):
            if self.valid():
                self.answer(200, page)
            else:
                self.answer(404)
        def do_POST(self):
            if (not self.valid() or self.headers.get("Origin") != origin
                    or self.headers.get("X-Nila") != "desktop"
                    or self.headers.get_content_type() != "application/json"):
                self.answer(403)
                return
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 1 <= size <= 24576:
                    raise ValueError()
                data = json.loads(self.rfile.read(size))
                token, refresh = data["token"], data["refresh"]
                if not isinstance(token, str) or not isinstance(refresh, str) or not refresh:
                    raise ValueError()
                uid, expiry, email = verified(token)
                if stop.is_set():
                    raise ValueError()
                result.append((uid, token, refresh, expiry, email))
                self.answer(200)
            except (ValueError, KeyError, TypeError, Problem) as e:
                if isinstance(e, Problem):
                    emit(str(e))
                self.answer(403)
    try:
        server = HTTPServer(("127.0.0.1", 0), Callback)
    except OSError:
        raise Problem("This environment blocks local connections. Run Nila from your normal Kali desktop.") from None
    with server:
        server.timeout = 0.35
        host = "localhost:" + str(server.server_port)
        origin = "http://" + host
        emit(origin + path)
        threading.Thread(target=webbrowser.open, args=(origin + path,), daemon=True).start()
        until = time.monotonic() + 240
        while not result and not stop.is_set() and time.monotonic() < until:
            server.handle_request()
    if stop.is_set():
        return
    if not result:
        raise Problem("Sign-in timed out. Please try again.")
    emit("Opening your private workspace…")
    account = Vault(*result[0])
    return account, account.load()


def safe_write(path, data):
    path.parent.mkdir(exist_ok=True, parents=True, mode=0o700)
    tmp = path.with_name("." + secrets.token_hex(10) + ".tmp")
    try:
        with open(tmp, "xb") as out:
            os.fchmod(out.fileno(), 0o600)
            out.write(data)
            out.flush()
            os.fsync(out.fileno())
        os.replace(tmp, path)
    finally:
        tmp.unlink(missing_ok=True)


def empty():
    return {"chats":{}, "projects":[], "settings":{"language":"Auto","style":"General","memory":"","model":"","think":False}, "version":1}


class Vault:
    def __init__(self, uid, token, refresh, expiry, email=""):
        self.email = email
        self.uid, self.token, self.refresh, self.expiry = uid, token, refresh, expiry
        self.root = HOME / uid
        self.path = self.root / "history.bin"
        self.lock = threading.Lock()
        self.etag = None
        self.pending = False
        self.cipher = None
        self.revision = 0

    def renew(self):
        with self.lock:
            try:
                raw = requests.post("https://securetoken.googleapis.com/v1/token",
                        params={"key":CONFIG["apiKey"]},
                        data={"grant_type":"refresh_token","refresh_token":self.refresh},
                        timeout=12, allow_redirects=False)
                raw.raise_for_status()
                data = raw.json()
                _, expiry, _ = verified(data["id_token"], self.uid)
                self.token, self.refresh, self.expiry = data["id_token"], data["refresh_token"], expiry
            except Exception:
                raise Problem("Session refresh failed. Reconnect and sign in again.") from None

    def remote(self, name, value=None, match=None):
        if time.time() >= self.expiry:
            raise Problem("Session expired. Sign in again.")
        headers = {"X-Firebase-ETag":"true"} if value is None else {"If-Match": match}
        try:
            response = requests.request("GET" if value is None else "PUT",
                  DB + "/vault/" + self.uid + "/" + name + ".json",
                  params={"auth":self.token}, json=value, headers=headers, timeout=15,
                  allow_redirects=False)
        except requests.RequestException:
            raise Problem("Firebase unreachable. Check your internet connection.") from None
        if response.status_code == 412:
            raise Problem("The backup changed on another device. Reopen Nila to resolve the conflict.")
        if response.status_code in (401,403):
            raise Problem("Firebase denied access. Sign in with the verified owner account.")
        if response.status_code != 200:
            raise Problem("Firebase did not confirm the operation. Try again.")
        return response.json(), response.headers.get("ETag")

    def encode(self, data):
        return self.cipher.encrypt(zlib.compress(json.dumps(data, ensure_ascii=False, separators=(",",":")).encode()))

    def decode(self, data):
        try:
            return json.loads(zlib.decompress(self.cipher.decrypt(data)))
        except (InvalidToken, ValueError, zlib.error):
            raise Problem("The encrypted history could not be opened. The original file is unchanged.") from None

    def load(self):
        key, tag = self.remote("key")
        if not key:
            if self.path.exists():
                raise Problem("The original key is missing. Your local history has been preserved.")
            if not tag:
                raise Problem("Missing database version. Please reconnect.")
            key = Fernet.generate_key().decode()
            self.remote("key", key, tag)
        self.cipher = Fernet(key.encode())
        cloud, self.etag = self.remote("history")
        if not self.etag:
            raise Problem("No history version received from Firebase.")
        local = self.decode(self.path.read_bytes()) if self.path.exists() else None
        state = self.decode(cloud.encode()) if cloud else empty()
        if local and local.get("pending"):
            localdata = local["data"]
            if local["base"] == self.etag:
                state, self.pending = localdata, True
            elif localdata != state:
                # Preserve both versions and refuse to silently overwrite a newer backup.
                return {"conflict":(state, localdata)}
        self.save(state, self.pending)
        return state

    def save(self, state, pending=True):
        self.pending = pending
        self.revision += 1
        safe_write(self.path, self.encode({"base":self.etag, "pending":pending, "data":state}))

    def push(self, blob, version):
        if len(blob) > 7_000_000:
            raise Problem("The backup exceeds 7 MB compressed. Export and trim older chats.")
        with self.lock:
            _, newtag = self.remote("history", blob.decode(), self.etag)
            if not newtag:
                remote, newtag = self.remote("history")
                if remote != blob.decode() or not newtag:
                    raise Problem("Could not verify the cloud backup. Retry after reconnecting.")
            return newtag, version

    def asset(self, data):
        digest = hashlib.sha256(data).hexdigest()
        safe_write(self.root / (digest + ".bin"), self.cipher.encrypt(data))
        return digest

    def read_asset(self, digest):
        if not re.fullmatch(r"[a-f0-9]{64}", digest):
            return None
        path = self.root / (digest + ".bin")
        if not path.exists():
            return None
        try:
            return self.cipher.decrypt(path.read_bytes())
        except InvalidToken:
            return None
