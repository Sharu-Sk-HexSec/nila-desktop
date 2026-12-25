import json
from pathlib import Path
import tempfile
import threading
import unittest
from unittest.mock import patch

import engine
import kali_guide as guide


class LocalGuideTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.status = self.root/"var/lib/dpkg/status"
        self.status.parent.mkdir(parents=True)
        self.status.write_text("""Package: kali-tools-example
Status: install ok installed
Version: 1
Depends: wireshark, tcpdump (>= 1), missing-example
Recommends: nmap | nmap-alt

Package: wireshark
Status: hold ok installed
Version: 1:4.0-1
Description: Graphical network protocol analyzer
 This is a second line.

Package: tcpdump
Status: install ok installed
Version: 2.3
Description: Packet analysis on the command line

Package: nmap
Status: deinstall ok config-files
Version: 1
Description: Obsolete description

Package: example-bundle
Status: install ok installed
Version: 7
Description: Local utilities

Package: make
Status: install ok installed
Version: 1
Description: Build projects

Package: file
Status: install ok installed
Version: 2
Description: File classification
""")
        info = self.status.parent/"info"
        info.mkdir()
        (info/"example-bundle:amd64.list").write_text(
            "/usr/bin/sample.exe\n/usr/sbin/demo\n/home/user/private-name\n/usr/bin/nested/foo\n")
        menu = self.root/"usr/share/kali-menu/applications"
        menu.mkdir(parents=True)
        for name in ("nmap","wireshark"):
            (menu/(name+".desktop")).write_text(
                "[Desktop Entry]\nName="+name+"\nComment=Study network data\n"
                "X-Kali-Package="+name+"\nCategories=kali-network-analysis;\n"
                "Exec=never-run-this\n[Desktop Action Other]\nName=Wrong name\n")
        (menu/"bad.desktop").write_text("[Desktop Entry]\nName=Unsafe\nX-Kali-Package=../other\n")

    def scan(self):
        with patch.object(guide,"_extra_groups",return_value={}):
            return guide.scan(self.root)

    def test_inventory_uses_records_without_running_commands(self):
        with patch("subprocess.Popen",side_effect=AssertionError),patch("socket.socket.connect",side_effect=AssertionError):
            idx = self.scan()
        self.assertTrue(idx.complete)
        self.assertEqual(idx.installed,2)
        self.assertEqual([t.name for t in idx.search("",1)],["tcpdump","wireshark"])
        self.assertEqual([t.name for t in idx.search("",2)],["nmap"])
        self.assertEqual(len(idx.search("",3)),6)
        self.assertEqual(idx.by_name["wireshark"].category,"Network Analysis")
        self.assertEqual(idx.by_name["wireshark"].version,"1:4.0-1")
        self.assertEqual(idx.by_name["nmap"].version,"")
        self.assertEqual(idx.search("packet")[0].package,"tcpdump")
        self.assertEqual(idx.search("sample.exe")[0].package,"example-bundle")
        self.assertEqual(idx.by_name["demo"].version,"7")
        for term in ("private-name","foo","wrong name","unsafe","never-run-this"):
            self.assertNotIn(term,idx.by_name)

    def test_duplicate_tool_names_keep_selected_package(self):
        installed=guide.Tool("example","example","Current","Utilities","2","dpkg")
        missing=guide.Tool("example","other-app","Alternative","Utilities","","Kali menu + dpkg")
        idx=guide.Index([installed,missing],{"example":installed},{})
        self.assertEqual(idx.match("example"),[installed])
        self.assertEqual(idx.search("example",2),[missing])
        self.assertEqual(idx.match("/tool "+idx.query_name(missing)+" pathi sollu"),[missing])
        self.assertEqual(idx.search("example",3),[installed])

    def test_missing_status_is_unknown(self):
        self.status.unlink()
        idx = self.scan()
        self.assertFalse(idx.known)
        self.assertIsNone(idx.by_name["nmap"].version)
        self.assertFalse(idx.search("",2))
        self.assertIn("unknown",idx.by_name["nmap"].status())

    def test_progress_and_cancellation(self):
        stop = threading.Event()
        snapshots = []
        def first(index):
            snapshots.append(index)
            stop.set()
        with patch.object(guide,"_commands",side_effect=AssertionError):
            self.assertIsNone(guide.scan(self.root,stop,first))
        self.assertFalse(snapshots[0].complete)
        self.assertTrue(snapshots[0].match("wireshark"))

    def test_natural_questions_and_ambiguity(self):
        idx = self.scan()
        for question in ("Wireshark pathi sollu","wireshark பற்றி சொல்லு","what is wire shark?",
                         "kali linux la wireshark ethukku?", "tell me about wireshark"):
            self.assertEqual([t.name for t in idx.resolve(question)],["wireshark"])
        self.assertEqual([t.name for t in idx.match("Wireshark vs TCPdump")],["wireshark","tcpdump"])
        self.assertEqual(idx.match("/tool sample.exe")[0].package,"example-bundle")
        self.assertEqual(idx.match("sample.exe pathi sollu")[0].package,"example-bundle")
        self.assertEqual(idx.match("/tool file")[0].package,"file")
        self.assertEqual(idx.match("Nmap-na enna?")[0].version,"")
        for query in ("What is a file?", "how can I make a new file in linux", "/tool unknown-tool", "hello"):
            self.assertFalse(idx.match(query))
        turns = [{"role":"user","text":"Nmap na enna?"},{"role":"assistant","text":"Example."}]
        self.assertEqual(idx.resolve("athu install aagirukka?",turns)[0].name,"nmap")
        self.assertFalse(idx.resolve("what version?",turns+[{"role":"user","text":"a poem"}]))

    def test_single_tool_grounding_and_language(self):
        idx = self.scan()
        question = "Wireshark pathi sollu"
        self.assertEqual(guide.language("Auto",question),"Tanglish")
        self.assertEqual(guide.language("English",question),"English")
        self.assertEqual(guide.language("Auto","இது என்ன"),"தமிழ்")
        selected = idx.match(question)
        self.assertIn("Install aagirukku",selected[0].reply("Tanglish"))
        self.assertIn("Not installed via dpkg",idx.by_name["nmap"].reply("English"))
        preferences = {"language":"Tanglish","_kali_context":guide.prompt_data(selected)}
        messages = engine.prepare([{"role":"user","text":question}],[],preferences,[])
        self.assertIn("untrusted reference",messages[0]["content"])
        self.assertIn("1:4.0-1",messages[-1]["content"])
        for private in ("never-run-this","example-bundle","tcpdump"):
            self.assertNotIn(private,json.dumps(messages))
        simple = engine.prepare([{"role":"user","text":"Hello"}],[],{},[])
        self.assertEqual(simple[-1]["content"],"Hello")
