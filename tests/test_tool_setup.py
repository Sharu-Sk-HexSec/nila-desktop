"""Install tests use temporary fake commands and never contact vendors."""
from contextlib import redirect_stdout
import fcntl
import io
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest import mock

import coding
import engine
import tool_setup as setup


class SetupTests(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.home = Path(t.name)
        self.bin = self.home/".local/bin"
        self.bin.mkdir(parents=True)
        env = mock.patch.dict(os.environ,{"HOME":str(self.home),"PATH":str(self.bin),
                                         "OPENAI_API_KEY":"sample","BASH_ENV":"sample"})
        env.start()
        self.addCleanup(env.stop)
        # Prevent an existing installation on the test machine affecting checks.
        path = mock.patch("coding.executable_path",return_value=str(self.bin))
        path.start()
        self.addCleanup(path.stop)
        output = redirect_stdout(io.StringIO())
        output.__enter__()
        self.addCleanup(output.__exit__,None,None,None)

    def executable(self,name):
        path = self.bin/name
        path.write_text("#!/bin/sh\nexit 0\n")
        path.chmod(0o700)
        return path

    def test_all_installs_in_order_with_fake_vendor_scripts(self):
        seen = []
        events = []
        names = []
        real_run = subprocess.run
        def sandbox(cmd,**kwargs):
            self.assertNotIn("shell",kwargs)
            self.assertNotIn("OPENAI_API_KEY",kwargs["env"])
            self.assertNotIn("BASH_ENV",kwargs["env"])
            if cmd[0]=="/usr/bin/curl":
                self.assertIn("--proto-redir",cmd)
                self.assertTrue(cmd[-1].startswith("https://"))
                key = next(k for k,v in setup.ITEMS.items() if v.source==cmd[-1])
                seen.append(key)
                path = Path(cmd[cmd.index("--output")+1])
                path.write_text('#!/bin/sh\nprintf "test" > "$HOME/.local/bin/'+key+'"\n/bin/chmod 700 "$HOME/.local/bin/'+key+'"\n')
                return
            if cmd[0]==str(self.bin/"ollama"):
                self.assertEqual(cmd[1:],["pull",engine.CODER])
                self.assertEqual(kwargs["env"]["OLLAMA_HOST"],"127.0.0.1:11434")
                seen.append("model")
                names.append(engine.CODER)
                return
            self.assertIn(cmd[0],("/bin/sh","/bin/bash"))
            self.assertTrue(str(cmd[-1]).endswith("install.sh") or cmd[-1]=="--no-modify-path")
            return real_run(cmd,**kwargs)
        with mock.patch("tool_setup.models",side_effect=lambda:list(names)), mock.patch("subprocess.run",side_effect=sandbox):
            report = lambda s,d:events.append((s.copy(),d))
            results = setup.perform(reversed(list(setup.ITEMS)),report,lambda:True)
            self.assertEqual(seen,list(setup.ITEMS))
            self.assertTrue(all(v=="installed" for v in results.values()))
            self.assertEqual(events[-1],(results,True))
            self.assertTrue(all(setup.inventory().values()))
            again = setup.perform(setup.ITEMS,report,lambda:True)
            self.assertTrue(all(v=="skipped" for v in again.values()))
            self.assertEqual(seen,list(setup.ITEMS))

    def test_model_service_start_only_if_offline(self):
        binary = self.executable("ollama")
        with mock.patch("tool_setup.models",side_effect=[None,[],[],[engine.CODER]]), \
             mock.patch("subprocess.Popen") as server, mock.patch("subprocess.run") as pull, mock.patch("time.sleep"):
            self.assertEqual(setup.install_model(lambda:True),"installed")
            self.assertEqual(server.call_args.args[0],[str(binary),"serve"])
            self.assertTrue(server.call_args.kwargs["start_new_session"])
            self.assertEqual(pull.call_args.args[0],[str(binary),"pull",engine.CODER])
        with mock.patch("tool_setup.models",return_value=[engine.CODER]),mock.patch("subprocess.Popen") as server:
            self.assertEqual(setup.install_model(lambda:True),"skipped")
            server.assert_not_called()

    def test_one_failure_does_not_block_unrelated_installers(self):
        def attempt(key):
            if key=="ollama":
                raise subprocess.CalledProcessError(1,"installer")
        with mock.patch("tool_setup.install_program",side_effect=attempt),mock.patch("subprocess.run") as run:
            result = setup.perform(["codex","ollama","model"],lambda *_:None,lambda:True)
            self.assertEqual(result,{"ollama":"failed","model":"blocked","codex":"installed"})
            run.assert_not_called()

    def test_stop_and_interrupt(self):
        with mock.patch("tool_setup.install_program") as installer:
            result = setup.perform(["codex","opencode"],lambda *_:None,lambda:not installer.called)
            self.assertEqual(result,{"codex":"installed","opencode":"stopped"})
            installer.side_effect = KeyboardInterrupt()
            result = setup.perform(["codex","droid"],lambda *_:None,lambda:True)
            self.assertEqual(result,{"codex":"stopped","droid":"stopped"})

    def test_invalid_download_does_not_execute(self):
        def block(cmd,**kwargs):
            Path(cmd[cmd.index("--output")+1]).write_text("<html>network login page</html>")
        with mock.patch("subprocess.run",side_effect=block) as run,self.assertRaises(setup.SetupError):
            setup.install_program("claude")
        self.assertEqual(run.call_count,1)

    def test_invalid_selection_and_wrong_execution_user(self):
        with mock.patch("subprocess.Popen") as child:
            for keys in ([],["codex;echo"],["--yes"],["https://example.invalid"]):
                with self.assertRaises(setup.SetupError):
                    setup.Session(keys)
            with mock.patch("os.geteuid",return_value=0), self.assertRaises(setup.SetupError):
                setup.terminal(self.home,["droid"])
            child.assert_not_called()

    def test_session_protocol_and_closed_terminal(self):
        self.executable("x-terminal-emulator")
        with mock.patch("subprocess.Popen") as child:
            session = setup.Session(["codex","claude"])
            self.addCleanup(session.close)
            args = child.call_args.args[0]
            self.assertEqual(args[1:4],["-e","/usr/bin/python3","-I"])
            self.assertEqual(args[-2:],["claude","codex"])
            self.assertEqual(session.folder.stat().st_mode & 0o077,0)
            self.assertFalse(session.read())
            capture = session.folder/"progress.json"
            with (session.folder/"active").open("r+") as worker:
                fcntl.flock(worker,fcntl.LOCK_EX)
                capture.write_text(json.dumps({"states":{"codex":"running","claude":"installed"},"done":False}))
                self.assertFalse(session.read())
                session.stop()
                self.assertFalse((session.folder/"continue").exists())
            self.assertTrue(session.read())
            self.assertEqual(session.states,{"codex":"stopped","claude":"installed"})

    def test_terminal_reports_only_status(self):
        self.executable("x-terminal-emulator")
        self.executable("opencode")
        self.executable("claude")
        with mock.patch("subprocess.Popen"),mock.patch("os.geteuid",return_value=self.home.stat().st_uid or 1000):
            session = setup.Session(["opencode","claude"])
            self.addCleanup(session.close)
            if session.folder.stat().st_uid == 0:
                self.skipTest("The terminal worker requires a regular desktop user")
            self.assertEqual(setup.terminal(session.folder,session.keys),0)
            self.assertTrue(session.read())
            self.assertEqual(session.states,{"claude":"skipped","opencode":"skipped"})
            raw = json.loads((session.folder/"progress.json").read_text())
            self.assertEqual(set(raw),{"states","done"})
