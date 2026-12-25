"""Language and latency checks use synthetic chat turns and no live services."""
import io
import json
import threading
import unittest
from unittest.mock import patch

import engine
import kali_guide
import reply_language as language
from tanglish import RomanStream


def user(text):
    return {"role":"user", "text":text}


class LanguageTests(unittest.TestCase):
    def test_auto_and_explicit(self):
        for text in ("File save panna mudiyala", "App hppdi use panrathu?", "Idhu enna?",
                     "Idha seiya yelluma", "Adhu romba slow ah iruku", "Oru example kudu",
                     "Wireshark pathi sollu", "Can you answer in Tanglish?", "Tamil in English letters"):
            with self.subTest(text=text):
                self.assertEqual(language.choose("Auto",text),"Tanglish")
                self.assertEqual(kali_guide.language("Auto",text),"Tanglish")
                self.assertEqual(language.choose("English",text),"English")
        self.assertEqual(language.choose("Auto","English la ezhuthu"),"English")
        self.assertEqual(language.choose("Auto","இது என்ன?"),"தமிழ்")
        self.assertEqual(language.choose("Auto","இது என்ன? Reply in Tanglish"),"Tanglish")
        self.assertEqual(language.choose("Tanglish","Can you help?"),"Tanglish")
        self.assertEqual(language.choose("தமிழ்","Hi"),"தமிழ்")

    def test_context_is_local_to_this_chat(self):
        history=[user("Laptop hppdi restart pannurathu?"), {"role":"assistant","text":"OK"}]
        for text in ("Next?", "Ok", "Step 2", "example please"):
            self.assertEqual(language.choose("Auto",text,history),"Tanglish")
        self.assertEqual(language.choose("Auto","Next?"),"Auto")
        self.assertEqual(language.choose("Auto","New question about Linux",history),"Auto")
        self.assertEqual(language.choose("Auto","Next?",history+[user("Write a poem")]),"Auto")
        self.assertEqual(language.choose("Auto","Next?",[{"role":"assistant","text":"Enna?"}]),"Auto")
        for text in ("Explain https://example.org/irukku", "Explain `enna`", "Explain ```pannu```"):
            self.assertEqual(language.choose("Auto",text),"Auto")

    def test_definition_matches_whole_question_only(self):
        for term in language._TERMS:
            self.assertEqual(engine.quick_definition(term+"-na enna?",[],[],{}),language._TERMS[term])
        self.assertIn("RAM",engine.quick_definition("RAM na enna? Simple ah sollu",[],[],{}))
        self.assertIn("Wi-Fi",engine.quick_definition("Wi-Fi pathi sollu",[],[],{}))
        self.assertFalse(engine.quick_definition("What is RAM?",[],[],{}))
        self.assertTrue(engine.quick_definition("What is RAM?",[],[],{"language":"Tanglish"}))
        for text in ("RAM na enna? Compare it with disk.", "RAM usage evlo?", "my CPU enna?",
                     "my laptop la RAM upgrade pannalama?", "What is a token in authentication?"):
            self.assertFalse(engine.quick_definition(text,[],[],{}))
        for pref in ({"language":"English"},{"language":"தமிழ்"},{"style":"Code"},
                     {"web":True},{"fast":False},{"think":True},{"_kali_context":"local"}):
            self.assertFalse(engine.quick_definition("SSD na enna?",[],[],pref))
        self.assertFalse(engine.quick_definition("SSD na enna?",[],[{"name":"file"}],{}))
        self.assertFalse(engine.quick_definition("SSD na enna?",[{"names":["file"]}],[],{}))

    def test_prompt_boundaries(self):
        turns=[d for i in range(6) for d in
              (user("old "+str(i)),{"role":"assistant","text":"answer "+str(i)})]
        turns.append(user("Laptop hppdi restart pannurathu?"))
        short=engine.prepare(turns,[],{"memory":"Be clear"},[])
        self.assertEqual(len(short),6)
        self.assertIn("Tanglish",short[0]["content"])
        self.assertIn("Kali Linux",short[0]["content"])
        self.assertIn("Be clear",short[0]["content"])
        self.assertEqual(short[1]["content"],"old 4")
        self.assertEqual(short[-1]["content"],turns[-1]["text"])
        for pref in ({"think":True},{"fast":False},{"style":"Code"},{"style":"Study"}):
            messages=engine.prepare(turns,[],pref,[])
            self.assertTrue(any(m["content"]=="old 0" for m in messages))
        self.assertEqual(len(turns),13)
        self.assertFalse(engine.short_chat("Give step by step instructions",[],{}))
        self.assertFalse(engine.short_chat("help",[{"name":"file"}],{}))
        self.assertFalse(engine.short_chat("help",[],{"web":True}))
        self.assertFalse(engine.short_chat("help",[],{"style":"Plan"}))
        self.assertTrue(engine.short_chat("help",[],{}))

    def test_preserve_artifacts_and_other_languages(self):
        q="Explain this function"
        messages=engine.prepare([user(q)],[],{"language":"English"},[])
        self.assertEqual(messages[-1]["content"],q)
        self.assertEqual(len(messages),2)
        self.assertNotIn("Tanglish",messages[0]["content"])
        files=[{"name":"a.png","image":"abc"}]
        messages=engine.prepare([user(q)],files,{"language":"Tanglish"},[])
        self.assertEqual(messages[-1]["images"],["abc"])
        self.assertIn("untrusted",messages[0]["content"])
        self.assertEqual(len(messages),8)
        self.assertIn(q,messages[-1]["content"])

    def test_romanization_across_token_boundaries(self):
        for spacing in (1,2,7,1024):
            answer=[]
            renderer=RomanStream(answer.append)
            text=("நீங்க எப்படி இருக்கீங்க? `தமிழ்.txt`\n"
                  "```python\nprint('வணக்கம்')\n```\n"
                  "https://example.org/தமிழ்\nஇது என்ன")
            for start in range(0,len(text),spacing):
                renderer.feed(text[start:start+spacing])
            renderer.finish()
            self.assertEqual("".join(answer), text.replace("நீங்க எப்படி இருக்கீங்க","neenga eppadi irukkeenga")
                             .replace("இது என்ன","idhu enna"))

    def test_stream_preserves_translation_requests_and_code(self):
        for mode,question,expected in (("Tanglish","Idhu enna?","vanakkam"),
                                       ("Tanglish","Translate this into Tamil","வணக்கம்"),
                                       ("தமிழ்","Hi","வணக்கம்"),("English","Hi","வணக்கம்")):
            parts=["வண","க்","கம்"," `தமிழ்`"]
            stream=io.BytesIO(b"".join(json.dumps({"message":{"content":s},"done":i==3}).encode()+b"\n"
                                       for i,s in enumerate(parts)))
            with patch.object(engine,"local_capabilities",return_value=[]), patch.object(
                    engine,"call",return_value=stream):
                out=[]
                engine.chat("model",[user(question)],[],{"language":mode},out.append,threading.Event())
                self.assertEqual("".join(out),expected+" `தமிழ்`")


class SpeedTests(unittest.TestCase):
    def test_preload_is_local_and_empty(self):
        with patch.object(engine,"available",return_value=["local"]), patch.object(
                engine,"read_json",side_effect=[{},{"done":True}]) as read:
            engine.warm_model("local",threading.Event())
            body=read.call_args.args[1]
            self.assertEqual(body["messages"],[])
            self.assertEqual(body["keep_alive"],"10m")
            self.assertEqual(body["options"]["num_ctx"],4096)
        with patch.object(engine,"available",return_value=["local"]), patch.object(
                engine,"read_json",return_value={"remote_host":"cloud"}) as read:
            with self.assertRaises(engine.Problem):
                engine.warm_model("local",threading.Event())
            self.assertEqual(read.call_count,1)

    def test_mode_respects_thinking_and_temperature_overrides(self):
        for prefs,duration,temp in (({},"10m",0.25),({"fast":False},"2m",0.25),
                                    ({"think":True,"temperature":0.7},"2m",0.7)):
            stream=io.BytesIO(json.dumps({"message":{"content":"One"},"done":True}).encode())
            with patch.object(engine,"local_capabilities",return_value=["thinking"]), patch.object(
                    engine,"call",return_value=stream) as call:
                out=[]
                engine.chat("model",[user("Idhu enna?")],[],prefs,out.append,threading.Event())
                self.assertEqual("".join(out),"One")
                body=call.call_args.args[1]
                self.assertTrue(body["stream"])
                self.assertEqual(body["think"],bool(prefs.get("think")))
                self.assertEqual(body["options"]["temperature"],temp)
                self.assertEqual(body["keep_alive"],duration)
                self.assertNotIn("num_predict",body["options"])
