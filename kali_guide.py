"""Read-only Kali package guide. No network, shell, user folders or tool execution."""
from dataclasses import dataclass, replace
from pathlib import Path
import json
import re

PACKAGE = re.compile(r"[a-z0-9][a-z0-9+.-]{0,135}")
COMMAND = re.compile(rb"^/(?:usr/)?s?bin/([A-Za-z0-9_][A-Za-z0-9_.+-]{0,90})$", re.M)
FIELDS = re.compile(r"^(Package|Status|Version|Description|Depends|Recommends|Section): (.*)$",re.M)
META = ("kali-tools-", "kali-linux-")
# These labels cover common names different from their Debian package name.
ALIASES = {"wire shark":"wireshark", "n map":"nmap", "tcp dump":"tcpdump",
           "exiftool":"libimage-exiftool-perl", "tshark":"tshark",
           "dig":"bind9-dnsutils", "nslookup":"bind9-dnsutils", "ss":"iproute2",
           "ifconfig":"net-tools", "ip":"iproute2", "netstat":"net-tools",
           "ping":"iputils-ping", "netcat":"netcat-openbsd", "nc":"netcat-openbsd",
           "strings":"binutils", "hexdump":"bsdextrautils", "rg":"ripgrep"}
# Local study notes supplement the original package descriptions, even without a model.
NOTES = {
    "wireshark": ("Inspect a saved packet capture visually. For example, follow a DNS question and its reply to understand a delay.",
                  "Save pannina network packets-ai screen-la paakkalaam. DNS kelvikkum reply-kum evlo neram aachunu purinjikka udhavum."),
    "tshark": ("Read packet captures in a terminal. It is a text-based counterpart to Wireshark.",
               "Wireshark maadhiri packet capture files-ai terminal-la text-aa padikka udhavum."),
    "tcpdump": ("Review network traffic as text. It can help explain the order of packets in a saved capture.",
                "Network packets endha order-la vandhuchunu text-aa paakka udhavum."),
    "nmap": ("An inventory tool for networks you administer. It helps compare known devices and services with your records.",
             "Neenga manage panra network-la irukkura devices, services pathina details-ai unga records-oda compare panna udhavum."),
    "exiftool": ("Read photo and document metadata. For instance, check whether a photo records a location before sharing it.",
                 "Photo share pannuradhukku munnaadi location details file-la save aagirukkaa nu paakka udhavum."),
    "dig": ("Look up DNS records. It helps explain how a name maps to an address.",
            "Website peyar eppadi IP address-oda connect aagudhunu DNS records moolama purinjikkalaam."),
    "ping": ("Check network reachability and round-trip delay. A missing reply can also mean traffic was filtered.",
             "Network-la reply varudha, evlo neram aagudhunu paakka udhavum. Reply varala-na filter-um kaaranamaa irukkalaam."),
    "curl": ("Transfer data using a URL. A typical use is reading a response from your own web service.",
             "URL moolama data anuppavum vaangavum udhavum. Unga web service enna reply tharudhunu paakkalaam."),
    "git": ("Track changes to files in a project and review earlier versions.",
            "Project files-la enna maatrangal senjomnu paakkavum pazhaya versions-ai compare pannavum udhavum."),
    "htop": ("View running processes, CPU time and memory use to understand a slow PC.",
             "PC slow-aa irukkumbodhu endha app CPU, RAM adhigamaa use pannudhunu kaattum."),
    "netstat": ("Summarize network connections and routing information on your computer.",
                "Unga PC-oda network connections-um routing details-um kaattum."),
    "ifconfig": ("Show network interface settings such as addresses on the local computer.",
                 "Unga PC-la irukkura network interfaces-oda address, settings-a paakka udhavum."),
    "ip": ("Inspect your computer's network addresses, interfaces and routing information.",
           "Unga PC-oda network address, interface, routing details-a purinjikka udhavum."),
}

def plain(value, limit=320):
    return " ".join("".join(c if c.isprintable() else " " for c in value).split())[:limit]

def key(s):
    return " ".join(s.casefold().split())

def language(setting, question=""):
    if setting != "Auto":
        return setting
    if re.search(r"[\u0b80-\u0bff]", question):
        return "தமிழ்"
    if re.search(r"\b(na|naa|enna|ennanu|athu|pathi|patti|patri|soll\w*|ethuk\w*|edhuk\w*|pann\w*|seiy\w*|iruk\w*|aag\w*|aguth\w*|eppadi|eppdi|hppdi|tanglish)\b",key(question)):
        return "Tanglish"
    return "English"

@dataclass(frozen=True)
class Tool:
    name: str
    package: str
    summary: str
    category: str
    version: str | None   # None = cannot verify, empty = absent in dpkg
    source: str

    def status(self, lang="English"):
        options = {
            "Tanglish":("Install aagirukku","dpkg-la install aagala","Install status theriyala"),
            "தமிழ்":("நிறுவப்பட்டுள்ளது","dpkg-ல் நிறுவப்படவில்லை","நிறுவல் நிலை தெரியவில்லை")
        }.get(lang, ("Installed","Not installed via dpkg","Install status unknown"))
        return options[2 if self.version is None else 0 if self.version else 1]

    def note(self, lang):
        choices=NOTES.get(key(self.name))
        return choices[lang=="Tanglish"] if choices and lang!="தமிழ்" else ""

    def reply(self, lang):
        # Escape package metadata before displaying it as Markdown.
        def safe(s):
            return re.sub(r"([\\\[\]*_<>" + chr(96) + r"~])", r"\\\1",s)
        version = " · "+safe(self.version) if self.version else ""
        package = "" if key(self.name)==self.package else " ("+safe(self.package)+")"
        heading = "**"+safe(self.name)+"**"+package+"  \n"+self.status(lang)+version
        detail = self.note(lang) or self.summary
        return heading+"\n\n"+safe(detail)+"\n\n*"+self.source+"*"

    def context(self):
        return {"name":self.name,"package":self.package,"summary":self.summary,
                "category":self.category,"status":self.status(),"version":self.version}

def _groups(row, groups):
    name=row.get("Package","")
    if not name.startswith(META):
        return
    group=name.split("-",2)[-1].replace("-"," ").title()
    for field in ("Depends","Recommends"):
        for dep in re.split(r"[,|]",row.get(field,"")):
            pkg=PACKAGE.match(dep.lstrip())
            if pkg and not pkg[0].startswith(META):
                groups.setdefault(pkg[0],group)

def _status(path):
    installed,groups={},{}
    try:
        content=path.read_text(encoding="utf-8",errors="replace")
    except OSError:
        return installed,groups,False
    valid=False
    for chunk in content.split("\n\n"):
        row=dict(FIELDS.findall(chunk))
        name=row.get("Package","")
        if not PACKAGE.fullmatch(name) or "Status" not in row:
            continue
        valid=True
        if not row["Status"].endswith(" ok installed"):
            continue
        installed[name]=(plain(row.get("Version",""),96) or "installed",
                         plain(row.get("Description","")),plain(row.get("Section",""),60))
        _groups(row,groups)
    return installed,groups,valid

def _menu(root):
    folders=[root/"usr/share/kali-menu/applications",root/"usr/share/applications"]
    for folder in folders:
        found=False
        for f in sorted(folder.glob("*.desktop")):
            try:
                if f.is_symlink():
                    continue
                with f.open("r",encoding="utf-8",errors="replace") as stream:
                    raw=stream.read(32768)
            except OSError:
                continue
            # Never interpret Exec, TryExec or any action section.
            entry=raw.partition("[Desktop Entry]")[2].split("\n[",1)[0]
            fields=dict(re.findall(r"^(Name|Comment|Categories|X-Kali-Package)=(.*)$",entry,re.M))
            pkg=fields.get("X-Kali-Package","").strip()
            name=plain(fields.get("Name",""),92)
            if not name or not PACKAGE.fullmatch(pkg) or pkg=="kali-menu":
                continue
            category=next((c[5:].replace("-"," ").title() for c in
                fields.get("Categories","").split(";") if c.startswith("kali-")), "Kali menu")
            found=True
            yield name,pkg,plain(fields.get("Comment","")),plain(category,64)
        if found:
            return

def _extra_groups(root,groups,stop):
    """Enrich non-installed entries from existing Kali package lists, if available."""
    try:
        import apt_pkg
    except ImportError:
        return {}
    labels={}
    for file in sorted((root/"var/lib/apt/lists").glob("*_dists_kali-*_binary-*_Packages")):
        if file.is_symlink():
            continue
        try:
            with file.open("rb") as f, apt_pkg.TagFile(f) as rows:
                for i,row in enumerate(rows):
                    if i%500==0 and stop and stop.is_set():
                        return {}
                    name=row.get("Package","")
                    if name.startswith(META):
                        _groups(row,groups)
                    elif name and name not in labels:
                        labels[name]=row.get("Description","").partition("\n")[0][:320]
        except (OSError, ValueError, SystemError, UnicodeError, AttributeError, TypeError):
            continue
    return {p:plain(labels[p]) for p in groups if p in labels}

def _commands(root, packages, stop):
    # Read only dpkg file manifests. Never open or run the programs they list.
    info=root/"var/lib/dpkg/info"
    for f in info.glob("*.list"):
        if stop and stop.is_set():
            return
        pkg=f.stem.partition(":")[0]
        if pkg not in packages or f.is_symlink():
            continue
        try:
            with f.open("rb") as stream:
                data=stream.read(4*1024*1024)
        except OSError:
            continue
        for raw in COMMAND.findall(data):
            yield raw.decode("ascii").casefold(), pkg

INTENT=re.compile(r"\b(tool[s]?|kali|linux|installed|install|version|package|utility|command|explain|describe|about|meaning|purpose|use[ds]?|what is|what does|difference|compare|vs|versus|enna\w*|edhuk\w*|ethuk\w*|iruk\w*|pathi|patri|patti|patthi|pann\w*|soll\w*|eppadi|eppdi|hppdi|seiy\w*)\b|என்ன|பற்றி|எதற்கு|பயன்|விளக்கு")
FOLLOW=re.compile(r"^(?:and |appo )?(?:it|its|this tool|that tool|what about it|what version|which version|is it|how does it|what does it|what is it|adhu|athu|athoda|adhoda|idhu|ithu|idhoda|ithoda|இது|அது)\b")
GENERIC=set("time find date test file make more less yes true false cat sort cut diff head tail echo history man top screen watch who help which simple code write tar ssh key free open check mail host link split env text zip type run start path list go tree word image terminal nano info sleep dir touch last login nano book search paste clear task prompt name view cp apt open chat tool version command system base add read patch compare edit vi new snap copy base64 convert try wc locale hostid users groups id whois notes plan systemd sshd ip python python3 java node ruby git curl".split())

COMMON_NAMES={"git","curl","ssh","whois","python3","htop","tcpdump","wireshark","nmap"}
COMPARE=re.compile(r"\b(?:compare|vs|versus|and|difference|between|rendum|rendukkum|kum)\b|&|மற்றும்")

class Index:
    def __init__(self, tools, packages, aliases, known=True, complete=True):
        self.tools=tuple(sorted(tools,key=lambda t:(key(t.name),t.package)))
        self.packages=packages
        self.known=known
        self.complete=complete
        self.installed=sum(bool(t.version) for t in tools)
        self.by_name=dict(packages)
        for name,pkg in aliases.items():
            if pkg in packages and name not in self.by_name:
                self.by_name[name]=replace(packages[pkg],name=name)
        for t in self.tools:
            k=key(t.name)
            if k not in self.by_name or t.version or not self.by_name[k].version:
                self.by_name[k]=t
            self.by_name.setdefault(t.package,t)
        for alias,canonical in ALIASES.items():
            t=self.by_name.get(canonical)
            if t and alias not in self.by_name:
                self.by_name[alias]=t if " " in alias else replace(t,name=alias)
        self.qualified={}
        for t in (*self.tools, *self.packages.values()):
            if self.by_name[key(t.name)].package!=t.package:
                self.qualified[key(t.name)+" ("+t.package+")"]=t
        self.tool_keys={k for t in self.tools for k in (key(t.name), t.package)}
        self.search_rows=[(t,key(" ".join((t.name,t.package,t.category,t.summary)))) for t in self.tools]

    def search(self, phrase="", group=0):
        q=key(phrase)
        if group==3:
            candidates=[(t,key(name+" "+t.summary)) for name,t in self.packages.items()]
        else:
            candidates=self.search_rows
        out=[]
        direct=self.packages.get(q) if group==3 else self.by_name.get(q)
        def include(t):
            return group in (0,3) or (group==1 and bool(t.version)) or (group==2 and t.version=="")
        if q and direct and include(direct) and (group!=3 or direct.version):
            out.append(direct)
        for t,text in candidates:
            if q and q not in text and not all(word in text for word in q.split()):
                continue
            if include(t) and (not out or t!=out[0]):
                out.append(t)
        if q:
            out.sort(key=lambda t:(t!=direct,not key(t.name).startswith(q),not t.version,key(t.name)))
        return out

    def query_name(self,tool):
        # A command and a package can share a display name but have different installation states.
        full=tool.name+" ("+tool.package+")"
        return full if key(full) in self.qualified else tool.name

    def match(self,question,explicit=False):
        text=key(question).strip(" ?!,:;\"'"+chr(96))
        explicit=explicit or text.startswith("/tool ")
        text=text.removeprefix("/tool ").strip().rstrip(".")
        for full,record in self.qualified.items():
            if text==full or text.startswith(full+" "):
                return [record]
        if text in self.by_name and (explicit or text in COMMON_NAMES or text not in GENERIC and len(text)>2):
            return [self.by_name[text]]
        text=re.sub(r"-(?:na|la|a|oda|nu|ku|ah|um|kum)\b", " ",text)
        if not explicit and not INTENT.search(text):
            return []
        named=re.fullmatch(
            r"(?:(?:tell me )?about|what is|what does|explain|describe) (.+?)(?: do| used for)?",text)
        if not named:
            named=re.fullmatch(r"(.+?) (?:pathi|patti|patthi|patri|na|naa|ethukku|edhukku|பற்றி|என்ன)\b.*", text)
        if named:
            name=named[1].strip()
            if name in self.by_name and (explicit or name not in GENERIC or name in COMMON_NAMES):
                return [self.by_name[name]]
        words=re.findall(r"[a-z0-9_][a-z0-9_.+-]*",text[:1600])
        compare=bool(COMPARE.search(text))
        obvious=bool(re.search(r"\b(?:kali|tool|linux|installed|package|command)\b",text))
        found=[]
        for i in range(len(words)):
            for size in range(min(3,len(words)-i),0,-1):
                part=" ".join(words[i:i+size]).strip(".")
                t=self.by_name.get(part)
                if not t:
                    continue
                if part not in COMMON_NAMES and (part in GENERIC or len(part)<3):
                    qualifier=words[i+size:i+size+1]
                    if not (explicit and i==0 or qualifier and qualifier[0] in
                            {"tool","command","package","installed","version","pathi","patri","patti"}):
                        continue
                if not (explicit or obvious or part in self.tool_keys or part in ALIASES or
                        part in NOTES or part in COMMON_NAMES):
                    continue
                if t not in found:
                    found.append(t)
                break
            if len(found)==2 or (found and not compare):
                break
        return found

    def resolve(self, question, turns=(), explicit=False):
        found=self.match(question,explicit)
        if not found and FOLLOW.match(key(question)) and (explicit or INTENT.search(key(question)) or len(question.split())<=3):
            for turn in reversed(turns[-6:]):
                if turn["role"]=="user":
                    found=self.match(turn["text"],turn.get("mode")=="Kali")
                    if found or not FOLLOW.match(key(turn["text"])):
                        break
        return found

def scan(root=Path("/"),stop=None,partial=None):
    root=Path(root)
    installed,groups,known=_status(root/"var/lib/dpkg/status")
    menu=list(_menu(root))

    def build(labels,aliases,complete):
        def version(pkg):
            if pkg in installed:
                return installed[pkg][0]
            return "" if known else None
        packages={}
        for pkg,(ver,summary,section) in sorted(installed.items()):
            packages[pkg]=Tool(pkg,pkg,summary or "No local description available.",
                               groups.get(pkg) or section or "System package",ver,"dpkg")
        tools={}
        represented=set()
        for name,pkg,comment,category in menu:
            tool=Tool(name,pkg,comment or (packages[pkg].summary if pkg in packages else labels.get(pkg)) or
                      "No local description available.",category,version(pkg),"Kali menu + dpkg" if known else "Kali menu")
            tools[(key(name),pkg)]=tool
            represented.add(pkg)
        for pkg,group in groups.items():
            if pkg in represented or pkg.startswith(("kali-","libc6")):
                continue
            if pkg in packages:
                tools[(pkg,pkg)]=packages[pkg]
            elif labels.get(pkg):
                tools[(pkg,pkg)]=Tool(pkg,pkg,labels[pkg],group,version(pkg),"Local APT index + dpkg" if known else "Local APT index")
        return Index(list(tools.values()),packages,aliases,known,complete)

    if partial:
        partial(build({}, {}, False))
    if stop and stop.is_set():
        return None
    labels=_extra_groups(root,groups,stop)
    if partial and not (stop and stop.is_set()):
        partial(build(labels,{},False))
    aliases={}
    for cmd,pkg in _commands(root,installed,stop):
        aliases.setdefault(cmd,pkg)
    if stop and stop.is_set():
        return None
    return build(labels,aliases,True)

def prompt_data(tools):
    return json.dumps([tool.context() for tool in tools[:2]], ensure_ascii=False)
