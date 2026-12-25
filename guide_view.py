"""Nila desktop's local Kali reference browser."""
from PyQt6.QtCore import Qt, QSize, QRectF, QTimer
from PyQt6.QtGui import QColor, QFont, QFontMetrics, QPainter
from PyQt6.QtWidgets import (QDialog, QLineEdit, QListWidget, QStyledItemDelegate,
                             QStyle, QAbstractItemView)
from look import LEFT, INK, MUTED, PAPER, SUN, btn, box, frame, label, mark, icon, scroll
import kali_guide


class ToolRows(QStyledItemDelegate):
    def sizeHint(self,option,index):
        return QSize(170,54)

    def paint(self,p,option,index):
        selected=bool(option.state & QStyle.StateFlag.State_Selected)
        hover=bool(option.state & QStyle.StateFlag.State_MouseOver)
        tool=self.parent().matches[index.row()]
        r=QRectF(option.rect).adjusted(0,1,-4,-1)
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        if selected or hover:
            p.setBrush(QColor(INK if selected else "#ede9dc"))
            p.drawRoundedRect(r,12,12)
        dot="#91b89a" if tool.version else "#b7afa0"
        p.setBrush(QColor(SUN if selected else dot))
        p.drawEllipse(QRectF(r.left()+12,r.center().y()-4,8,8))
        for title,size,bold,y in [(tool.name,15,True,22),(tool.category,12,False,40)]:
            font=QFont("Lato")
            font.setPixelSize(size)
            font.setBold(bold)
            p.setFont(font)
            p.setPen(QColor(PAPER if selected and bold else "#c9d6c8" if selected else INK if bold else MUTED))
            p.drawText(int(r.left()+30),int(r.top()+y),QFontMetrics(font).elidedText(title,Qt.TextElideMode.ElideRight,int(r.width()-39)))
        p.restore()


class GuideDialog(QDialog):
    def __init__(self, parent, combo, group=0):
        super().__init__(parent)
        self.setWindowTitle("Kali tools • Nila")
        self.resize(842,550)
        self.setMinimumSize(710,440)
        self.matches=[]
        self.picked=None
        self.index=None
        self.lang=parent.prefs.get("language","Auto")
        self.setStyleSheet("QDialog {background:#F3EADB;} QListWidget {outline:0;} "
                           "QFrame#guidePane {background:#fffcf5;border:1px solid #dedbcc;border-radius:19px;}")
        main=box("v",self,(23,21,23,19),12)
        head=box("h",gap=12)
        head.addWidget(mark("book",28))
        title=box("v",gap=1)
        title.addWidget(label("Kali tools",31,INK,False,True))
        self.status=label("Reading local package records…",14,MUTED)
        title.addWidget(self.status)
        head.addLayout(title,1)
        self.reload=btn("  Refresh","again",parent.scan_kali,"soft","Read the local package records again")
        head.addWidget(self.reload)
        head.addWidget(btn(name="close",slot=self.reject,tip="Close  Esc"))
        main.addLayout(head)
        bar=box("h",gap=10)
        self.search=QLineEdit()
        self.search.addAction(icon("search",MUTED),QLineEdit.ActionPosition.LeadingPosition)
        self.search.setPlaceholderText("Search by tool, package or purpose")
        self.search.setClearButtonEnabled(True)
        bar.addWidget(self.search,1)
        self.filter=combo(["All Kali tools","Installed tools","Not installed","Installed packages"],"All Kali tools")
        self.filter.setCurrentIndex(group)
        self.filter.setMinimumWidth(175)
        bar.addWidget(self.filter)
        main.addLayout(bar)
        columns=box("h",gap=16)
        left=box("v",gap=5)
        self.count=label("",13,MUTED,True)
        left.addWidget(self.count)
        self.results=QListWidget()
        self.results.setAccessibleName("Local tools and packages")
        self.results.setItemDelegate(ToolRows(self))
        self.results.setUniformItemSizes(True)
        self.results.setMouseTracking(True)
        self.results.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.results.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        left.addWidget(self.results,1)
        columns.addLayout(left,4)
        pane,body=frame("guidePane","v",(22,18,20,18),11)
        area,content=scroll()
        content.setSpacing(10)
        self.kind=label("",13,MUTED,True,wrap=True)
        self.heading=label("",34,INK,True,True,True)
        self.badge=label("",13,INK,True)
        self.summary=label("",16,INK,wrap=True)
        self.extra=label("",15,MUTED,wrap=True)
        self.package=label("",14,MUTED,wrap=True)
        self.source=label("",13,MUTED,wrap=True)
        for item in (self.kind,self.heading,self.summary,self.extra,self.package,self.source):
            item.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        content.addWidget(self.kind)
        content.addWidget(self.heading)
        content.addWidget(self.badge,0,LEFT)
        content.addSpacing(3)
        for item in (self.summary,self.extra,self.package,self.source):
            content.addWidget(item)
        content.addStretch()
        body.addWidget(area,1)
        self.ask=btn("  Ask Nila in chat","chat",self.choose,"primary","Prepare a question about this tool")
        body.addWidget(self.ask)
        columns.addWidget(pane,6)
        main.addLayout(columns,1)
        main.addWidget(label("Read-only  ·  Uses this PC’s package records. No tool is launched.",13,MUTED))
        for button in self.findChildren(type(self.ask)):
            button.setAutoDefault(False)
        self.delay=QTimer(self)
        self.delay.setSingleShot(True)
        self.delay.timeout.connect(self.apply_filter)
        self.search.textChanged.connect(lambda: self.delay.start(85))
        self.search.returnPressed.connect(self.choose)
        self.filter.currentIndexChanged.connect(self.apply_filter)
        self.results.currentRowChanged.connect(self.show_item)
        self.results.itemActivated.connect(self.choose)
        self.search.setFocus()

    def update_index(self,index,busy=False,error=None):
        self.reload.setEnabled(not busy)
        self.index=index
        if error:
            self.status.setText("Could not finish reading tools. Try Refresh.")
        elif index:
            count=f"{len(index.tools):,} entries  ·  {index.installed:,} installed" if index.known else "Installation status unavailable"
            self.status.setText(count+("  ·  Indexing…" if busy else "  ·  On this PC"))
        else:
            self.status.setText("Reading local package records…" if busy else "Local package data unavailable")
        self.apply_filter()

    def current(self):
        row=self.results.currentRow()
        return self.matches[row] if 0<=row<len(self.matches) else None

    def apply_filter(self,*args):
        self.delay.stop()
        before=self.current()
        matches=self.index.search(self.search.text(),self.filter.currentIndex()) if self.index else []
        self.results.blockSignals(True)
        self.results.clear()
        self.matches=matches
        self.results.addItems([t.name for t in matches])
        index=matches.index(before) if before in matches and not self.search.hasFocus() else 0
        self.results.setCurrentRow(index if matches else -1)
        self.results.blockSignals(False)
        self.count.setText("   "+format(len(matches),",")+" matches" if len(matches)!=1 else "   1 match")
        self.show_item()

    def show_item(self,*args):
        t=self.current()
        self.ask.setEnabled(bool(t))
        self.badge.setVisible(bool(t))
        self.extra.setVisible(bool(t and t.note(self.lang)))
        if not t:
            self.kind.setText("LOCAL GUIDE")
            self.heading.setText("No matches" if self.index else "Kali tools")
            self.summary.setText("Try another name, clear the filter or select Installed packages." if self.index else self.status.text())
            self.package.clear()
            self.source.clear()
            return
        self.kind.setText(t.category.upper())
        self.heading.setText(t.name)
        self.badge.setText(t.status(self.lang))
        self.badge.setStyleSheet("padding:5px 10px;border-radius:11px;color:#2d493b;background:"+("#dcead8" if t.version else "#ffe3d2")+";")
        self.summary.setText(t.summary)
        self.extra.setText(t.note(self.lang))
        self.package.setText("Package   "+t.package+("\nVersion    "+t.version if t.version else ""))
        self.source.setText("Source   "+t.source)

    def choose(self,*args):
        if self.delay.isActive():
            self.apply_filter()
        if self.current():
            self.picked=self.current()
            self.accept()
