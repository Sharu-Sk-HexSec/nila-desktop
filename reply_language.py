"""Choose the reply style from the user's words, never from attached material."""
import re

LANGS = {
    "Auto": "Match the language of the question. Tamil in English letters is Tanglish.",
    "Tanglish": (
        "Reply in natural spoken Tamil typed in English letters (Tanglish). "
        "Use everyday Tamil grammar and short sentences. Address the user as neenga. "
        "Use normal English for technical terms. Avoid made-up endings and literal translations. "
        "Write explanations in Latin letters only. Preserve exact code, commands, errors and names. "
        "Use the requested language for a translation or document. "
        "The initial examples only illustrate writing style. Do not treat them as chat history."
    ),
    "English": "Reply in English.",
    "தமிழ்": "Reply in Tamil using Tamil script.",
}

# Skip quoted code and links before identifying the language of the actual request.
_SKIP = re.compile(r"```[\s\S]*?(?:```|$)|`[^`\n]*`|https?://\S+", re.I)
_TAMIL = re.compile(r"[\u0b80-\u0bff]")
_REQUEST = re.compile(
    r"\b(?:in |into |reply (?:in )?|use )(tanglish|tamil|english)\b"
    r"|\b(tanglish|tamil|english)[ -]+(?:la|le|language la)\b"
)
_SPOKEN = re.compile(
    r"\b(?:enna(?:ku|kku|kit[at]|nnu|nu|da|nga|thaan|va)?|ennoda|enak+u|yenda|endha|itha|idha|"
    r"[ehia]pp?(?:a)?di|ippudi|appudi|epdi|apdi|ipdi|enga|eppo|ippa|ippo|"
    r"ithu[a-z]*|idhu[a-z]*|athu[a-z]*|adhu[a-z]*|intha|indha|antha|andha|"
    r"yellum[a-z]*|ellum[a-z]*|iruk+[a-z]*|irundh[a-z]*|illa(?:i|ma|ye|ya)?|"
    r"seiy[a-z]*|seyya[a-z]*|senj[a-z]*|pann[a-z]*|panr[a-z]*|seir[a-z]*|soll[a-z]*|"
    r"mudiy[a-z]*|mudinj[a-z]*|ethuk[a-z]*|edhuk[a-z]*|puriy[a-z]*|theriy[a-z]*|"
    r"venum[a-z]*|vennum[a-z]*|venam|vennam|vera|aagala|romba|konjam|thaan|tanne|mattum|mathum|"
    r"pathi|patthi|patri|patti|vach[iu]|vechu|maadhiri|maathiri|marri|"
    r"aag[a-z]*|aguthu|agh[a-z]*|varu(?:thu|dhu|ma)|varal[a-z]*|vandh[a-z]*|"
    r"neenga|unga(?:l|lukku)?|unakku|ungalukku|naan|nalla|paak+[a-z]*|kudunga|kodu|kudu|"
    r"evlo|evvalavu|evl[oau]vhu|edhu|eth[a-z]*ku|seri|sariyaa|vanakkam)\b")
_FOLLOW_UP = re.compile(
    r"(?:ok(?:ay)?|mm(?: ok)?|hmm|yes|more|next|continue|example[s]?|one more|another example|"
    r"step \d+|go on|why|how|and then|done|/tool [\w .+-]+|[0-9]+)(?: please)?"
)


def detect(question):
    text = " ".join(_SKIP.sub(" ", question).casefold().split())
    if re.search(r"\btamil (?:in|using|with) (?:english|latin) letters\b", text):
        return "Tanglish"
    request = _REQUEST.search(text)
    if request:
        name = request.group(1) or request.group(2)
        return {"tanglish":"Tanglish", "tamil":"தமிழ்", "english":"English"}[name]
    if _TAMIL.search(text):
        return "தமிழ்"
    if _SPOKEN.search(text) or text.strip(" !?.") == "tanglish":
        return "Tanglish"
    if not text or _FOLLOW_UP.fullmatch(text.strip(" .,!?")):
        return None
    return "Auto"


def choose(setting, question, history=(), fallback="Auto"):
    if isinstance(setting, str) and setting in LANGS and setting != "Auto":
        return setting
    result = detect(question)
    if result is None:
        for turn in reversed(history[-8:]):
            if turn.get("role") == "user":
                result = detect(turn.get("text", ""))
                if result is not None:
                    break
    return fallback if result in (None, "Auto") else result


_STYLES = (
    ("Browser na enna?",
     "Website paakka neenga use panra app dhaan browser. Chrome-um Firefox-um adhukku rendu examples."),
    ("Install aagala. Enna seiradhu?",
     "Endha app install panna try panneenga? Terminal-la vandha error message-a appadiye anuppunga. "
     "Adha paathaa enna problem-nu solla mudiyum."),
    ("Python la list oda length epdi kandupidikkaradhu?",
     "List-la ethana items irukkunu therinjukka `len()` use pannalaam. "
     "Udharanamaa, `len([10, 20, 30])` kuduthaa `3` varum."),
)


def examples():
    return [{"role":role, "content":text} for question, answer in _STYLES
            for role, text in (("user", question), ("assistant", answer))]


def render_spoken(language, question, prefs):
    if language != "Tanglish" or prefs.get("style") == "Write":
        return False
    text = _SKIP.sub(" ", question.casefold())
    # An explicitly requested translation, transcription or quotation is content.
    return not re.search(
        r"\b(?:translate|translation|transcribe|verbatim|exactly|quote|lyrics|tamil script|"
        r"in (?:tamil|english)|(?:tamil|english)[ -]la|tamil letters|தமிழில்)\b", text)


def brief_prompt(language, spoken=False):
    style = LANGS[language]
    if spoken:
        return ("You are Nila. For this PC assume Kali Linux unless told otherwise. "
                "Answer the actual question directly in 1-2 short sentences. "
                "Write spoken Tamil in Tamil script with English tech terms for Tanglish display. "
                "Keep commands and code exact in backticks. Never claim PC access. "
                "பேசுற மாதிரி எளிமையா சொல்லுங்க. உதாரணம்: நீங்க ஒரு file-ஐ save பண்ணினா, "
                "அப்புறம் அதை மறுபடியும் திறந்து பாக்கலாம்.")
    if language == "Tanglish":
        style = "Use Tanglish for explanations. Keep requested language, script and literal text."
    return ("You are Nila. " + style +
            " Answer directly in one or two short sentences unless more is needed. "
            "Respect requested output languages. Keep code and errors exact. Never claim PC access.")


# Small, explicitly labelled reference for common beginner questions. Only
# complete definition requests qualify. Free-form questions stay with Ollama.
_TERMS = {
    "ram": "Neenga ippo use panra apps-ku thevaiyaana data-va konja neram vechukkura memory dhaan RAM. Laptop-a off panninaa RAM-la irundha data poidum. Save panna files appadiye irukkum.",
    "cpu": "Unga computer-la program kudukkura instructions-a execute panra part dhaan CPU. Udharanamaa, calculator-la rendu numbers-a koottumbodhu andha kanakka CPU podum.",
    "gpu": "Ore nerathula neraya kanakku poda mudiyura processor dhaan GPU. Game-la graphics kaattavum, AI model run pannavum idhu udhavum.",
    "ssd": "Unga files, apps, operating system ellaam save aagura storage device dhaan SSD. Laptop-a off panninaalum idhula save pannadhu irukkum.",
    "cache": "Adikkadi thevaippadura data-va marubadiyum seekiramaa edukka oru copy vechuppaanga. Adhaan cache. Oru website-a rendu thadava open pannumbodhu sila images udane vara idhu oru kaaranam.",
    "ip address": "Network-la oru device-kku data anuppa use panra address dhaan IP address. Unga phone-kum laptop-kum ore Wi-Fi-la kooda thanithani local IP address irukkum.",
    "dns": "Neenga browser-la oru website peru type pannumbodhu, adhukku enna IP address-nu kandupidikka DNS udhavum. Adhanaala ovvoru website-oda IP address-um neenga nyaabagam vechukka thevai illa.",
    "router": "Oru network-la irundhu innoru network-ku data anuppura device dhaan router. Veetla unga laptop internet-kku connect aaga router udhavum.",
    "switch": "Network switch ore local network-la irukkura devices-a connect pannum. Udharanamaa, office-la pala computers-um oru printer-um ore switch-la connect pannalaam.",
    "subnet mask": "Oru IPv4 address-la endha pagudhi network-a kurikkudhu, endha pagudhi device-a kurikkudhunu therinjukka subnet mask use pannuvom. 192.168.1.25-ku mask 255.255.255.0-na, network address 192.168.1.0.",
    "firewall": "Endha network traffic-a allow pannanum, edha block pannanum nu rules vechu mudivu panradhu dhaan firewall.",
    "api": "Oru app innoru app-kitta data kekkavum anuppavum use panra vazhi dhaan API. Udharanamaa, Nila unga kelviya Ollama-kku anuppi badhil vaangudhu.",
    "ollama": "Ollama use panni unga laptop-laye AI models-a download panni run pannalaam. Nila-la neenga kelvi kekkumbodhu, Ollama moolamaa neenga select panna model badhil kudukkum.",
    "ai model": "Neraya examples-la irundhu kathukitta oru program dhaan AI model. Nila-la neenga type panra kelvikku badhil ezhudhura Qwen oru AI model.",
    "llm": "LLM-na Large Language Model. Neraya text-a vechu train panniruppaanga. Neenga kelvi kettaa adhukku etha maadhiri badhil ezhudhum. Sila neram thappaavum sollalaam.",
    "token": "AI model oru sentence-a chinna chinna pagudhiyaa pirichu padikkum. Ovvoru pagudhiyum oru token. Oru vaarthaikku onnu illa adhukku mela tokens irukkalaam.",
    "github": "Git use panni neenga seira project-a online-la vechu manage panna GitHub udhavum. Vera yaaravadhu change panninaa enna maathinaanganu paakkalaam.",
    "python": "Python oru programming language. Files-a organize panna, chinna app uruvaakka, illa thirumba thirumba seira velaiya automate panna Python use pannalaam.",
    "terminal": "Command type panni unga computer-kku enna seiyanum nu solra idam dhaan terminal. Adhe window-la command-oda result-um theriyum.",
    "linux": "Linux oru kernel. Unga apps-um computer hardware-um serndhu velai seiya idhu udhavum. Kali Linux maadhiri operating systems indha kernel-a use pannudhu.",
    "wifi": "Cable illaama unga laptop-a local network-la connect panna Wi-Fi use pannalaam. Wi-Fi connect aanaalum sila neram internet velai seiyaama irukkalaam.",
}
_DEFINITION = re.compile(
    r"(?:what is (?:an? )?([a-z ]+)|([a-z ]+?) (?:naa? enna|enna|meaning enna|pathi sollu))"
    r"(?: simple(?: aa?| ah)? (?:sollu|explain pannu))?"
)


def definition(question):
    if len(question) > 100:
        return ""
    text = " ".join(re.sub(r"[.?!,\s-]+", " ", question.casefold()).split())
    match = _DEFINITION.fullmatch(text)
    if not match:
        return ""
    term = (match[1] or match[2]).replace("wi fi", "wifi")
    return _TERMS.get(term, "")
