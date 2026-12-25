"""Stream Tamil prose in Latin letters while preserving literal code and links."""
from unicodedata import normalize

_VOWELS = dict(zip("அஆஇஈஉஊஎஏஐஒஓஔ", ("a","aa","i","ee","u","oo","e","e","ai","o","o","au")))
_MARKS = dict(zip("ாிீுூெேைொோௌ்", ("aa","i","ee","u","oo","e","e","ai","o","o","au","")))
_CONSONANTS = {
    "க":"k", "ங":"ng", "ச":"s", "ஞ":"nj", "ட":"t", "ண":"n",
    "த":"th", "ந":"n", "ப":"p", "ம":"m", "ய":"y", "ர":"r",
    "ல":"l", "வ":"v", "ழ":"zh", "ள":"l", "ற":"r", "ன":"n",
    "ஜ":"j", "ஷ":"sh", "ஶ":"sh", "ஸ":"s", "ஹ":"h",
}
_SOFT = {"க":"g", "ட":"d", "த":"dh"}
# Keep common conversational forms readable even if the model uses formal Tamil.
_COMMON = {
    "நீங்கள்":"neenga", "உங்கள்":"unga", "உங்களுக்கு":"ungalukku", "நீங்க":"neenga",
    "நாம்":"naama", "நாங்கள்":"naanga", "நான்":"naan", "உங்களுடைய":"ungaloda",
    "இதை":"idha", "இந்த":"indha", "அந்த":"andha", "அதை":"adha", "எந்த":"endha",
    "அதற்கு":"adhukku", "இதற்கு":"idhukku", "இது":"idhu", "அது":"adhu",
    "எப்படி":"eppadi", "எதற்கு":"edhukku", "ஏன்":"yen", "என்ன":"enna",
    "இப்போது":"ippo", "முதலில்":"mudhala", "பிறகு":"appuram", "அல்லது":"illanaa",
    "மற்றும்":"matrum", "மட்டும்":"mattum", "மீண்டும்":"marubadiyum", "ரொம்ப":"romba",
    "இருக்கிறது":"irukku", "உள்ளது":"irukku", "இல்லை":"illa", "இருந்தால்":"irundhaa",
    "வேண்டும்":"venum", "முடியும்":"mudiyum", "முடியாது":"mudiyaadhu", "தான்":"dhaan",
    "செய்ய":"seiya", "செய்து":"senju", "செய்தால்":"senjaa", "செய்யலாம்":"seiyalaam",
    "செய்யவும்":"pannunga", "செய்யுங்கள்":"pannunga", "பண்ணுங்கள்":"pannunga",
    "பாருங்கள்":"paarunga", "பார்க்கவும்":"paarunga", "பார்க்கலாம்":"paakkalaam",
    "கணினி":"computer", "கணினியில்":"computer-la", "கணினியின்":"computer-oda",
    "மடிக்கணினி":"laptop", "லாப்டாப்":"laptop", "கோப்பு":"file", "கோப்பை":"file-a",
    "நினைவகம்":"memory", "தரவு":"data", "தரவுகளை":"data-va", "பயன்படுத்தும்":"use panra",
    "பயன்படுத்தலாம்":"use pannalaam", "பயன்படுத்தி":"use panni", "உதாரணமாக":"udharanamaa",
    "வேகமாக":"vegamaa", "போன்ற":"maadhiri", "பற்றி":"pathi", "தவறு":"thappu",
    "மறுபடியும்":"marubadiyum", "தமிழ்":"Tamil", "வணக்கம்":"vanakkam",
    "தயவுசெய்து":"dhayavu senju", "வேண்டாம்":"venaam", "குறைவாக":"kuraivaa",
    "காரணம்":"kaaranam", "உள்ள":"irukkura", "அதிகமாக":"adhigamaa",
}


def romanize(word):
    word = normalize("NFC",word)
    if word in _COMMON:
        return _COMMON[word]
    result = []
    i = 0
    while i < len(word):
        c = word[i]
        prev = word[i-1] if i else ""
        before = word[i-2] if i > 1 else ""
        i += 1
        if c not in _CONSONANTS:
            result.append(_VOWELS.get(c, _MARKS.get(c, c)))
            continue
        sound = _CONSONANTS[c]
        if prev == "்":
            if (before,c) in (("ங","க"),("ஞ","ச")):
                sound = ""
            elif before == "ந" and c == "த":
                sound = "dh"
            elif before == "ண" and c == "ட":
                sound = "d"
            elif before == "ச" and c == "ச":
                result[-1], sound = "c", "ch"
            elif before == "ற" and c == "ற":
                result[-1], sound = "t", "r"
            elif before == "த" and c == "த":
                result[-1] = "t"
        elif prev and c in _SOFT and not (i < len(word) and word[i] == "்"):
            sound = _SOFT[c]
        vowel = "a"
        if i < len(word) and word[i] in _MARKS:
            vowel = _MARKS[word[i]]
            i += 1
        result.append(sound + vowel)
    return "".join(result)


class RomanStream:
    """Buffer one Tamil word across token boundaries. Forward ASCII immediately."""
    def __init__(self, emit):
        self.emit = emit
        self.word = ""
        self.ticks = self.code = 0
        self.prefix = ""
        self.link = False

    def feed(self, chunk):
        out = []
        for char in chunk:
            if char != "`" and self.ticks:
                if not self.code:
                    self.code = self.ticks
                elif self.code == self.ticks:
                    self.code = 0
                self.ticks = 0
            if char.isspace():
                self.prefix, self.link = "", False
            elif not self.link:
                self.prefix = (self.prefix + char)[-8:]
                self.link = self.prefix.endswith(("https://","http://","]("))
            if not self.code and not self.link and "ஂ" <= char <= "ௗ":
                self.word += char
                continue
            if self.word:
                out.append(romanize(self.word))
                self.word = ""
            if char == "`":
                self.ticks += 1
            out.append(char)
        if out:
            self.emit("".join(out))

    def finish(self):
        if self.word:
            self.emit(romanize(self.word))
            self.word = ""
