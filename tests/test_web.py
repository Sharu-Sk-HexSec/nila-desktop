"""Tests that require no account, model, open port or network connection."""
import io
import base64
import json
import os
import shutil
import subprocess
import tempfile
import threading
import time
from pathlib import Path
from unittest import TestCase,mock
import re
import vault
import web_server as server
from cryptography.fernet import Fernet

def make_user(temp):
    u=vault.Vault("test-uid","not-a-real-token","",time.time()+900)
    u.root=Path(temp)
    u.sync=threading.RLock()
    records={}
    def fake(name,value=None,match=None):
        if value is None:
            return records.get(name),str(hash(records.get(name)))
        if str(hash(records.get(name)))!=match:
            raise vault.Problem("The backup changed.")
        records[name]=value
        return value,str(hash(value))
    u.remote=fake
    return u,records


class MockSocket:
    def __init__(self,wire):self.inp=io.BytesIO(wire);self.out=io.BytesIO()
    def settimeout(self,value):pass
    def makefile(self,*args):return self.inp
    def sendall(self,part):self.out.write(part)


def request(method,path,body=None,host=server.HOST,origin=server.ORIGIN,auth=True):
    raw=json.dumps(body or {}).encode()
    headers=[method+" "+path+" HTTP/1.1","Host: "+host,"Content-Type: application/json",
             "Content-Length: "+str(len(raw)),"X-Nila-Web: 1","Origin: "+origin]
    if auth:headers.append("Authorization: Bearer "+"A"*128)
    sock=MockSocket(("\r\n".join(headers)+"\r\n\r\n").encode()+raw)
    server.Handler(sock,("127.0.0.1",49000),None)
    head,payload=sock.out.getvalue().split(b"\r\n\r\n",1)
    return int(head.split()[1]),payload


class BrowserTests(TestCase):
    def test_files_and_page_bindings(self):
        from html.parser import HTMLParser
        ids=[]
        class Tags(HTMLParser):
            def handle_starttag(self,t,a):
                attr=dict(a)
                if "id" in attr:ids.append(attr["id"])
        Tags().feed(server.asset("index.html").decode())
        self.assertEqual(len(ids),len(set(ids)))
        js=server.asset("app.js").decode()
        self.assertFalse(set(re.findall(r"\$\('([\w-]+)'\)",js))-set(ids))
        self.assertNotRegex(js, r"[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}")
        for path in server.ASSETS:
            status,payload=request("GET",path)
            self.assertEqual(status,200,path)
            self.assertTrue(payload)
        self.assertEqual(request("GET","/../vault.py")[0],404)

    def test_optional_origin_is_explicit(self):
        import argparse
        self.assertEqual(server.SOURCES,{server.ORIGIN})
        value="https://example.onrender.com"
        self.assertEqual(server.trusted_site(value),value)
        for bad in ("*", "http://example.onrender.com", "https://non-owner.net", value+"/path",value+".example.org"):
            with self.assertRaises(argparse.ArgumentTypeError):
                server.trusted_site(bad)
        self.assertEqual(request("OPTIONS","/api/chat",origin=value)[0],403)

    def test_gate(self):
        for route in ("save","load","chat","image","stop","file","picture","models","pull"):
            self.assertEqual(request("POST","/api/"+route,auth=False)[0],401)
        self.assertEqual(request("POST","/api/models",origin="https://example.org")[0],403)
        self.assertEqual(request("GET","/",host="example.net")[0],403)
        with mock.patch("vault.verified",side_effect=vault.Problem("Denied")):
            self.assertEqual(request("POST","/api/load")[0],403)

    def test_non_owner_cannot_open_local_tools_directly(self):
        claims = {"iss":"https://securetoken.google.com/"+vault.CONFIG["projectId"],
                  "aud":vault.CONFIG["projectId"],"email":"other@example.invalid",
                  "email_verified":True,"firebase":{"sign_in_provider":"google.com"},
                  "sub":"other","exp":time.time()+300,"auth_time":time.time()-2}
        with mock.patch.object(server, "ACCOUNTS", {}), \
                mock.patch("vault.id_token.verify_firebase_token", return_value=claims), \
                mock.patch("vault.requests.request", return_value=mock.Mock(status_code=403)), \
                mock.patch("web_server.current_models") as models:
            for action in ("models", "load", "chat", "file", "image", "pull"):
                self.assertEqual(request("POST", "/api/"+action)[0], 403)
            self.assertEqual(server.ACCOUNTS, {})
            models.assert_not_called()

    def test_desktop_compatibility(self):
        with tempfile.TemporaryDirectory() as tmp:
            user,records=make_user(tmp)
            first=server.open_store(user)
            first["data"]["projects"].append("கல்வி")
            r=server.save_store(user,first["data"],first["revision"])
            self.assertNotIn("கல்வி",records["history"])
            self.assertEqual(user.decode(records["history"].encode()),first["data"])
            self.assertNotEqual(first["revision"],r["revision"])
            self.assertEqual(server.open_store(user)["data"],first["data"])
            self.assertFalse(user.path.exists())

    def test_conflicting_edit_preserves_desktop(self):
        with tempfile.TemporaryDirectory() as tmp:
            u,records=make_user(tmp)
            saved=server.open_store(u)
            original=records["history"]=u.encode({**vault.empty(),"projects":["Desktop"]}).decode()
            with self.assertRaises(vault.Problem):
                server.save_store(u,saved["data"],saved["revision"])
            self.assertEqual(records["history"],original)

    def test_web_fernet(self):
        if not shutil.which("node"): self.skipTest("Node needed for JS compatibility test")
        original={**vault.empty(),"projects":["Tamil தமிழ்","Tanglish","🚀"*6000]}
        k=Fernet.generate_key()
        data=Fernet(k).encrypt(vault.zlib.compress(json.dumps(original,ensure_ascii=False).encode()))
        code="""require('./web/vault.js');(async()=>{
          const input=JSON.parse(require('fs').readFileSync(0,'utf8'));
          const box=await NilaVault.codec(input.k);
          const state=await box.decode(input.data);
          state.projects.push('Nila Web');
          process.stdout.write(await box.encode(state));
        })().catch(e=>{console.error(e);process.exitCode=1})"""
        js=subprocess.run(["node","-e",code],input=json.dumps(dict(k=k.decode(),data=data.decode())).encode(),capture_output=True,timeout=10)
        self.assertEqual(js.returncode,0,js.stderr.decode())
        decoded=json.loads(vault.zlib.decompress(Fernet(k).decrypt(js.stdout)))
        self.assertEqual(original['projects']+["Nila Web"],decoded["projects"])

    def test_browser_sync_and_stream(self):
        with tempfile.TemporaryDirectory() as tmp:
            u,records=make_user(tmp)
            with mock.patch("web_server.owner",return_value=u):
                code,data=request("POST","/api/load")
                self.assertEqual(code,200)
                obj=json.loads(data)
                obj["data"]["projects"].append("New project")
                self.assertEqual(request("POST","/api/save",obj)[0],200)
                self.assertEqual(request("POST","/api/save",obj)[0],409)
                file={"name":"../sample.md","data":base64.b64encode("Hello தமிழ்".encode()).decode()}
                self.assertEqual(json.loads(request("POST","/api/file",file)[1])["name"],"sample.md")
                def fake(model,turns,files,prefs,emit,stop):
                    self.assertEqual(prefs['memory'],'')
                    emit("Vanakkam")
                    emit("!")
                    return {"count":2}
                with mock.patch("engine.chat",side_effect=fake):
                    code,raw=request("POST","/api/chat",{"id":"a"*24,"model":"demo","turns":[{"role":"user","text":"Hi"}],
                                               "temporary":True,"prefs":{"memory":"private memory"}})
                    self.assertEqual(code,200)
                    events=list(map(json.loads,raw.splitlines()))
                    self.assertTrue(events[-1]["done"])
                    self.assertEqual("".join(i.get("text","") for i in events),"Vanakkam!")
                    self.assertFalse(server.WORK)
                with mock.patch("engine.chat") as model:
                    code,raw=request("POST","/api/chat",{"id":"b"*24,"model":"demo","turns":[
                        {"role":"user","text":"DNS na enna?"}],"prefs":{"language":"Auto"}})
                    self.assertEqual(code,200)
                    events=list(map(json.loads,raw.splitlines()))
                    self.assertEqual(events[-1]["result"]["source"],"Tanglish guide")
                    self.assertIn("IP address",events[0]["text"])
                    model.assert_not_called()
