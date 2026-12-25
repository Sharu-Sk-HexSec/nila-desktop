#!/usr/bin/env python3
"""Nila • a single-owner desktop app for Kali Linux."""
import copy
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import webbrowser

from PyQt6.QtCore import Qt, QTimer, QUrl, QObject, pyqtSignal, QSize
from PyQt6.QtGui import (QPainter, QDesktopServices, QFont, QKeySequence, QPixmap,
                         QShortcut, QTextCursor, QTextDocument, QPdfWriter)
from PyQt6.QtWidgets import (QApplication, QCheckBox, QComboBox, QDialog, QFileDialog, QFrame,
    QInputDialog, QLabel, QLineEdit, QMainWindow, QMenu, QMessageBox, QPlainTextEdit,
    QPushButton, QSizePolicy, QTextBrowser, QWidget)
from engine import HOME, SMALL, VISION, LANGS, STYLES, Problem
import engine
import kali_guide
from guide_view import GuideDialog
from coding_view import CodingDialog
from setup_view import SetupDialog
import vault
from look import (C, LEFT, RIGHT, TOP, INK, SUN, PAPER, MUTED, EXPAND, QSS, Scene, mark,
                  box, frame, label, btn, icon, shadow, scroll, clear, dialog)

ROOT = Path(__file__).resolve().parent


class Job(QObject):
    progress = pyqtSignal(object)
    finished = pyqtSignal(object,object)

    def __init__(self, parent, func):
        super().__init__(parent)
        self.stop = threading.Event()
        self.func = func

    def start(self):
        def run():
            result = error = None
            try:
                result = self.func(self.progress.emit, self.stop)
            except Problem as ex:
                error = str(ex)
            except Exception as ex:
                error = "Could not finish this operation (" + type(ex).__name__ + "). Check your settings and try again."
            try:
                self.finished.emit(result, error)
            except RuntimeError:
                pass
        threading.Thread(target=run, daemon=True).start()
        return self


class Editor(QPlainTextEdit):
    send = pyqtSignal()
    photo = pyqtSignal(object)

    def keyPressEvent(self,e):
        if e.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not e.modifiers() & Qt.KeyboardModifier.ShiftModifier:
            self.send.emit()
        else:
            super().keyPressEvent(e)

    def insertFromMimeData(self,source):
        if source.hasImage() or source.hasUrls():
            self.photo.emit(source)
        else:
            super().insertFromMimeData(source)


class LocalDocument(QTextDocument):
    def loadResource(self,kind,url):
        return None


class Markdown(QTextBrowser):
    """Render GitHub markdown without fetching remote images, styles or links."""
    def __init__(self,text):
        super().__init__()
        self.setOpenLinks(False)
        self.setOpenExternalLinks(False)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setFont(QFont("Lato",12))
        self.document().setDocumentMargin(2)
        self.setMinimumWidth(90)
        self.setSizePolicy(EXPAND,QSizePolicy.Policy.Fixed)
        self.document().documentLayout().documentSizeChanged.connect(self.fit)
        self.anchorClicked.connect(open_link)
        self.setMarkdown(text)

    def loadResource(self,kind,url):
        return None

    def fit(self,*args):
        self.setFixedHeight(max(26, int(self.document().size().height()+7)))

    def resizeEvent(self,ev):
        super().resizeEvent(ev)
        self.document().setTextWidth(self.viewport().width())
        self.fit()


def open_link(url):
    if url.scheme()=="https" and url.host():
        if QMessageBox.question(None,"Open website?", "Open this link in your browser?\n"+url.toString()[:350]) == QMessageBox.StandardButton.Yes:
            QDesktopServices.openUrl(url)


def line():
    return frame("line")[0]


class Select(QComboBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        painter=QPainter(self)
        icon("chevron",INK,18).paint(painter,self.width()-27,(self.height()-18)//2,18,18)
        painter.end()


def combo(options,current):
    w=Select()
    w.addItems(list(options))
    w.setCurrentText(current)
    return w


def clipped(t,n=25):
    return t if len(t)<=n else t[:n-1].rstrip()+"…"


def save_content(parent,title,name,data):
    path,_=QFileDialog.getSaveFileName(parent,title,str(Path.home()/name))
    if not path:
        return
    try:
        Path(path).write_bytes(data if isinstance(data,bytes) else data.encode())
    except OSError:
        QMessageBox.warning(parent,"File error","Could not write to the selected location.")


def brand(compact=False):
    bar,b=frame("plain","h",0,8)
    b.addWidget(mark("moon",34 if compact else 44))
    b.addWidget(label("Nila",33 if compact else 42,INK,True,True))
    return bar


class Login(Scene):
    def __init__(self, app):
        super().__init__(True)
        self.app=app
        self.job=None
        self.link=None
        outer=box("v",self,(44,28,44,30))
        row=box("h")
        row.addWidget(brand())
        row.addStretch()
        outer.addLayout(row)
        outer.addStretch(9)
        mid=box("h")
        mid.addStretch(12)
        card,l=frame("glass","v",(35,38,35,33),14)
        card.setFixedWidth(415)
        shadow(card,56,34,16)
        hello=box("h")
        hello.addWidget(mark("moon",46))
        hello.addStretch()
        hello.addWidget(mark("lock",17,MUTED))
        hello.addWidget(label("   Private access",14,MUTED,True))
        l.addLayout(hello)
        l.addSpacing(8)
        l.addWidget(label("Vanakkam, Sharu",39,INK,False,True))
        self.msg=label("Sign in to open your personal AI workspace and pick up your saved chats.",16,MUTED,False,False,True)
        self.msg.setMinimumHeight(51)
        l.addWidget(self.msg)
        l.addSpacing(7)
        self.start=btn("   Continue with Google","google",self.enter,"primary",size=22)
        self.start.setFixedHeight(52)
        l.addWidget(self.start)
        self.reopen=btn("Open sign-in page again","arrow",self.reopen_login)
        self.reopen.hide()
        l.addWidget(self.reopen)
        l.addSpacing(4)
        sep=box("h",gap=7)
        sep.addWidget(mark("model",17,MUTED))
        sep.addWidget(label("Local AI with Ollama",14,MUTED))
        sep.addStretch()
        sep.addWidget(label("Nila  1.0",13,MUTED))
        l.addLayout(sep)
        mid.addWidget(card)
        mid.addStretch(2)
        outer.addLayout(mid)
        outer.addStretch(12)

    def reopen_login(self):
        if self.link:
            webbrowser.open(self.link)

    def enter(self):
        if self.job:
            self.job.stop.set()
            self.job=None
            self.reopen.hide()
            self.msg.setText("Sign-in cancelled. Your workspace is locked.")
            self.start.setText("   Continue with Google")
            return
        self.msg.setText("Finish Google sign-in in your browser. This window will unlock automatically.")
        self.start.setText("   Cancel sign-in")
        def update(t):
            if self.job != task:
                return
            if t.startswith("http://localhost:"):
                self.link=t
                self.reopen.show()
            else:
                self.msg.setText(t)
                if "Opening" in t:
                    self.reopen.hide()
        def finish(result,err):
            if self.job != task:
                return
            self.job=None
            self.reopen.hide()
            self.start.setText("   Continue with Google")
            if err:
                self.msg.setText(err)
            elif result:
                self.app.unlock(*result)
        task=Job(self,vault.sign_in)
        self.job=task
        task.progress.connect(update)
        task.finished.connect(finish)
        task.start()


class Workspace(Scene):
    def __init__(self, app, account, data):
        super().__init__()
        self.app,self.account,self.data=app,account,data
        self.prefs=data["settings"]
        self.jobs=set()
        self.busy=self.syncjob=self.audio=self.recorder=self.tmp=self.download=None
        self.warming=None
        self.renewing=self.closed=False
        self.attach=[]
        self.files={}
        self.attach_version=0
        self.pics={}
        self.models=[]
        self.agent_folders=[]
        self.agent_name="claude"
        self.agent_model=""
        self.agent_view=None
        self.setup_view=None
        self.kali_index=self.kali_job=self.kali_view=self.kali_stamp=None
        self.kali_error=None
        self.kali_timer=QTimer(self)
        self.kali_timer.timeout.connect(self.check_packages)
        self.kali_timer.start(60000)
        self.mode="chat"
        self.current=self.project=None
        self.temporary=False
        self.autosave=QTimer(self)
        self.autosave.setSingleShot(True)
        self.autosave.timeout.connect(self.sync)
        self.session=QTimer(self)
        self.session.timeout.connect(self.check_session)
        self.session.start(15000)
        self.setAcceptDrops(True)
        main=box("h",self)
        self.side,s=frame("side","v",(17,21,17,18),10)
        self.side.setFixedWidth(250)
        main.addWidget(self.side)
        head=box("h",margins=(6,0,0,12))
        head.addWidget(brand(True))
        head.addStretch()
        head.addWidget(btn(name="panel",slot=self.collapse,tip="Hide sidebar  Ctrl+B"))
        s.addLayout(head)
        s.addWidget(btn("   New chat","plus",self.new,"primary","Ctrl+N",19))
        self.find=QLineEdit()
        self.find.setObjectName("find")
        self.find.setPlaceholderText("Search chats")
        self.find.addAction(icon("search",MUTED),QLineEdit.ActionPosition.LeadingPosition)
        self.find.textChanged.connect(self.list_chats)
        s.addWidget(self.find)
        projects=box("h",margins=(6,6,0,0))
        projects.addWidget(label("Projects",14,MUTED,True))
        projects.addStretch()
        projects.addWidget(btn(name="plus",slot=self.add_project,tip="Create project"))
        s.addLayout(projects)
        self.projects=combo(["All chats"]+data["projects"],"All chats")
        self.projects.currentIndexChanged.connect(self.filter_project)
        s.addWidget(self.projects)
        s.addSpacing(6)
        s.addWidget(line())
        history, self.recent=scroll()
        self.recent.setSpacing(2)
        history.setMinimumHeight(65)
        s.addWidget(history,1)
        s.addWidget(line())
        self.agent_button=btn("   Coding agents","code",self.coding_agents,"nav","Projects and coding tools  Ctrl+Shift+A")
        s.addWidget(self.agent_button)
        self.kali_button=btn("   Kali tools","book",self.kali_tools,"nav","Browse local tools  Ctrl+Shift+K")
        s.addWidget(self.kali_button)
        s.addWidget(btn("   Models && tools","model",self.model_dialog,"nav"))
        foot=box("h",gap=8)
        avatar=label("SK",14,PAPER,True)
        avatar.setAlignment(C)
        avatar.setFixedSize(37,37)
        avatar.setStyleSheet("background:#2D493B;color:#F3EADB;border-radius:18px;")
        foot.addWidget(avatar)
        nm=box("v",gap=2)
        nm.addWidget(label("Sharu",15,INK,True))
        self.backup=label("Private space",12,MUTED)
        nm.addWidget(self.backup)
        foot.addLayout(nm,1)
        foot.addWidget(btn(name="gear",slot=self.settings,tip="Settings & memory"))
        foot.addWidget(btn(name="logout",slot=self.logout,tip="Lock and sign out"))
        s.addLayout(foot)
        panel=box("v",margins=(22,18,22,15),gap=8)
        main.addLayout(panel,1)
        top=box("h",gap=7)
        self.expand=btn(name="panel",slot=self.collapse,tip="Show sidebar  Ctrl+B")
        self.expand.hide()
        top.addWidget(self.expand)
        self.modelbutton=btn("  Checking Ollama…","model",self.model_dialog,"soft","Select or download a local model")
        top.addWidget(self.modelbutton)
        top.addStretch()
        self.tempbutton=btn("  Temporary","clock",self.toggle_temp,"clear","Start a chat without history or memory")
        self.tempbutton.setCheckable(True)
        top.addWidget(self.tempbutton)
        top.addWidget(btn(name="note",slot=self.notes,tip="Open writing canvas"))
        top.addWidget(btn(name="more",slot=self.chat_menu,tip="Chat actions"))
        panel.addLayout(top)
        self.message=label("",14,INK,False,False,True)
        self.message.setAlignment(C)
        self.message.setStyleSheet("background:rgba(255,216,187,212);border-radius:10px;padding:8px;")
        self.message.hide()
        panel.addWidget(self.message)
        self.toast_timer=QTimer(self)
        self.toast_timer.setSingleShot(True)
        self.toast_timer.timeout.connect(self.message.hide)
        wrapper=box("h")
        panel.addLayout(wrapper,1)
        self.middle=QWidget()
        self.middle.setMaximumWidth(818)
        self.middle.setSizePolicy(EXPAND,EXPAND)
        wrapper.addWidget(self.middle)
        center=box("v",self.middle,gap=13)
        self.feed,self.messages=scroll()
        self.messages.setSpacing(16)
        self.messages.setContentsMargins(6,12,11,10)
        center.addWidget(self.feed,1)
        self.hero,h=frame("plain","v",0,9)
        h.addStretch(2)
        h.addWidget(mark("moon",62),0,C)
        self.greeting=label("Vanakkam, Sharu",46,INK,False,True)
        self.greeting.setAlignment(C)
        h.addWidget(self.greeting)
        self.sub=label("What would you like to work on?",17,MUTED)
        self.sub.setAlignment(C)
        h.addWidget(self.sub)
        h.addSpacing(13)
        center.addWidget(self.hero,3)
        self.composer,cmp=frame("compose","v",(15,15,15,12),9)
        shadow(self.composer,32,23,8)
        self.chips=box("h",gap=5)
        cmp.addLayout(self.chips)
        self.prompt=Editor()
        self.prompt.setObjectName("prompt")
        self.prompt.setTabChangesFocus(True)
        self.prompt.setPlaceholderText("Ask Nila anything…")
        self.prompt.setFixedHeight(62)
        self.prompt.textChanged.connect(self.resize_prompt)
        self.prompt.send.connect(self.send)
        self.prompt.photo.connect(self.paste)
        cmp.addWidget(self.prompt)
        tools=box("h",gap=5)
        self.add=btn(name="attach",slot=self.browse,tip="Attach a photo, PDF, notes or spreadsheet",size=20)
        tools.addWidget(self.add)
        self.modebtn=btn("  Chat  ▾","chat",self.modes,"soft","Choose a task")
        tools.addWidget(self.modebtn)
        self.web=btn(" Web","web",self.switch_web,"clear","Search the web for this question")
        self.web.setCheckable(True)
        tools.addWidget(self.web)
        tools.addStretch()
        self.lang=btn(self.prefs.get("language","Auto")+"  ▾",None,self.languages,"clear","Reply language")
        tools.addWidget(self.lang)
        self.mic=btn(name="mic",slot=self.microphone,tip="Dictate with local Whisper",size=20)
        tools.addWidget(self.mic)
        self.sendbtn=btn(name="send",slot=self.send,kind="go",tip="Send  Enter",size=22)
        self.sendbtn.setFixedSize(40,40)
        tools.addWidget(self.sendbtn)
        cmp.addLayout(tools)
        center.addWidget(self.composer)
        self.quick,q=frame("plain","v",0,8)
        row=box("h",gap=9)
        for text,ic,action in [
            ("Study","book",lambda:self.select_mode("Study")),
            ("Write code","code",lambda:self.select_mode("Code")),
            ("Summarize","note",self.summarize),
            ("Create image","image",lambda:self.select_mode("image"))]:
            bt=btn("  "+text,ic,action,"tile",size=19)
            bt.setMinimumHeight(47)
            bt.setSizePolicy(EXPAND,QSizePolicy.Policy.Fixed)
            row.addWidget(bt,1)
        q.addLayout(row)
        q.addStretch(1)
        center.addWidget(self.quick,2)
        hint=label("Check important answers.    Enter to send   ·   Shift + Enter for a new line",13,MUTED)
        hint.setAlignment(C)
        panel.addWidget(hint)
        for seq,action in [("Ctrl+N",self.new),("Ctrl+B",self.collapse),("Ctrl+K",self.focus_search),
                           ("Ctrl+Shift+A",self.coding_agents),("Ctrl+Shift+K",self.kali_tools),
                           ("Ctrl+O",self.browse),("Ctrl+,",self.settings),("Escape",self.cancel)]:
            QShortcut(QKeySequence(seq),self,activated=action)
        self.new()
        def notice(error):
            if error and not self.data["chats"]:
                self.toast("For one-click setup, open Coding agents and choose Install All.",12000)
            elif not self.models and not self.data["chats"]:
                self.toast("Open Get a model, then choose qwen3:1.7b to start chatting.",12000)
        self.refresh(notice)
        self.scan_kali()
        if self.account.pending:
            self.autosave.start(250)
        else:
            self.backup.setText("Synced")

    def work(self,func,done,progress=None):
        task=Job(self,func)
        self.jobs.add(task)
        if progress:
            task.progress.connect(lambda t:progress(t) if not self.closed and not task.stop.is_set() else None)
        def complete(value,error):
            self.jobs.discard(task)
            if not self.closed:
                done(value,error)
            task.deleteLater()
        task.finished.connect(complete)
        return task.start()

    def toast(self,t,ms=6000):
        self.message.setText(t)
        self.message.show()
        self.toast_timer.start(ms)

    @staticmethod
    def package_stamp():
        try:
            return tuple(Path(p).stat().st_mtime_ns for p in ("/var/lib/dpkg/status","/var/lib/apt/lists"))
        except OSError:
            try:
                return (Path("/var/lib/dpkg/status").stat().st_mtime_ns,)
            except OSError:
                return ()

    def check_packages(self):
        if not self.closed and not self.kali_job and self.package_stamp()!=self.kali_stamp:
            self.scan_kali()

    def scan_kali(self):
        if self.closed or self.kali_job:
            return
        self.kali_stamp=self.package_stamp()
        self.kali_error=None
        def update(index):
            if index is not None:
                self.kali_index=index
            if self.kali_view:
                self.kali_view.update_index(self.kali_index,bool(self.kali_job),self.kali_error)
        def finished(index,error):
            self.kali_job=None
            self.kali_error=error
            update(index)
        self.kali_job=self.work(lambda emit,stop:kali_guide.scan(stop=stop,partial=emit),finished,update)
        update(None)

    def install_tools(self):
        if self.closed:
            return
        if self.account.expiry<=time.time():
            return self.check_session()
        if not self.setup_view:
            self.setup_view=SetupDialog(self)
        if not self.setup_view.isVisible():
            self.setup_view.present()

    def coding_agents(self):
        if self.closed or self.agent_view:
            return
        if self.account.expiry<=time.time():
            return self.check_session()
        if self.busy or self.recorder or not self.mic.isEnabled():
            return self.toast("Finish the current reply or dictation first.")
        d=self.agent_view=CodingDialog(self,combo)
        d.exec()
        self.agent_view=None
        d.deleteLater()
        if not self.closed:
            self.prompt.setFocus()

    def kali_tools(self,group=0):
        if self.closed or self.kali_view:
            return
        self.check_packages()
        d=self.kali_view=GuideDialog(self,combo,group)
        d.update_index(self.kali_index,bool(self.kali_job),self.kali_error)
        d.exec()
        self.kali_view=None
        tool=d.picked
        d.deleteLater()
        if not tool or self.closed:
            return
        if self.busy or self.recorder or not self.mic.isEnabled():
            return self.toast("Finish the current reply or dictation first.")
        if self.attach:
            return self.toast("Remove the attachments or start a new chat to ask about a tool.")
        self.web.setChecked(False)
        self.select_mode("Kali")
        name=d.index.query_name(tool)
        if self.prompt.toPlainText().strip():
            self.prompt.insertPlainText(" "+name+" ")
        else:
            self.prompt.setPlainText("/tool "+name)
            self.prompt.moveCursor(QTextCursor.MoveOperation.End)
        self.prompt.setFocus()

    def check_session(self):
        if self.closed:
            return
        if time.time() >= self.account.expiry:
            self.app.lock("Session expired. Sign in again to continue.")
        elif self.account.expiry-time.time()<280 and not self.renewing:
            self.renewing=True
            def renewed(value,error):
                self.renewing=False
                if error:
                    self.toast("Reconnect to refresh your sign-in. Nila will lock when this session expires.")
            self.work(lambda *_:self.account.renew(),renewed)

    def save(self):
        if self.closed:
            return
        try:
            self.account.save(self.data)
            self.backup.setText("Saving…")
            self.autosave.start(1150)
        except OSError:
            self.toast("Local save failed. Check disk space and permissions.",15000)

    def sync(self):
        if self.closed or self.syncjob or not self.account.pending:
            return
        rev=self.account.revision
        payload=self.account.encode(self.data)
        def complete(result,error):
            self.syncjob=None
            if error:
                self.backup.setText("Saved locally")
                self.toast(error,12000)
                return
            self.account.etag,version=result
            pending=self.account.revision!=version
            try:
                self.account.save(self.data,pending)
            except OSError:
                self.toast("Cloud copy saved. Local write failed.")
            self.backup.setText("Saving…" if pending else "Synced")
            if pending:
                self.autosave.start(400)
        self.syncjob=self.work(lambda *_:self.account.push(payload,rev),complete)

    def collapse(self):
        self.side.setVisible(self.side.isHidden())
        self.expand.setVisible(self.side.isHidden())

    def focus_search(self):
        if self.side.isHidden():
            self.collapse()
        self.find.setFocus()
        self.find.selectAll()

    def add_project(self):
        title,ok=QInputDialog.getText(self,"New project","Project name")
        name=title.strip()[:45]
        if ok and name and name not in self.data["projects"]+["All chats"]:
            self.data["projects"].append(name)
            self.projects.addItem(name)
            self.projects.setCurrentText(name)
            self.save()

    def filter_project(self):
        self.project=self.projects.currentText() if self.projects.currentIndex() else None
        self.list_chats()
        if not self.busy:
            self.new()

    def list_chats(self):
        clear(self.recent)
        search=self.find.text().casefold().strip()
        items=sorted(self.data["chats"].items(),key=lambda p:(p[1].get("pin",False),p[1]["time"]),reverse=True)
        last=""
        for cid,chat in items:
            if self.project and chat.get("project")!=self.project:
                continue
            if search and search not in (chat["title"]+" "+" ".join(turn["text"] for turn in chat["turns"])).casefold():
                continue
            group="Pinned" if chat.get("pin") else "Recent"
            if group!=last:
                self.recent.addWidget(label("  "+group,14,MUTED,True))
                last=group
            row=box("h",gap=0)
            b=btn("  "+clipped(chat["title"],19),"pin" if chat.get("pin") else "chat",
                  lambda k=cid:self.open_chat(k),"selected" if cid==self.current else "nav",chat["title"],16)
            b.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
            row.addWidget(b,1)
            row.addWidget(btn(name="more",slot=lambda k=cid:self.chat_menu(k),tip="Chat actions",size=16))
            self.recent.addLayout(row)
        if not last:
            self.recent.addWidget(label("  Recent",14,MUTED,True))
            self.recent.addSpacing(9)
            self.recent.addWidget(label("  No matches" if search else "  No saved chats yet",14,MUTED))

    def new(self):
        if self.busy or self.recorder or not self.mic.isEnabled():
            self.toast("Finish the current reply or dictation first.")
            return
        self.current=None
        if self.temporary:
            self.pics.clear()
            for turn in self.convo["turns"]:
                self.files.pop(turn.get("id"),None)
        self.attach_version+=1
        self.temporary=False
        self.tempbutton.setChecked(False)
        self.convo={"title":"New chat","project":self.project,"turns":[],"time":time.time(),"note":""}
        self.attach=[]
        self.prompt.clear()
        self.web.setChecked(False)
        self.select_mode("General")
        self.display_chat()

    def toggle_temp(self):
        if self.busy or self.recorder or not self.mic.isEnabled():
            self.tempbutton.setChecked(self.temporary)
            return
        active=self.tempbutton.isChecked()
        self.new()
        self.temporary=active
        self.tempbutton.setChecked(active)
        self.display_chat()

    def open_chat(self,cid):
        if self.busy or self.recorder or not self.mic.isEnabled():
            return self.toast("Stop the current reply before switching chats.")
        self.new()
        self.current=cid
        self.convo=self.data["chats"][cid]
        self.display_chat()

    def resize_prompt(self):
        lines=max(self.prompt.document().blockCount(),self.prompt.document().size().height())
        self.prompt.setFixedHeight(int(min(155,max(52,lines*24+16))))

    def modes(self):
        m=QMenu(self)
        for name,ic,title in [("General","chat","Chat"),("Kali","book","Kali tools"),("Study","book","Study with me"),("Write","edit","Writing"),
                              ("Code","code","Coding"),("Plan","note","Make a plan"),("image","image","Create an image · ComfyUI")]:
            m.addAction(icon(ic),title,lambda checked=False,k=name:self.select_mode(k))
        m.exec(self.modebtn.mapToGlobal(self.modebtn.rect().bottomLeft()))

    def select_mode(self,value):
        self.mode=value
        name={"General":"Chat","image":"Image"}.get(value,value)
        self.modebtn.setText("  "+name+"  ▾")
        self.modebtn.setIcon(icon({"Kali":"book","Study":"book","Code":"code","Plan":"note","Write":"edit","image":"image"}.get(value,"chat")))
        self.prompt.setPlaceholderText({"Kali":"Ask about a local tool, or type /tools to browse…","Study":"What topic should we learn together?","Write":"What are we writing today?",
            "Code":"Describe your coding task or paste a snippet…","Plan":"What goal should we plan for?",
            "image":"Describe an image in English for local ComfyUI…"}.get(value,"Ask Nila anything…"))
        self.web.setEnabled(value not in ("image","Kali"))
        if value=="Kali":
            self.web.setChecked(False)
        self.add.setEnabled(value not in ("image","Kali"))
        if value=="image":
            self.web.setChecked(False)
            self.toast("Image mode uses local ComfyUI and an SD 1.5 checkpoint. It can be slow on CPU.",8500)
        self.prompt.setFocus()

    def languages(self):
        m=QMenu(self)
        for name in LANGS:
            m.addAction(name,lambda checked=False,n=name:self.set_language(n))
        m.exec(self.lang.mapToGlobal(self.lang.rect().bottomLeft()))

    def set_language(self,name):
        self.prefs["language"]=name
        self.lang.setText(name+"  ▾")
        self.save()

    def switch_web(self):
        if self.web.isChecked():
            self.toast("Web sends your next question to search providers. Attachment contents stay local.",9000)

    def summarize(self):
        self.select_mode("General")
        self.prompt.setPlainText("Summarize the attached document. Include key points and anything I should review.")
        self.browse()

    def display_chat(self):
        clear(self.messages)
        turns=self.convo["turns"]
        self.hero.setVisible(not turns)
        self.quick.setVisible(not turns)
        self.feed.setVisible(bool(turns))
        self.greeting.setText("Temporary chat" if self.temporary else "Vanakkam, Sharu")
        self.sub.setText("No saved history or memory in this chat." if self.temporary else
                         (clipped(self.project,38) if self.project else "What would you like to work on?"))
        self.list_chats()
        self.render_chips()
        for i,t in enumerate(turns):
            self.add_message(i,t)
        QTimer.singleShot(0,self.bottom)
        self.prompt.setFocus()

    def bottom(self):
        if self.closed:
            return
        bar=self.feed.verticalScrollBar()
        bar.setValue(bar.maximum())

    def add_message(self,index,turn):
        user=turn["role"]=="user"
        row=box("h",gap=9)
        self.messages.addLayout(row)
        if user:
            row.addStretch(1)
        else:
            row.addWidget(mark("moon",29),0,TOP)
        card,body=frame("user" if user else "assistant","v",(16,11,16,9),5)
        row.addWidget(card,5)
        if not user:
            row.addSpacing(24)
        if turn.get("names"):
            body.addWidget(label("  ·  ".join(turn["names"]),13,MUTED,True,False,True))
        if turn.get("picture"):
            digest=turn["picture"]
            raw=self.pics.get(digest) or self.account.read_asset(digest)
            pix=QPixmap()
            if raw and pix.loadFromData(raw):
                w=QLabel()
                w.setPixmap(pix.scaled(400,400,Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
                body.addWidget(w)
                body.addWidget(btn("  Save PNG","download",lambda:save_content(self,"Save image","Nila.png",raw),"soft"),0,LEFT)
            else:
                body.addWidget(label("Image saved on the original laptop only.",14,MUTED))
        text=turn["text"]
        if text:
            if user:
                q=label(text,17,wrap=True)
                q.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
            else:
                q=Markdown(text)
            body.addWidget(q)
        for n,ref in enumerate(turn.get("refs",[]),1):
            link=ref["url"]
            b=btn(str(n)+". "+clipped(ref["title"].replace("&","&&"),52),None,lambda l=link:open_link(QUrl(l)),"nav",link)
            b.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Fixed)
            body.addWidget(b)
        actions=box("h",gap=1)
        if not user:
            actions.addWidget(label(clipped(turn.get("model","Nila"),25),12,MUTED))
        actions.addStretch()
        actions.addWidget(btn(name="copy",slot=lambda:self.copy_text(text),tip="Copy text",size=16))
        if user:
            actions.addWidget(btn(name="edit",slot=lambda:self.branch(index,True),tip="Edit in a new branch",size=16))
        else:
            if text and not turn.get("picture"):
                actions.addWidget(btn(name="audio",slot=lambda:self.speak(text),tip="Read aloud or stop",size=16))
                actions.addWidget(btn(name="note",slot=lambda:self.notes(text),tip="Open in canvas",size=16))
                code=re.findall(r"```[^\n]*\n([\s\S]*?)```",text)
                if code:
                    actions.addWidget(btn(name="code",slot=lambda:self.copy_text("\n\n".join(code)),tip="Copy code",size=16))
            if index and index==len(self.convo["turns"])-1:
                actions.addWidget(btn(name="again",slot=lambda:self.branch(index-1,False),tip="Regenerate in a new branch",size=16))
        actions.addWidget(btn(name="branch",slot=lambda:self.branch(index+1,True),tip="Branch from here",size=16))
        body.addLayout(actions)

    def copy_text(self,text):
        QApplication.clipboard().setText(text)
        self.toast("Copied to clipboard",1700)

    def branch(self,index,edit):
        if self.busy or self.recorder or not self.mic.isEnabled():
            return
        old=self.convo
        old_turns=old["turns"]
        is_temp=self.temporary
        old_files=self.files.copy() if is_temp else None
        old_pics=self.pics.copy() if is_temp else None
        self.new()
        if is_temp:
            self.files,self.pics=old_files,old_pics
        self.temporary=is_temp
        self.tempbutton.setChecked(is_temp)
        self.convo["turns"]=copy.deepcopy(old_turns[:index])
        self.convo["project"]=old.get("project")
        self.convo["title"]=clipped(old["title"],42)+" · branch"
        if index<len(old_turns) and old_turns[index]["role"]=="user":
            turn=old_turns[index]
            self.prompt.setPlainText(turn["text"])
            if turn.get("mode"):
                self.select_mode(turn["mode"])
            self.attach=self.files.get(turn.get("id"),[])[:]
            if turn.get("names") and not self.attach:
                self.toast("Reattach the original files before sending this branch.",10000)
                edit=True
        self.display_chat()
        if not edit:
            self.send()

    def retain(self):
        self.convo["time"]=time.time()
        if self.temporary:
            return
        if not self.current:
            self.current=secrets.token_hex(12)
            if self.convo["title"]=="New chat" and self.convo["turns"]:
                self.convo["title"]=clipped(" ".join(self.convo["turns"][0]["text"].split()),56) or "Attachment"
            self.data["chats"][self.current]=self.convo
        self.list_chats()
        self.save()

    def chat_menu(self,cid=None):
        from PyQt6.QtGui import QCursor
        if self.busy or self.recorder or not self.mic.isEnabled():
            return self.toast("Finish the current reply or dictation first.")
        key=cid or self.current
        chat=self.data["chats"].get(key,self.convo)
        menu=QMenu(self)
        def rename():
            value,ok=QInputDialog.getText(self,"Rename chat","Chat title",text=chat["title"])
            if ok and value.strip():
                chat["title"]=value.strip()[:90]
                self.list_chats()
                self.save()
        def pin():
            chat["pin"]=not chat.get("pin")
            self.list_chats()
            self.save()
        def move(name):
            chat["project"]=name
            self.list_chats()
            self.save()
        def remove():
            if QMessageBox.question(self,"Delete chat?","Remove this chat from Nila and its synced history?")!=QMessageBox.StandardButton.Yes:
                return
            del self.data["chats"][key]
            if key==self.current:
                self.new()
            self.list_chats()
            self.save()
            for t in chat["turns"]:
                digest=t.get("picture")
                if digest and re.fullmatch("[0-9a-f]{64}",digest) and not any(
                    a.get("picture")==digest for c in self.data["chats"].values() for a in c["turns"]):
                    try:
                        (self.account.root/(digest+".bin")).unlink(missing_ok=True)
                    except OSError:
                        self.toast("Chat deleted. A local image could not be removed.")
        if key:
            menu.addAction(icon("pin"),"Unpin" if chat.get("pin") else "Pin chat",pin)
            menu.addAction(icon("edit"),"Rename",rename)
            sub=menu.addMenu("Move to project")
            sub.addAction("No project",lambda:move(None))
            for title in self.data["projects"]:
                sub.addAction(title.replace("&","&&"),lambda checked=False,n=title:move(n))
        if chat["turns"] or chat.get("note"):
            menu.addAction(icon("download"),"Export Markdown",lambda:save_content(self,"Export chat","Nila-chat.md",self.as_markdown(chat)))
            menu.addAction(icon("download"),"Export PDF",lambda:self.pdf(self.as_markdown(chat)))
        menu.addAction(icon("cloud"),"Sync saved chats",self.sync)
        menu.addAction(icon("gear"),"Settings",self.settings)
        if key:
            menu.addSeparator()
            menu.addAction(icon("trash"),"Delete chat",remove)
        menu.exec(QCursor.pos())

    def as_markdown(self,chat):
        content=["# "+chat["title"]]
        for t in chat["turns"]:
            content.append("## "+("You" if t["role"]=="user" else "Nila"))
            if t.get("names"):
                content.append("Files · "+", ".join(t["names"]))
            content.append(t["text"])
            content.extend(f"- {r['title']}   {r['url']}" for r in t.get("refs",[]))
        if chat.get("note"):
            content+=["## Canvas",chat["note"]]
        return "\n\n".join(content)

    def pdf(self,text):
        name,_=QFileDialog.getSaveFileName(self,"Save PDF",str(Path.home()/"Nila.pdf"),"PDF (*.pdf)")
        if name:
            w=QPdfWriter(name)
            w.setResolution(96)
            w.setTitle("Nila Desktop")
            document=LocalDocument()
            document.setDefaultFont(QFont("Lato",12))
            document.setMarkdown(text)
            document.print(w)
            self.toast("Exported PDF" if Path(name).is_file() else "PDF could not be saved.")

    def notes(self,text=None):
        d,l=dialog(self,"Writing canvas",615)
        edit=QPlainTextEdit()
        edit.setObjectName("field")
        edit.setMinimumHeight(300)
        edit.setPlainText(text if isinstance(text,str) else self.convo.get("note",""))
        edit.setPlaceholderText("Draft, edit and save a note alongside this chat…")
        l.addWidget(edit)
        row=box("h",gap=6)
        def save_note():
            self.convo["note"]=edit.toPlainText()
            if not self.convo["turns"] and self.convo["title"]=="New chat":
                self.convo["title"]=clipped(" ".join(edit.toPlainText().split()),45) or "Note"
            self.retain()
            d.accept()
        def ask():
            self.prompt.setPlainText(edit.toPlainText())
            d.accept()
        row.addWidget(btn("Export .txt",None,lambda:save_content(self,"Export note","Nila.txt",edit.toPlainText()),"soft"))
        row.addWidget(btn("PDF",None,lambda:self.pdf(edit.toPlainText()),"soft"))
        row.addStretch()
        row.addWidget(btn("Use as prompt",None,ask,"soft"))
        row.addWidget(btn("Save note",None,save_note,"primary"))
        l.addLayout(row)
        d.exec()

    def dragEnterEvent(self,event):
        if event.mimeData().hasUrls() or event.mimeData().hasImage():
            event.acceptProposedAction()

    def dropEvent(self,event):
        self.paste(event.mimeData())

    def paste(self,mime):
        if mime.hasUrls():
            urls=mime.urls()
            self.load_files([u.toLocalFile() for u in urls if u.isLocalFile()])
            if any(not u.isLocalFile() for u in urls):
                self.prompt.insertPlainText(" ".join(u.toString() for u in urls if not u.isLocalFile()))
        elif mime.hasImage() and len(self.attach)<4:
            from PyQt6.QtCore import QByteArray,QBuffer,QIODevice
            import base64
            buf=QByteArray()
            f=QBuffer(buf)
            f.open(QIODevice.OpenModeFlag.WriteOnly)
            mime.imageData().save(f,"PNG")
            try:
                self.attach.append({"name":"Clipboard.jpg","image":base64.b64encode(engine.image_bytes(bytes(buf))).decode()})
                self.render_chips()
            except Problem as err:
                self.toast(str(err))

    def browse(self):
        paths,_=QFileDialog.getOpenFileNames(self,"Attach up to four local files",str(Path.home()),
            "Documents & images (*.pdf *.docx *.txt *.md *.xlsx *.csv *.odt *.pptx *.json *.png *.jpg *.jpeg *.webp *.py *.js *.html *.cpp *.java *.log);;All files (*)")
        self.load_files(paths)

    def load_files(self,paths):
        if not paths:
            return
        if len(paths)+len(self.attach)>4:
            return self.toast("You can attach up to four files per message.")
        self.toast("Opening attachments…",30000)
        generation=self.attach_version
        def loaded(values,error):
            if self.attach_version!=generation:
                return
            if error:
                return self.toast(error)
            self.attach=(self.attach+values)[:4]
            self.render_chips()
            self.toast("Using selected excerpts from each document. Files are kept in this session only.",6500)
        self.work(lambda *_:[engine.document(path) for path in paths],loaded)

    def render_chips(self):
        clear(self.chips)
        def drop(i):
            self.attach.pop(i)
            self.render_chips()
        for i,f in enumerate(self.attach):
            b=btn(clipped(f["name"],12)+"  ×",None,lambda n=i:drop(n),"soft",f["name"]+"  ·  Remove")
            self.chips.addWidget(b)
        if self.attach:
            self.chips.addStretch()

    def send(self):
        if self.recorder or not self.mic.isEnabled() and not self.busy:
            return self.toast("Finish dictation before sending.")
        if self.busy:
            return self.cancel()
        if self.account.expiry<=time.time():
            return self.check_session()
        question=self.prompt.toPlainText().strip()
        if not question and not self.attach:
            return
        if len(question)>8000:
            return self.toast("Use up to 8,000 characters per message. Attach longer text as a file.")
        picture=self.mode=="image"
        if picture and self.attach:
            return self.toast("Image creation accepts text only. Remove attachments or switch to Chat.")
        if not picture and not self.attach and question.casefold()=="/setup":
            self.prompt.clear()
            return self.install_tools()
        if not picture and not self.attach and question.casefold() in ("/agents","/agent"):
            self.prompt.clear()
            return self.coding_agents()
        local=""
        tools=[]
        explicit=self.mode=="Kali" or question.casefold().startswith("/tool ")
        if explicit and self.attach:
            return self.toast("Ask about a tool without attachments or switch to Chat for file analysis.")
        if not picture and not self.attach and question:
            q=kali_guide.key(question).strip(" .?!")
            if q in ("/tools","/tool","kali tools","list kali tools","kali tools list","installed tools",
                     "list installed tools","installed tools list","kali tools list pannu","show installed tools",
                     "list all kali tools","all kali tools","installed tools list pannu","list installed kali tools"):
                self.prompt.clear()
                return self.kali_tools(1 if "installed" in q else 0)
            if explicit or (self.mode in ("General","Study") and not self.web.isChecked()):
                if self.kali_index:
                    tools=self.kali_index.resolve(question,self.convo["turns"],explicit)
                if not tools and explicit:
                    if self.kali_job and not self.kali_index:
                        return self.toast("Reading local package records. Try again in a moment.")
                    return self.toast("No exact local match. Try a tool or package name in Kali tools (Ctrl+Shift+K).")
                if tools:
                    lang=kali_guide.language(self.prefs.get("language","Auto"),question,self.convo["turns"])
                    local="\n\n".join(t.reply(lang) for t in tools)
        prefs=dict(self.prefs,style=self.mode,web=self.web.isChecked())
        if not tools and not picture and not explicit:
            local=engine.quick_definition(question,self.convo["turns"],self.attach,prefs)
        model="Tanglish guide" if local and not tools else self.prefs.get("model")
        local_only=bool(local and (not tools or model not in self.models))
        if not picture and not local_only and model not in self.models:
            return self.model_dialog()
        if not question:
            question="Explain these attachments."
        if tools:
            prefs.update(web=False,language=lang,_kali_context=kali_guide.prompt_data(tools))
            if local_only:
                model="Kali guide"
        if self.temporary:
            prefs["memory"]=""
        self.web.setChecked(False)
        ident=secrets.token_hex(9)
        files=self.attach
        if files:
            self.files[ident]=files
        elif not picture and not local:
            for turn in reversed(self.convo["turns"]):
                if turn.get("names"):
                    files=self.files.get(turn["id"],[])
                    if not files:
                        self.toast("Earlier attachments are no longer loaded. Reattach any files you need.")
                    break
        u={"role":"user","text":question,"id":ident,"mode":self.mode,
           "names":[f["name"] for f in self.attach]}
        self.convo["turns"].append(u)
        turns=self.convo["turns"][:]
        self.prompt.clear()
        self.attach_version+=1
        self.attach=[]
        self.retain()
        self.display_chat()
        loader,area=frame("assistant","v",17,6)
        info=label("Drawing in ComfyUI…" if picture else ("Searching the web…" if prefs["web"] else "Waiting for "+model+"…"),14,MUTED,True)
        area.addWidget(info)
        live=label("",17,wrap=True)
        live.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        area.addWidget(live)
        self.messages.addWidget(loader)
        self.sendbtn.setIcon(icon("stop",INK,23))
        self.sendbtn.setToolTip("Stop  Esc")
        self.prompt.setReadOnly(True)
        self.projects.setEnabled(False)
        self.add.setEnabled(False)
        self.modebtn.setEnabled(False)
        self.mic.setEnabled(False)
        pieces=[]
        def piece(tok):
            bar=self.feed.verticalScrollBar()
            follow=bar.maximum()-bar.value()<85
            pieces.append(tok)
            info.setText("Nila   ·   "+model)
            live.setText("".join(pieces))
            if follow:
                QTimer.singleShot(0,self.bottom)
        def run(emit,stop):
            if local:
                emit(local+"\n\n")
                if local_only or stop.is_set():
                    return {}
            return engine.create_image(question,emit,stop) if picture else engine.chat(model,turns,files,prefs,emit,stop)
        def finish(result,error):
            if self.busy is not task:
                return
            if tools and error and "".join(pieces).strip()==local:
                return self.finish_reply({},"Showing local records. Ollama could not finish the explanation.",pieces,False,"Kali guide")
            self.finish_reply(result or {},error,pieces,picture,model)
        task=self.work(run,finish,piece)
        self.busy=task
        self.reply_parts=(pieces,picture,model)

    def finish_reply(self,result,error,pieces,picture,model):
        self.busy=None
        self.reply_parts=None
        self.sendbtn.setIcon(icon("send",INK,22))
        self.sendbtn.setToolTip("Send  Enter")
        self.projects.setEnabled(True)
        self.prompt.setReadOnly(False)
        self.add.setEnabled(not picture and self.mode!="Kali")
        self.mic.setEnabled(True)
        self.modebtn.setEnabled(True)
        text="".join(pieces).strip()
        answer={"role":"assistant","text":text,"model":"ComfyUI · SD 1.5" if picture else model}
        if result.get("image"):
            raw=result["image"]
            digest=secrets.token_hex(32)
            if self.temporary:
                self.pics[digest]=raw
            else:
                try:
                    digest=self.account.asset(raw)
                except OSError:
                    self.pics[digest]=raw
                    self.toast("Image is in memory only. Save the PNG before exiting.")
            answer["picture"]=digest
        if result.get("refs"):
            answer["refs"]=result["refs"]
        if text or "picture" in answer:
            self.convo["turns"].append(answer)
            self.retain()
        else:
            last=self.convo["turns"].pop()
            self.prompt.setPlainText(last["text"])
            if last.get("names"):
                self.attach=self.files.get(last["id"],[])[:]
            if self.current and not self.convo["turns"] and not self.convo.get("note"):
                self.data["chats"].pop(self.current,None)
                self.current=None
                self.convo["title"]="New chat"
                self.save()
            elif self.current:
                self.save()
        self.display_chat()
        if error:
            self.toast(error,15000)
        elif not text and "picture" not in answer:
            self.toast("No answer received. Check the selected model and try again.")

    def cancel(self):
        if self.busy:
            self.busy.stop.set()
            self.finish_reply({},"Stopped. A queued ComfyUI job may finish in the background." if self.reply_parts[1] else "Reply stopped.",*self.reply_parts)
        elif self.recorder:
            self.microphone()
        elif self.audio:
            self.stop_audio()

    def refresh(self,callback=None):
        def done(models,error):
            self.models=models or []
            if self.models and self.prefs.get("model") not in self.models:
                self.prefs["model"]=SMALL if SMALL in self.models else self.models[0]
                self.save()
            tag=clipped(self.prefs.get("model",""),28) if self.models else ("Set up Ollama" if error else "Get a model")
            self.modelbutton.setText("  "+tag+"  ▾")
            if callback:
                callback(error)
        self.work(lambda *_:engine.available(),done)

    def model_dialog(self):
        if self.setup_view and self.setup_view.session:
            return self.install_tools()
        d,l=dialog(self,"Models & tools",515)
        d.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose,False)
        status=label("Checking local Ollama…",15,MUTED,True,False,True)
        l.addWidget(status)
        choose=combo(self.models,self.prefs.get("model",""))
        models_row=box("h",gap=7)
        models_row.addWidget(choose,1)
        def preload():
            model=choose.currentText()
            if self.warming or self.busy or model not in self.models:
                return
            status.setText("Loading "+model+" into memory…")
            warm.setEnabled(False)
            def finished(_,error):
                self.warming=None
                message=error or (model+" is ready. Ollama can keep it loaded for 10 minutes.")
                if d.isVisible():
                    status.setText(message)
                    warm.setEnabled(bool(self.models))
                else:
                    self.toast(message)
            self.warming=self.work(lambda _,stop:engine.warm_model(model,stop),finished)
        warm=btn("Load now",None,preload,"soft","Load the selected model into RAM for up to 10 minutes without sending a message")
        warm.setEnabled(False)
        models_row.addWidget(warm)
        l.addLayout(models_row)
        r=box("h",gap=7)
        def changed(error=None):
            if not d.isVisible():
                return
            choose.blockSignals(True)
            choose.clear()
            choose.addItems(self.models)
            choose.setCurrentText(self.prefs.get("model",""))
            choose.blockSignals(False)
            warm.setEnabled(bool(self.models) and not self.warming and not self.busy)
            status.setText("Ollama is offline. Start it, then refresh." if error else "Ollama is running  ·  "+str(len(self.models))+" local models")
            start.setVisible(bool(error))
            for b in pulls:
                b.setEnabled(not error and not self.download)
        def restart():
            path=shutil.which("ollama")
            if not path:
                if QMessageBox.question(d,"Install Ollama?","Open a terminal to run Ollama’s official Linux installer? It needs internet and may ask for your sudo password in the terminal. The model download is separate.")!=QMessageBox.StandardButton.Yes:
                    return
                try:
                    subprocess.Popen(["x-terminal-emulator","-e","/bin/bash",str(ROOT/"setup-ollama.sh")])
                    status.setText("Finish setup in the terminal, then click Refresh.")
                except OSError:
                    status.setText("Open a terminal in the app folder and run bash setup-ollama.sh")
                return
            if self.app.ollama and self.app.ollama.poll() is None:
                status.setText("Ollama is starting. Try Refresh.")
                return
            try:
                env=dict(os.environ,OLLAMA_HOST="127.0.0.1:11434",OLLAMA_NO_CLOUD="1")
                self.app.ollama=subprocess.Popen([path,"serve"],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,env=env)
                status.setText("Starting Ollama…")
                QTimer.singleShot(1800,lambda:self.refresh(changed) if d.isVisible() else None)
            except OSError:
                status.setText("Could not start Ollama. Run ollama serve in a terminal.")
        def selected(value):
            if value and value in self.models:
                self.prefs["model"]=value
                self.modelbutton.setText("  "+clipped(value,28)+"  ▾")
                self.save()
        choose.currentTextChanged.connect(selected)
        start=btn("Start Ollama" if shutil.which("ollama") else "Install Ollama",None,restart,"primary")
        r.addWidget(start)
        r.addWidget(btn("  Refresh","again",lambda:self.refresh(changed),"soft"))
        def all_tools():
            d.accept()
            self.install_tools()
        r.addWidget(btn("  Install All","download",all_tools,"soft","Review Ollama, the coding model and four agents"))
        l.addLayout(r)
        l.addWidget(line())
        l.addWidget(label("Suggested downloads",18,INK,True))
        l.addWidget(label("For quicker chat on 8 GB RAM, try the smaller model. Select it above after downloading.",15,MUTED,wrap=True))
        pulls=[]
        progress=label("",14,MUTED,wrap=True)
        def download(name):
            if self.download:
                return
            for p in pulls:
                p.setEnabled(False)
            cancel_download.show()
            def finished(_,err):
                self.download=None
                progress.setText(err or "Refresh complete. Select a model above.")
                cancel_download.hide()
                self.refresh(changed)
            progress.setText("Connecting…")
            self.download=self.work(lambda emit,stop:engine.pull(name,emit,stop,desktop=True),finished,progress.setText)
        for model,t in [(SMALL,"Quick chat   ·   qwen3:1.7b   ·   1.4 GB"),
                        (engine.CODER,"Coding   ·   qwen3.5:4b   ·   about 4 GB"),
                        (VISION,"Photos   ·   qwen3-vl:2b   ·   several GB")]:
            b=btn("  "+t,"download",lambda n=model:download(n),"soft")
            b.setEnabled(False)
            pulls.append(b)
            l.addWidget(b)
        l.addWidget(progress)
        cancel_download=btn("Stop download",None,lambda:self.download.stop.set() if self.download else None)
        cancel_download.setVisible(bool(self.download))
        l.addWidget(cancel_download)
        l.addWidget(line())
        l.addWidget(btn("  Images, voice && web setup","book",self.guide,"soft"))
        l.addWidget(btn("Done",None,d.accept,"primary"))
        self.refresh(changed)
        d.exec()

    def guide(self):
        d,l=dialog(self,"Tools on your laptop",565)
        content=QTextBrowser()
        content.setMinimumHeight(355)
        content.setOpenLinks(False)
        content.anchorClicked.connect(open_link)
        content.setMarkdown((ROOT/"TOOLS.md").read_text())
        l.addWidget(content)
        l.addWidget(btn("Close",None,d.accept,"primary"))
        d.exec()

    def settings(self):
        d,l=dialog(self,"Settings & memory",530)
        l.setSpacing(8)
        l.addWidget(label("Sharu   ·   "+(self.account.email or "Verified owner"),15,MUTED))
        row=box("h",gap=10)
        row.addWidget(label("Reply language",15,INK,True))
        lang=combo(LANGS,self.prefs["language"])
        row.addWidget(lang)
        l.addLayout(row)
        l.addWidget(label("What should Nila remember?",15,INK,True))
        memory=QPlainTextEdit()
        memory.setObjectName("field")
        memory.setFixedHeight(80)
        memory.setPlainText(self.prefs.get("memory",""))
        memory.setPlaceholderText("For example, use simple examples from networking.")
        l.addWidget(memory)
        l.addWidget(label("Up to 1,200 characters. Temporary chats skip this memory.",13,MUTED))
        thinking=QCheckBox("Allow more thinking time on compatible models")
        thinking.setChecked(self.prefs.get("think",False))
        fast=QCheckBox("Fast chat")
        fast.setChecked(engine.fast_enabled(self.prefs))
        fast.toggled.connect(lambda on:thinking.setChecked(False) if on else None)
        thinking.toggled.connect(lambda on:fast.setChecked(False) if on else None)
        l.addWidget(fast)
        l.addWidget(label("Short answers, recent context and up to 10 minutes in RAM.",13,MUTED,wrap=True))
        l.addWidget(thinking)
        l.addWidget(line())
        l.addWidget(label("Chat text and settings sync to your Firebase vault. Attachments stay on this laptop. Web mode sends your question to search providers.",14,MUTED,wrap=True))
        l.addWidget(btn("  Tools and setup guide","book",self.guide,"soft"))
        bottom=box("h",gap=7)
        bottom.addWidget(btn("Sync now","cloud",self.sync,"soft"))
        bottom.addStretch()
        bottom.addWidget(btn("Cancel",None,d.reject))
        def save_prefs():
            if len(memory.toPlainText())>1200:
                return QMessageBox.information(d,"Memory","Shorten your preferences to 1,200 characters.")
            self.prefs.update(fast=fast.isChecked(),think=thinking.isChecked(),memory=memory.toPlainText().strip())
            self.set_language(lang.currentText())
            d.accept()
        bottom.addWidget(btn("Save",None,save_prefs,"primary"))
        l.addLayout(bottom)
        d.exec()

    def stop_audio(self):
        if self.audio and self.audio.poll() is None:
            self.audio.terminate()
        self.audio=None

    def speak(self,text):
        if self.audio and self.audio.poll() is None:
            return self.stop_audio()
        program=shutil.which("espeak-ng") or shutil.which("espeak")
        if not program:
            return self.toast("Install espeak-ng first. See Settings → Tools.")
        lang="ta" if any("\u0b80"<=ch<="\u0bff" for ch in text) else "en"
        try:
            self.audio=subprocess.Popen([program,"-s","150","-v",lang,"--stdin"],stdin=subprocess.PIPE,stderr=subprocess.DEVNULL)
            threading.Thread(target=self.audio.communicate,args=(text.encode(),),daemon=True).start()
            self.toast("Reading aloud. Press Esc to stop.",2800)
        except OSError:
            self.toast("Could not start the speech service.")

    def microphone(self):
        import signal
        if not self.recorder:
            if not (shutil.which("pw-record") and shutil.which("whisper-cli") and (HOME/"ggml-base.bin").is_file()):
                return self.guide()
            self.stop_audio()
            self.tmp=tempfile.TemporaryDirectory(prefix="nila-audio-")
            path=str(Path(self.tmp.name)/"voice.wav")
            try:
                self.recorder=subprocess.Popen(["pw-record","--rate","16000","--channels","1","--format","s16",path],
                                                stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
            except OSError:
                self.tmp.cleanup()
                return self.toast("Could not open the microphone.")
            self.mic.setIcon(icon("stop",SUN))
            self.sendbtn.setEnabled(False)
            self.toast("Recording locally. Click the microphone again to finish. Limit 90 seconds.",90000)
            process=self.recorder
            QTimer.singleShot(90000,lambda:self.microphone() if self.recorder is process and not self.closed else None)
            return
        proc,folder=self.recorder,self.tmp
        self.recorder=self.tmp=None
        self.mic.setEnabled(False)
        self.mic.setIcon(icon("mic"))
        self.toast("Transcribing on this laptop…",160000)
        def transcript(emit,stop):
            try:
                proc.send_signal(signal.SIGINT)
                proc.wait(timeout=6)
                return engine.transcribe(str(Path(folder.name)/"voice.wav"),self.prefs["language"])
            finally:
                if proc.poll() is None:
                    proc.terminate()
                folder.cleanup()
        def complete(value,err):
            self.mic.setEnabled(True)
            self.sendbtn.setEnabled(True)
            self.message.hide()
            if err:
                self.toast(err)
            elif value:
                self.prompt.insertPlainText(value)
                self.prompt.setFocus()
        self.work(transcript,complete)

    def logout(self):
        self.app.lock("Workspace locked. Sign in again to continue.")

    def shutdown(self):
        self.closed=True
        self.agent_folders.clear()
        if self.setup_view:
            self.setup_view.shutdown()
        self.kali_timer.stop()
        self.kali_index=None
        self.autosave.stop()
        self.session.stop()
        for job in self.jobs:
            job.stop.set()
        if self.recorder:
            self.recorder.terminate()
            if self.tmp:
                self.tmp.cleanup()
        self.stop_audio()
        for d in self.findChildren(QDialog):
            d.reject()
        self.files.clear()
        self.pics.clear()
        self.account.cipher=None
        self.account.refresh=self.account.token=""


class Nila(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Nila  ·  Personal AI")
        self.setWindowIcon(icon("moon",INK,80))
        self.ollama=None
        self.setMinimumSize(940,605)
        screen=QApplication.primaryScreen().availableGeometry()
        self.resize(min(1240,int(screen.width()*.93)),min(790,int(screen.height()*.9)))
        self.setCentralWidget(Login(self))

    def lock(self,msg):
        w=self.centralWidget()
        if isinstance(w,Workspace):
            w.shutdown()
        welcome=Login(self)
        welcome.msg.setText(msg)
        self.setCentralWidget(welcome)

    def unlock(self,account,data):
        if "conflict" in data:
            cloud,local=data["conflict"]
            d=QMessageBox(self)
            d.setWindowTitle("Two versions of your history")
            d.setText("There are changes both here and in Firebase. Nila will keep an encrypted recovery copy of the other version on this computer.")
            local_choice=d.addButton("Use laptop copy",QMessageBox.ButtonRole.AcceptRole)
            cloud_choice=d.addButton("Use Firebase copy",QMessageBox.ButtonRole.AcceptRole)
            d.addButton(QMessageBox.StandardButton.Cancel)
            d.exec()
            if d.clickedButton() not in (local_choice,cloud_choice):
                return self.lock("No changes were made. Sign in again to choose a version.")
            local_wins=d.clickedButton()==local_choice
            data=local if local_wins else cloud
            try:
                vault.safe_write(account.root/("recovery-"+str(time.time_ns())+".bin"),account.encode(cloud if local_wins else local))
                account.save(data,local_wins)
            except OSError:
                return self.lock("Could not save a recovery copy. Check available disk space.")
        self.setCentralWidget(Workspace(self,account,data))

    def closeEvent(self,event):
        w=self.centralWidget()
        if isinstance(w,Workspace):
            w.shutdown()
        elif w.job:
            w.job.stop.set()
        if self.ollama and self.ollama.poll() is None:
            self.ollama.terminate()
        super().closeEvent(event)


def main():
    os.umask(0o077)
    app=QApplication(sys.argv)
    app.setApplicationName("Nila")
    app.setDesktopFileName("nila-desktop")
    font=QFont("Lato")
    font.setPixelSize(15)
    app.setFont(font)
    app.setStyleSheet(QSS)
    win=Nila()
    win.show()
    sys.exit(app.exec())


if __name__=="__main__":
    main()
