import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest import mock

import coding
import engine


class CodingTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base = Path(d.name)
        self.root = coding.new_project(self.base,"A small project & demo")
        self.bins = {name:"/usr/bin/"+name for name in (*coding.AGENTS,"ollama","x-terminal-emulator")}

    def test_projects_only_show_selected_local_code(self):
        (self.root/"src").mkdir()
        (self.root/"src/library.py").write_text("print('hello')")
        (self.root/"other.txt").write_text("unselected")
        for n in (".env","id_rsa","private.key","tls.pem","credentials.json"):
            (self.root/n).write_text("excluded")
        (self.root/"link").symlink_to(self.base,target_is_directory=True)
        (self.root/"another.txt").symlink_to(self.root/"other.txt")
        (self.root/"node_modules").mkdir()
        self.assertEqual(coding.children(self.root),([(True,"src"),(False,"other.txt")],False))
        only = coding.read_files(self.root,["src/library.py"])
        self.assertEqual(only,[dict(name="src/library.py",text="print('hello')",truncated=False)])
        self.assertNotIn(str(self.root),json.dumps(only))
        for p in ("../other",str(self.root/"other.txt"),"link/other.txt","another.txt",".env","private.key"):
            with self.subTest(p=p), self.assertRaises(coding.Issue):
                coding.read_files(self.root,[p])
        with self.assertRaises(coding.Issue):
            coding.children(self.root,Path("../"))
        with self.assertRaises(coding.Issue):
            coding.new_project(self.base,self.root.name)
        for n in (".","..","m/n","abc\nq"):
            with self.assertRaises(coding.Issue):
                coding.new_project(self.base,n)

    def test_text_and_count_limits(self):
        f = self.root/"test.txt"
        for data in (b"\0",b"\xff",b" ",b"-----BEGIN OPENSSH PRIVATE KEY-----",b"x"*(1024*1024+1)):
            f.write_bytes(data)
            with self.assertRaises(coding.Issue):
                coding.read_files(self.root,[f.name])
        f.write_text("a"*49000)
        self.assertTrue(coding.read_files(self.root,[f.name])[0]["truncated"])
        with self.assertRaises(coding.Issue):
            coding.read_files(self.root,[f.name]*5)
        f.unlink()
        os.mkfifo(f)
        with self.assertRaises(coding.Issue):
            coding.read_files(self.root,[f.name])

    def test_models_and_download_scope(self):
        with mock.patch("engine.available",return_value=["qwen3.5:4b","org/alpha:v1","mix:cloud","x --flag"]):
            self.assertEqual(coding.local_models(),["qwen3.5:4b","org/alpha:v1"])
        for key in ("remote_model","remote_host"):
            with mock.patch("engine.read_json",return_value={key:"remote","capabilities":["tools"]}), self.assertRaises(coding.Issue):
                coding.check_model(engine.CODER)
        with mock.patch("engine.read_json",return_value={"capabilities":["tools"]}):
            self.assertTrue(coding.check_model(engine.CODER))
        with mock.patch("engine.read_json",return_value={"capabilities":["vision"]}):
            self.assertFalse(coding.check_model(engine.CODER))
        with mock.patch("engine.call",return_value=io.BytesIO(b'{"status":"success"}\n')) as call:
            with self.assertRaises(engine.Problem):
                engine.pull(engine.CODER,lambda _:None,threading.Event())
            engine.pull(engine.CODER,lambda _:None,threading.Event(),desktop=True)
            call.assert_called_once_with(engine.OLLAMA+"/api/pull",{"model":engine.CODER,"stream":True},300)

    def test_only_known_agents_and_single_model_arguments(self):
        for key in coding.AGENTS:
            self.assertEqual(coding.command(key,engine.CODER),["ollama","launch",key,"--model",engine.CODER])
        with mock.patch("coding.subprocess.Popen") as start:
            for agent,name in (("bash","a"),("claude","--yes"),("codex","abc:cloud"),
                               ("droid","foo\nbar"),("opencode","user; cmd"),("claude","bad name")):
                with self.assertRaises(coding.Issue):
                    coding.launch(agent,name,self.root)
            self.bins["codex"] = None
            with mock.patch("coding.installed",return_value=self.bins), self.assertRaises(coding.Issue):
                coding.launch("codex",engine.CODER,self.root)
            start.assert_not_called()

    def test_terminal_uses_argument_vector(self):
        with mock.patch("coding.installed",return_value=self.bins),mock.patch("coding.subprocess.Popen") as start:
            coding.launch("claude",engine.CODER,self.root)
            args = start.call_args.args[0]
            self.assertEqual(args[:4],["/usr/bin/x-terminal-emulator","-e","/usr/bin/python3","-I"])
            self.assertEqual(args[-3:],["claude",engine.CODER,str(self.root)])
            self.assertEqual(start.call_args.kwargs["cwd"],self.root)
            self.assertNotIn("shell",start.call_args.kwargs)

    def test_isolated_runner_in_project_with_spaces(self):
        # Capture what the actual child receives without installing agents or contacting a model.
        recorder = self.base/"ollama"
        recorder.write_text("""#!/usr/bin/python3 -I
import json, os, sys
from pathlib import Path
Path("launch.json").write_text(json.dumps([sys.argv[1:],os.getcwd(),os.environ["OLLAMA_HOST"],
        os.environ["OLLAMA_NO_CLOUD"],"OPENAI_API_KEY" in os.environ]))
""")
        recorder.chmod(0o700)
        (self.root/"shlex.py").write_text("raise SystemExit(42)")
        env = dict(os.environ,PATH=str(self.base)+":.:/usr/bin:/bin",OLLAMA_HOST="example.invalid",OPENAI_API_KEY="sample")
        for key in coding.AGENTS:
            cmd = [sys.executable,"-I",str(Path(coding.__file__).resolve()),key,engine.CODER,str(self.root)]
            child = subprocess.run(cmd,cwd=self.base,env=env,timeout=8,capture_output=True,check=False)
            self.assertEqual(child.returncode,0,child.stderr)
            got = json.loads((self.root/"launch.json").read_text())
            self.assertEqual(got,[["launch",key,"--model",engine.CODER],str(self.root),"127.0.0.1:11434","1",False])
