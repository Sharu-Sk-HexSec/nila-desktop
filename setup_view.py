"""Owner-only, opt-in setup panel. Downloads happen in a visible terminal."""
import time

from PyQt6.QtCore import Qt, QTimer, QUrl, QSignalBlocker
from PyQt6.QtGui import QDesktopServices, QPainter
from PyQt6.QtWidgets import QCheckBox, QDialog, QProgressBar, QPushButton

from look import C, INK, MUTED, box, btn, frame, label, mark, icon
import engine
import tool_setup as setup


SUBTITLES = {
    "ollama":"Local model service",
    "model":engine.CODER+"   ·   about 4 GB",
    "claude":"Anthropic",
    "codex":"OpenAI",
    "opencode":"Open source CLI",
    "droid":"Factory",
}
MESSAGES = {"waiting":"Waiting", "running":"In terminal", "installed":"Installed",
            "skipped":"Already installed", "failed":"Failed", "stopped":"Stopped",
            "blocked":"Needs Ollama"}
STYLE = """
QDialog {background:#F3EADB;}
QFrame#bundle {background:#fffcf5;border-radius:18px;border:1px solid #e1dbc9;}
QCheckBox {font: bold 15px 'Lato';spacing:10px;}
QCheckBox:disabled {color:#576d5e;}
QCheckBox::indicator {width:16px;height:16px;border-radius:6px;border:1px solid #a5ae9e;}
QCheckBox::indicator:checked {background:#2D493B;border:3px solid #ffac89;}
QCheckBox::indicator:checked:disabled {background:#8ca897;border:3px solid #d5e6d3;}
QPushButton#primary:disabled {background:#cad7c6;color:#536657;}
QProgressBar {border:0;background:#e0dccd;border-radius:4px;height:8px;}
QProgressBar::chunk {background:#ff7f50;border-radius:4px;}
"""


class Choice(QCheckBox):
    def paintEvent(self,event):
        super().paintEvent(event)
        if self.isChecked():
            painter = QPainter(self)
            icon("check","#fffcf5",16).paint(painter,3,(self.height()-16)//2,16,16)
            painter.end()


class SetupDialog(QDialog):
    def __init__(self,owner):
        super().__init__(owner)
        self.owner = owner
        self.session = None
        self.inventory = {}
        self.checking = False
        self.stopping = False
        self.closed = False
        self.setWindowTitle("Install tools • Nila")
        self.setStyleSheet(STYLE)
        self.resize(664,575)
        self.setMinimumWidth(580)
        layout = box("v",self,(21,18,21,17),11)
        top = box("h",gap=11)
        top.addWidget(mark("download",26))
        top.addWidget(label("Install tools",30,INK,False,True),1)
        self.reload = btn("  Check again","again",self.inspect,"soft")
        top.addWidget(self.reload)
        top.addWidget(btn(name="close",slot=self.reject,tip="Close this panel"))
        layout.addLayout(top)
        layout.addWidget(label("Choose what to install. Nila skips tools already on this PC.",15,MUTED,wrap=True))
        card,rows = frame("bundle","v",(15,7,12,7),0)
        layout.addWidget(card,1)
        self.checks = {}
        self.tags = {}
        for i,(key,item) in enumerate(setup.ITEMS.items()):
            if i:
                rows.addWidget(frame("line")[0])
            line = box("h",gap=8)
            check = Choice(item.title)
            check.setMinimumWidth(152)
            check.setChecked(True)
            check.toggled.connect(lambda _,k=key:self.changed_selection(k))
            self.checks[key] = check
            line.addWidget(check)
            detail = label(SUBTITLES[key],13,MUTED,wrap=True)
            line.addWidget(detail,1)
            tag = label("Checking",13,INK,True)
            tag.setAlignment(C)
            self.tags[key] = tag
            line.addWidget(tag)
            link = btn(name="web",slot=lambda s=item.source:QDesktopServices.openUrl(QUrl(s)),
                       tip="View source for "+item.title+"\n"+item.source,size=16)
            line.addWidget(link)
            rows.addLayout(line,1)
        self.warning = label("",13,MUTED,wrap=True)
        layout.addWidget(self.warning)
        self.progress = QProgressBar()
        self.progress.setFixedHeight(8)
        self.progress.setTextVisible(False)
        self.progress.hide()
        layout.addWidget(self.progress)
        self.status = label("",14,INK,True,wrap=True)
        layout.addWidget(self.status)
        bottom = box("h",gap=8)
        self.stop_button = btn("  Stop after this step","stop",self.stop,"danger")
        self.stop_button.hide()
        bottom.addWidget(self.stop_button)
        bottom.addStretch(1)
        self.close_button = btn("Close",None,self.reject,"soft")
        bottom.addWidget(self.close_button)
        self.start = btn("  Install All","download",self.begin,"primary")
        bottom.addWidget(self.start)
        layout.addLayout(bottom)
        for button in self.findChildren(QPushButton):
            button.setAutoDefault(False)
        self.timer = QTimer(self)
        self.timer.setInterval(450)
        self.timer.timeout.connect(self.tick)

    def present(self):
        if self.session:
            self.tick()
        elif not self.checking:
            self.inspect()
        self.exec()

    def selected(self):
        return [k for k,c in self.checks.items() if c.isChecked() and not self.inventory.get(k)]

    def badge(self,key,text,kind="normal"):
        colors = {"good":("#dcead8","#2d493b"),"error":("#ffdfcf","#873c22"),
                  "active":("#ffceac","#593a28"),"normal":("#f0eddf","#526552")}
        bg,fg = colors[kind]
        self.tags[key].setText(text)
        self.tags[key].setStyleSheet(f"background:{bg};color:{fg};padding:4px 9px;border-radius:10px;")

    def inspect(self):
        if self.session or self.checking or self.closed:
            return
        self.checking = True
        self.progress.hide()
        self.reload.setEnabled(False)
        self.start.setEnabled(False)
        self.warning.setText("Review the selected tools before starting the installers.")
        self.status.setText("Checking installed commands and the local model library…")
        for key,box_ in self.checks.items():
            box_.setEnabled(False)
            self.badge(key,"Checking")
        def loaded(data,error):
            if self.closed:
                return
            self.checking = False
            self.reload.setEnabled(True)
            if error:
                self.status.setText("Could not check installed tools. Click Check again.")
                return
            self.inventory = data
            for k,present in data.items():
                checkbox = self.checks[k]
                with QSignalBlocker(checkbox):
                    checkbox.setChecked(True)
                    checkbox.setEnabled(not present)
                self.badge(k, "Installed" if present else "Check at setup" if present is None else "Missing",
                           "good" if present else "normal")
            self.changed_selection()
        self.owner.work(lambda *_:setup.inventory(),loaded)

    def changed_selection(self,key=None):
        if self.session or self.checking or not self.inventory:
            return
        if not self.inventory["ollama"]:
            if key=="ollama" and not self.checks["ollama"].isChecked() and not self.inventory["model"]:
                self.checks["model"].setChecked(False)
            if self.checks["model"].isChecked() and not self.inventory["model"]:
                self.checks["ollama"].setChecked(True)
        chosen = self.selected()
        all_missing = len(chosen)==sum(not v for v in self.inventory.values())
        self.start.setText("  Install All" if all_missing else "  Install selected")
        self.start.setEnabled(bool(chosen))
        if not chosen:
            self.status.setText("All six components are installed." if all_missing else "Select at least one missing tool.")
        else:
            self.status.setText(f"{len(chosen)} selected   ·   One terminal will open for setup.")
        info = []
        if chosen:
            info.append("Setup downloads and runs official installers. They may update your PATH.")
            if "ollama" in chosen:
                info.append("Ollama may request sudo and install a system service.")
            if "model" in chosen:
                info.append("The model download may start a local Ollama server.")
        self.warning.setText(" ".join(info) or "Use the globe icons to view the official sources.")

    def begin(self):
        if self.session or self.checking or self.closed or self.owner.closed:
            return
        if self.owner.account.expiry <= time.time():
            return self.owner.check_session()
        if self.owner.download:
            self.status.setText("Finish or stop the active model download before starting setup.")
            return
        keys = self.selected()
        if not keys:
            return
        try:
            self.session = setup.Session(keys)
        except (setup.SetupError,OSError) as exc:
            self.status.setText(str(exc) if isinstance(exc,setup.SetupError) else "Could not start setup. Check the terminal and temporary folder.")
            return
        self.stopping = False
        for key,checkbox in self.checks.items():
            checkbox.setEnabled(False)
            if key in keys:
                self.badge(key,"Waiting")
        self.reload.setEnabled(False)
        self.start.hide()
        self.stop_button.show()
        self.stop_button.setEnabled(True)
        self.close_button.setText("Run in background")
        self.warning.setText("Watch progress and enter any required password in the terminal. Use Ctrl+C there to interrupt. Closing this panel keeps setup running.")
        self.status.setText("Opening the setup terminal…")
        self.progress.setRange(0,len(keys))
        self.progress.setValue(0)
        self.progress.show()
        self.timer.start()

    def stop(self):
        if self.session:
            self.stopping = True
            self.session.stop()
            self.stop_button.setEnabled(False)
            self.status.setText("Stopping after the current step. Completed installations will stay.")

    def tick(self):
        if not self.session or self.closed:
            return
        try:
            finished = self.session.read()
        except OSError:
            self.stop()
            finished = True
        states = self.session.states
        completed = 0
        for key,value in states.items():
            good = value in ("installed","skipped")
            bad = value in ("stopped","failed","blocked")
            completed += good or bad
            self.badge(key,MESSAGES[value],"good" if good else "error" if bad else "active" if value=="running" else "normal")
            if value=="running" and not self.stopping:
                self.status.setText("Setting up "+setup.ITEMS[key].title+"…")
        self.progress.setValue(completed)
        if not finished:
            return
        self.timer.stop()
        self.session.close()
        self.session = None
        self.reload.setEnabled(True)
        self.stop_button.hide()
        self.close_button.setText("Done")
        self.start.show()
        failures = []
        for k,value in states.items():
            ok = value in ("installed","skipped")
            self.inventory[k] = ok
            if not ok:
                failures.append(k)
        for k,checkbox in self.checks.items():
            checkbox.setEnabled(not self.inventory.get(k))
        self.changed_selection()
        if failures:
            self.status.setText("Some steps did not finish. Check the terminal and retry the missing items.")
            self.start.setText("  Retry selected")
        else:
            self.status.setText("Selected components installed. Open Coding agents to check the model and tools.")
        self.owner.refresh()
        if not self.isVisible():
            self.owner.toast(self.status.text(),11000)
            if self.owner.agent_view and self.owner.agent_view.alive and not self.owner.agent_view.request:
                self.owner.agent_view.refresh()

    def shutdown(self):
        self.closed = True
        self.timer.stop()
        if self.session:
            self.session.close()
            self.session = None
