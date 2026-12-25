import copy
import io
import json
import os
from pathlib import Path
import tempfile
import time
import threading
import unittest
from unittest import mock
import zipfile

os.environ["QT_QPA_PLATFORM"]="offscreen"
from PyQt6.QtCore import QTimer, Qt
from PyQt6.QtWidgets import QApplication, QCheckBox, QDialog, QFileDialog, QPushButton, QMessageBox
from PyQt6.QtGui import QFont, QImage
from PyQt6.QtTest import QTest
import engine, vault, nila, kali_guide, coding, tool_setup

APP=QApplication.instance() or QApplication([])
font=QFont("Lato")
font.setPixelSize(15)
APP.setFont(font)
APP.setStyleSheet(nila.QSS)
SAMPLE={"iss":"https://securetoken.google.com/"+vault.CONFIG["projectId"],
        "aud":vault.CONFIG["projectId"],"email":"owner@example.invalid","email_verified":True,
        "firebase":{"sign_in_provider":"google.com"},"sub":"abc123","exp":time.time()+3000,"auth_time":time.time()-2}


class OwnerTests(unittest.TestCase):
    def test_owner(self):
        self.assertEqual(vault.check(SAMPLE),"abc123")
        for k,v in (("email",""),("email_verified",False),("sub",""),
                    ("iss","untrusted"),("exp",1),("aud","other"),("firebase",{"sign_in_provider":"anonymous"})):
            with self.subTest(k=k), self.assertRaises(engine.Problem):
                vault.check({**SAMPLE,k:v})
        with self.assertRaises(engine.Problem):
            vault.check(SAMPLE,"other")

    def test_private_owner_permission(self):
        response = mock.Mock(status_code=200, headers={})
        response.json.return_value = None
        with mock.patch("vault.id_token.verify_firebase_token", return_value=SAMPLE), \
                mock.patch("vault.requests.request", return_value=response) as api:
            self.assertEqual(vault.verified("token"), ("abc123", SAMPLE["exp"], SAMPLE["email"]))
            self.assertEqual(api.call_args.args, ("GET", vault.DB + "/vault/abc123/access.json"))
            self.assertEqual(api.call_args.kwargs["params"], {"auth": "token"})
            self.assertFalse(api.call_args.kwargs["allow_redirects"])
            self.assertEqual(api.call_count, 1)

    def test_other_account_and_unavailable_rules_are_denied(self):
        other = {**SAMPLE, "email":"another@example.invalid", "sub":"other"}
        with mock.patch("vault.id_token.verify_firebase_token", return_value=other), \
                mock.patch("vault.requests.request") as api:
            for status in (401, 403, 503):
                api.return_value.status_code = status
                with self.subTest(status=status), self.assertRaises(engine.Problem):
                    vault.verified("token")
            api.side_effect = vault.requests.ConnectionError()
            with self.assertRaises(engine.Problem):
                vault.verified("token")

    def test_invalid_identity_never_reaches_database(self):
        with mock.patch("vault.id_token.verify_firebase_token", return_value=SAMPLE), \
                mock.patch("vault.requests.request") as api:
            with self.assertRaises(engine.Problem):
                vault.verified("token", "different-user")
            api.assert_not_called()

    def test_offline_signin_denied(self):
        with mock.patch("vault.HTTPServer",side_effect=PermissionError),self.assertRaises(engine.Problem):
            vault.sign_in(lambda _:None,threading.Event())
    def test_rules(self):
        rules=json.loads(Path("database.rules.example.json").read_text())["rules"]
        self.assertFalse(rules[".read"])
        self.assertFalse(rules[".write"])
        node=rules["vault"]["$uid"]
        for rule in [node[".read"],node["key"][".write"],node["history"][".write"]]:
            for part in ("auth.uid === $uid","auth.token.email === '__OWNER_EMAIL__'","email_verified === true","google.com"):
                self.assertIn(part,rule)
    def test_stream(self):
        frames=[{"message":{"content":"Vanakkam"},"done":False},{"message":{"content":"!"},"done":True}]
        stream=io.BytesIO(b"".join(json.dumps(p).encode()+b"\n" for p in frames))
        out=[]
        with mock.patch("engine.available",return_value=[engine.SMALL]),mock.patch("engine.read_json",return_value={"capabilities":["thinking"]}),mock.patch("engine.call",return_value=stream) as call:
            engine.chat(engine.SMALL,[{"role":"user","text":"Hi"}],[],{"language":"Tanglish"},out.append,threading.Event())
            self.assertEqual("".join(out),"Vanakkam!")
            body=call.call_args.args[1]
            self.assertIn("Tanglish",body["messages"][0]["content"])
            self.assertFalse(body["think"])
            self.assertTrue(body["stream"])
    def test_model_filter(self):
        models=[{"name":"ok:small"},{"name":"test:cloud"},{"name":"remote","remote_host":"elsewhere"},{"name":"nomic-embed"}]
        with mock.patch("engine.read_json",return_value={"models":models}):
            self.assertEqual(engine.available(),["ok:small"])
    def test_model_needs_vision(self):
        with mock.patch("engine.available",return_value=["text"]),mock.patch("engine.read_json",return_value={"capabilities":["completion"]}),self.assertRaises(engine.Problem):
            engine.chat("text",[{"role":"user","text":"Describe"}],[{"image":"ABC"}],{},print,threading.Event())
    def test_workflow(self):
        def api(url,body=None,**kwargs):
            if "object_info" in url:
                return {"CheckpointLoaderSimple":{"input":{"required":{"ckpt_name":[["test-sd15.safetensors"]]}}}}
            if url.endswith("/prompt"):
                self.assertEqual(body["prompt"]["2"]["inputs"]["text"],"A lighthouse")
                return {"prompt_id":"1234"}
            return {"1234":{"outputs":{"7":{"images":[{"filename":"test.png","type":"temp","subfolder":""}]}}}}
        with mock.patch("engine.read_json",side_effect=api),mock.patch("engine.call",return_value=io.BytesIO(b"\x89PNG\r\n\x1a\nexample")):
            stop=mock.Mock()
            stop.wait.side_effect=[False,True]
            result=engine.create_image("A lighthouse",print,stop)
            self.assertIn("image",result)
    def test_documents(self):
        with tempfile.TemporaryDirectory() as temp:
            f=Path(temp)/"sample.docx"
            with zipfile.ZipFile(f,"w") as archive:
                archive.writestr("word/document.xml",'<doc xmlns:w="example"><w:p>Packet switching</w:p></doc>')
            self.assertEqual(engine.document(f)["text"],"Packet switching")
            img=QImage(24,12,QImage.Format.Format_RGB32)
            img.fill(0xff7f50)
            pic=Path(temp)/"clip.png"
            img.save(str(pic))
            self.assertTrue(engine.document(pic)["image"].startswith("/9j"))
            notes=Path(temp)/"notes.md"
            notes.write_text("Tamil தமிழ்"*6000)
            self.assertTrue(engine.document(notes)["truncated"])


class DesktopTests(unittest.TestCase):
    def setUp(self):
        self.dir=tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        p=mock.patch("vault.HOME",Path(self.dir.name))
        p.start()
        self.addCleanup(p.stop)
        self.account=vault.Vault("abc123","fixture","fixture",time.time()+3500)
        self.cloud={}
        def remote(name,value=None,match=None):
            word=str(len(self.cloud.get(name,"")))
            if value is None:
                return self.cloud.get(name),word
            if match!=word:
                raise engine.Problem("Conflict")
            self.cloud[name]=value
            return value,str(len(value))
        self.account.remote=remote
        data=self.account.load()
        data["settings"]["model"]=engine.SMALL
        mock_models=mock.patch("engine.available",return_value=[engine.SMALL,engine.VISION])
        mock_models.start()
        self.addCleanup(mock_models.stop)
        tools=[kali_guide.Tool("wireshark","wireshark","Packet analysis","Network","4.0","dpkg"),
               kali_guide.Tool("tcpdump","tcpdump","Packet analysis","Network","3.2","dpkg")]
        self.local_index=kali_guide.Index(tools,{t.package:t for t in tools},{})
        scan=mock.patch("kali_guide.scan",return_value=self.local_index)
        self.scanner=scan.start()
        self.addCleanup(scan.stop)
        self.window=nila.Nila()
        self.window.resize(1220,760)
        self.window.show()
        self.assertIsInstance(self.window.centralWidget(),nila.Login)
        self.window.unlock(self.account,data)
        self.ui=self.window.centralWidget()
        self.wait_for(lambda:bool(self.ui.models) and self.ui.kali_index is not None)

    def tearDown(self):
        self.window.close()
        QTest.qWait(20)

    def wait_for(self,predicate,limit=3000):
        deadline=time.time()+limit/1000
        while time.time()<deadline and not predicate():
            QTest.qWait(10)
        self.assertTrue(predicate())
        QTest.qWait(25)

    def capture(self,name):
        dest=os.environ.get("NILA_TEST_CAPTURES")
        if dest:
            self.window.grab().save(str(Path(dest)/(name+".png")))

    def test_desktop(self):
        w=self.ui
        self.capture("home")
        def fake(model,turns,files,prefs,emit,stop):
            emit("**Subnet mask** oru IP address-la network part-um host part-um pirichu kaattum.\n\n")
            emit("For example, a /24 network uses this mask.\n\n```text\n255.255.255.0\n```")
            return {"count":12}
        w.set_language("Tanglish")
        with mock.patch("engine.chat",side_effect=fake):
            w.prompt.setPlainText("Subnet mask-na enna? Oru example sollu.")
            QTest.keyClick(w.prompt,Qt.Key.Key_Return)
            self.wait_for(lambda:not w.busy)
            self.assertEqual(len(w.convo["turns"]),2)
            self.assertIn("255.255",w.convo["turns"][-1]["text"])
            self.capture("chat")
            key=w.current
            w.branch(0,False)
            self.wait_for(lambda:not w.busy)
            self.assertNotEqual(w.current,key)
            w.new()
            w.open_chat(key)
            self.assertEqual(len(w.convo["turns"]),2)
            w.tempbutton.click()
            w.prompt.setPlainText("This chat must not sync")
            w.send()
            self.wait_for(lambda:not w.busy)
            self.assertTrue(w.temporary)
            self.assertNotIn("must not sync",json.dumps(w.data))
            w.new()
            w.sync()
            self.wait_for(lambda:not w.syncjob)
            self.assertFalse(self.account.pending)
            self.assertNotIn("Subnet",self.cloud["history"])
            self.assertNotIn(b"Subnet",self.account.path.read_bytes())
            self.assertEqual(self.account.load()["chats"][key]["turns"][0]["role"],"user")
        output=Path(self.dir.name)/"test.pdf"
        with mock.patch.object(QFileDialog,"getSaveFileName",return_value=(str(output),"")):
            w.pdf("# Nila\n\nTest a PDF export.")
        self.assertIn("Test a PDF export",engine.document(output)["text"])
        self.window.resize(940,605)
        w.find.setText("Subnet")
        QTest.qWait(40)
        self.capture("small")
        self.assertLessEqual(self.window.width(),940)
        w.logout()
        self.assertIsInstance(self.window.centralWidget(),nila.Login)
        self.assertIsNone(self.account.cipher)

    def open_agents(self,tools=True):
        bins = {n:"/usr/bin/"+n for n in (*coding.AGENTS,"ollama","x-terminal-emulator")}
        for setting in (mock.patch("coding.installed",return_value=bins),
                        mock.patch("coding.check_model",return_value=tools),
                        mock.patch("coding.local_models",return_value=[engine.CODER,engine.SMALL])):
            setting.start()
            self.addCleanup(setting.stop)
        d=nila.CodingDialog(self.ui,nila.combo)
        d.show()
        self.wait_for(lambda:d.ready)
        return d

    def setup_panel(self,installed=()):
        view=nila.SetupDialog(self.ui)
        self.ui.setup_view=view
        with mock.patch("tool_setup.inventory",return_value={k:k in installed for k in tool_setup.ITEMS}):
            view.inspect()
            view.show()
            self.wait_for(lambda:not view.checking)
        return view

    def test_install_all_needs_a_click_and_respects_selection(self):
        with mock.patch("tool_setup.Session") as runner:
            view=self.setup_panel(["droid"])
            self.assertFalse(view.checks["droid"].isEnabled())
            self.assertEqual(view.selected(),["ollama","model","claude","codex","opencode"])
            view.checks["ollama"].click()
            self.assertNotIn("model",view.selected())
            view.checks["model"].click()
            self.assertIn("ollama",view.selected())
            view.checks["opencode"].click()
            runner.assert_not_called()
            job=runner.return_value
            job.states={"ollama":"installed","model":"installed","claude":"installed","codex":"failed"}
            job.read.return_value=True
            view.start.click()
            runner.assert_called_once_with(["ollama","model","claude","codex"])
            view.tick()
            self.assertEqual(view.selected(),["codex"])
            self.assertIn("Retry",view.start.text())
            job.states={"codex":"installed"}
            view.start.click()
            self.assertEqual(runner.call_args.args[0],["codex"])
            view.tick()
            self.assertEqual(view.selected(),[])
            self.assertFalse(view.start.isEnabled())
            self.assertFalse(self.ui.data["chats"])
            view.reject()

    def test_setup_background_stop_and_logout(self):
        view=self.setup_panel()
        with mock.patch("tool_setup.Session") as runner:
            job=runner.return_value
            job.states={"ollama":"running","model":"waiting"}
            job.read.return_value=False
            view.start.click()
            view.tick()
            self.assertEqual(view.tags["ollama"].text(),"In terminal")
            view.close_button.click()
            self.assertFalse(view.isVisible())
            self.assertTrue(view.timer.isActive())
            view.stop()
            job.stop.assert_called_once()
            self.ui.logout()
            job.close.assert_called_once()
            self.assertFalse(view.timer.isActive())

    def test_setup_entry_points_and_already_installed(self):
        seen=[]
        def close_panel():
            view=self.ui.setup_view
            if view and view.isVisible():
                seen.append(view.start.isEnabled())
                view.reject()
        with mock.patch("tool_setup.inventory",return_value=dict.fromkeys(tool_setup.ITEMS,True)), \
                mock.patch("tool_setup.Session") as runner:
            self.ui.prompt.setPlainText("/setup")
            QTimer.singleShot(120,close_panel)
            self.ui.send()
            self.assertEqual(self.ui.prompt.toPlainText(),"")
            d=self.open_agents()
            QTimer.singleShot(120,close_panel)
            d.bundle.click()
            d.reject()
            self.assertEqual(seen,[False,False])
            runner.assert_not_called()

    def test_agent_sidebar_and_offline(self):
        w=self.ui
        state=[]
        def close():
            view=w.agent_view
            if view:
                state.append((view.model.count(),view.launch.isEnabled(),view.ask.isEnabled()))
                view.reject()
        with mock.patch("coding.local_models",side_effect=engine.Problem("Offline")),mock.patch("coding.launch") as start:
            QTimer.singleShot(120,close)
            w.agent_button.click()
            w.models=[]
            w.prompt.setPlainText("/agents")
            QTimer.singleShot(120,close)
            w.send()
            self.assertEqual(state,[(0,False,False)]*2)
            self.assertIsNone(w.agent_view)
            start.assert_not_called()

    def test_launch_requires_confirmation_and_rechecks_model(self):
        d=self.open_agents()
        root=Path(self.dir.name)
        self.assertFalse(d.launch.isEnabled())
        d.use_project(root)
        self.assertEqual(d.recent.currentText(),root.name)
        self.assertEqual(d.model.currentText(),engine.CODER)
        d.agents["codex"].click()
        self.assertEqual(d.preview.text(),"ollama launch codex --model "+engine.CODER)
        with mock.patch("coding.launch") as start:
            with mock.patch.object(d,"approve",return_value=False):
                d.launch.click()
                start.assert_not_called()
            with mock.patch.object(d,"approve",return_value=True):
                d.launch.click()
                self.wait_for(lambda:d.request is None)
                start.assert_called_once_with("codex",engine.CODER,root)
                with mock.patch("coding.local_models",return_value=[]):
                    d.launch.click()
                    self.wait_for(lambda:d.request is None)
                self.assertEqual(start.call_count,1)
                self.assertFalse(d.launch.isEnabled())
        d.reject()
        self.assertNotIn(str(root),json.dumps(self.ui.data))

    def test_ask_nila_checked_files_temporary_and_local(self):
        w=self.ui
        w.set_language("Tanglish")
        w.prompt.setPlainText("Keep my draft")
        d=self.open_agents(tools=False)
        root=Path(self.dir.name)/"demo"
        (root/"src").mkdir(parents=True)
        (root/"src/app.py").write_text("x = 3")
        (root/"not-selected.txt").write_text("unrelated")
        (root/".env").write_text("private")
        d.use_project(root)
        self.assertFalse(d.launch.isEnabled())
        folder=d.tree.topLevelItem(0)
        folder.setExpanded(True)
        folder.child(0).setCheckState(0,Qt.CheckState.Checked)
        self.assertEqual(d.pages.currentIndex(),1)
        d.refresh()
        self.wait_for(lambda:d.ready)
        self.assertEqual(len(d.selected),1)
        d.actions[0].click()
        def chat(model,turns,files,prefs,emit,stop):
            emit("A simple assignment.")
            return {}
        with mock.patch("engine.chat",side_effect=chat) as agent:
            d.ask.click()
            self.wait_for(lambda:d.request is None)
            model,_,files,prefs=agent.call_args.args[:4]
            self.assertEqual(model,engine.CODER)
            self.assertFalse(prefs["web"])
            self.assertFalse(prefs["memory"])
            self.assertEqual(prefs["language"],"Tanglish")
            self.assertEqual([f["name"] for f in files],["src/app.py"])
            self.assertIn("A simple assignment.",d.output.toPlainText())
            self.assertFalse(w.data["chats"])
        d.uncheck()
        self.assertEqual(d.selected,[])
        d.use_project(root/"src")
        self.assertEqual(d.history,[])
        self.assertFalse(d.output.toPlainText())
        d.remove_project()
        self.assertTrue((root/"src/app.py").exists())
        self.assertEqual(d.root,root)
        self.assertEqual(w.prompt.toPlainText(),"Keep my draft")
        d.reject()

    def test_agent_confirmation_shows_scope_and_defaults_to_cancel(self):
        d=self.open_agents()
        root=Path(self.dir.name)
        d.use_project(root)
        observed=[]
        def dismiss():
            prompt=APP.activeModalWidget()
            if isinstance(prompt,QMessageBox):
                observed.append((prompt.informativeText(),prompt.defaultButton()==prompt.button(QMessageBox.StandardButton.Cancel)))
                prompt.reject()
        with mock.patch("coding.launch") as start:
            QTimer.singleShot(80,dismiss)
            d.launch.click()
            start.assert_not_called()
        detail,defaults_to_cancel=observed[0]
        self.assertTrue(defaults_to_cancel)
        self.assertIn(str(root),detail)
        self.assertIn("ollama launch claude --model "+engine.CODER,detail)
        self.assertIn("online services",detail)
        d.reject()

    def test_ask_nila_local_api_payload(self):
        d=self.open_agents()
        root=Path(self.dir.name)
        (root/"main.py").write_text("value = 15")
        (root/"extra.txt").write_text("unselected-file-contents")
        d.use_project(root)
        d.tree.findItems("main.py",Qt.MatchFlag.MatchExactly)[0].setCheckState(0,Qt.CheckState.Checked)
        d.question.setPlainText("Explain this line")
        stream=io.BytesIO(b'{"message":{"content":"It assigns 15."},"done":true}\n')
        with mock.patch("engine.available",return_value=[engine.CODER]), \
                mock.patch("engine.read_json",return_value={"capabilities":["tools"]}), \
                mock.patch("engine.call",return_value=stream) as call, mock.patch("engine.search") as web:
            d.ask.click()
            self.wait_for(lambda:d.request is None)
            endpoint,body,_=call.call_args.args
            self.assertEqual(endpoint,engine.OLLAMA+"/api/chat")
            self.assertEqual(body["model"],engine.CODER)
            sent=json.dumps(body)
            self.assertIn("value = 15",sent)
            self.assertNotIn("unselected-file-contents",sent)
            self.assertNotIn(str(root),sent)
            self.assertIn("It assigns 15.",d.output.toPlainText())
            web.assert_not_called()
        d.reject()

    def test_agent_stop_and_signout(self):
        d=self.open_agents()
        d.use_project(Path(self.dir.name))
        d.tabs.button(1).click()
        d.question.setPlainText("Help me interpret this error")
        active=threading.Event()
        def wait_for_stop(*args):
            active.set()
            args[-1].wait(2)
            args[-2]("Late token")
        with mock.patch("engine.chat",side_effect=wait_for_stop):
            d.ask.click()
            self.wait_for(active.is_set)
            d.ask.click()
            self.wait_for(lambda:not d.pending)
            self.assertNotIn("Late token",d.output.toPlainText())
            self.assertFalse(d.history)
        self.ui.logout()
        self.assertFalse(self.ui.agent_folders)
        self.assertFalse(d.alive)

    def test_kali_dialog_and_local_chat(self):
        w=self.ui
        w.models=[]
        w.tempbutton.click()
        def choose():
            d=w.kali_view
            d.search.setText("wireshark")
            d.choose()
            if d.isVisible():
                d.reject()
        QTimer.singleShot(50,choose)
        w.prompt.setPlainText("/tools")
        w.send()
        self.assertEqual(w.mode,"Kali")
        self.assertFalse(w.web.isEnabled())
        self.assertEqual(w.prompt.toPlainText(),"/tool wireshark")
        w.prompt.insertPlainText(" pathi sollu")
        self.assertEqual(w.prompt.toPlainText(),"/tool wireshark pathi sollu")
        with mock.patch("engine.chat") as model, mock.patch.object(w,"model_dialog") as setup:
            w.send()
            self.wait_for(lambda:not w.busy)
            answer=w.convo["turns"][-1]
            self.assertEqual(answer["model"],"Kali guide")
            self.assertIn("Install aagirukku",answer["text"])
            self.assertIn("4.0",answer["text"])
            self.assertFalse(w.data["chats"])
            w.prompt.setPlainText("athu enna version?")
            w.send()
            self.wait_for(lambda:not w.busy)
            self.assertIn("wireshark",w.convo["turns"][-1]["text"])
            w.prompt.setPlainText("/tool made-up-name")
            w.send()
            self.assertEqual(len(w.convo["turns"]),4)
            self.assertIn("No exact",w.message.text())
            model.assert_not_called()
            setup.assert_not_called()

    def test_kali_context_and_fallback(self):
        w=self.ui
        def answer(model,turns,files,prefs,emit,stop):
            emit("Local AI explanation.")
            return {}
        with mock.patch("engine.chat",side_effect=answer) as chat:
            w.prompt.setPlainText("Wireshark pathi sollu")
            w.send()
            self.wait_for(lambda:not w.busy)
            prefs=chat.call_args.args[3]
            self.assertFalse(prefs["web"])
            self.assertEqual(prefs["language"],"Tanglish")
            self.assertNotIn("tcpdump",prefs["_kali_context"])
            self.assertEqual(json.loads(prefs["_kali_context"])[0]["name"],"wireshark")
            self.assertIn("Local AI explanation.",w.convo["turns"][-1]["text"])
            self.assertNotIn("_kali_context",json.dumps(w.data))
            w.prompt.setPlainText("Write me a poem")
            w.send()
            self.wait_for(lambda:not w.busy)
            self.assertNotIn("_kali_context",chat.call_args.args[3])
        with mock.patch("engine.chat",side_effect=engine.Problem("offline")):
            w.prompt.setPlainText("What is tcpdump?")
            w.send()
            self.wait_for(lambda:not w.busy)
            self.assertIn("3.2",w.convo["turns"][-1]["text"])
            self.assertEqual(w.convo["turns"][-1]["model"],"Kali guide")

    def test_package_refresh(self):
        w=self.ui
        self.assertEqual(self.scanner.call_count,1)
        replacement=kali_guide.Index([],{}, {})
        self.scanner.return_value=replacement
        with mock.patch.object(w,"package_stamp",return_value=("changed",)):
            w.check_packages()
            self.wait_for(lambda:w.kali_index is replacement)
            w.check_packages()
            self.assertEqual(self.scanner.call_count,2)
            w.scan_kali()
            self.wait_for(lambda:not w.kali_job)
            self.assertEqual(self.scanner.call_count,3)

    def test_stop_and_retry(self):
        def waiting(a,b,c,d,emit,stop):
            stop.wait(2)
            return {}
        with mock.patch("engine.chat",side_effect=waiting):
            w=self.ui
            w.prompt.setPlainText("Wait for me")
            w.send()
            w.cancel()
            self.assertEqual(w.prompt.toPlainText(),"Wait for me")
            self.wait_for(lambda:not w.busy)
            self.assertFalse(w.data["chats"])

    def test_fast_preferences_and_local_guide(self):
        w=self.ui
        w.set_language("Tanglish")
        w.new()
        with mock.patch("engine.chat") as model:
            w.prompt.setPlainText("SSD na enna?")
            w.send()
            self.wait_for(lambda:not w.busy)
            answer=w.convo["turns"][-1]
            self.assertEqual(answer["model"],"Tanglish guide")
            self.assertIn("storage",answer["text"])
            model.assert_not_called()
            self.assertEqual(w.prefs["model"],engine.SMALL)
        changes=[]
        def toggle():
            d=APP.activeModalWidget()
            try:
                boxes=d.findChildren(QCheckBox)
                fast=next(b for b in boxes if b.text()=="Fast chat")
                think=next(b for b in boxes if "thinking" in b.text())
                changes.append((fast.isChecked(),think.isChecked()))
                think.click()
                changes.append((fast.isChecked(),think.isChecked()))
                fast.click()
                changes.append((fast.isChecked(),think.isChecked()))
                fast.click()
                next(b for b in d.findChildren(QPushButton) if b.text().strip()=="Save").click()
            finally:
                if d.isVisible():
                    d.reject()
        QTimer.singleShot(80,toggle)
        w.settings()
        self.assertEqual(changes,[(True,False),(False,True),(True,False)])
        self.assertFalse(w.prefs["fast"])
        with mock.patch("engine.chat",return_value={}) as model:
            w.prompt.setPlainText("SSD na enna?")
            w.send()
            self.wait_for(lambda:not w.busy)
            model.assert_called_once()

    def test_dialogs(self):
        for open_d in (self.ui.settings,self.ui.model_dialog,self.ui.notes,self.ui.guide):
            def dismiss():
                d=APP.activeModalWidget()
                dest=os.environ.get("NILA_TEST_CAPTURES")
                if dest:
                    d.grab().save(str(Path(dest)/(open_d.__name__+".png")))
                d.reject()
            QTimer.singleShot(150,dismiss)
            open_d()

    def test_conflict(self):
        local=self.ui.data
        local["projects"].append("A")
        self.account.save(local)
        self.cloud["history"]=self.account.encode(vault.empty()).decode()
        self.assertIn("conflict",self.account.load())

    def test_asset(self):
        raw=b"image sample for test"
        fp=self.account.asset(raw)
        self.assertEqual(self.account.read_asset(fp),raw)
        self.assertEqual(self.account.read_asset("../invalid"),None)
        self.assertNotIn(raw,(self.account.root/(fp+".bin")).read_bytes())


if __name__=="__main__":
    unittest.main()
