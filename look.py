"""Nila's custom-painted scenery, local icons and shared Qt components."""
import math
import random
from PyQt6.QtCore import Qt, QSize, QRectF, QPointF
from PyQt6.QtGui import (QColor, QFont, QIcon, QLinearGradient, QPainter, QPainterPath,
                         QPen, QPixmap, QRadialGradient, QPolygonF, QBrush)
from PyQt6.QtWidgets import (QWidget, QLabel, QPushButton, QFrame, QHBoxLayout, QVBoxLayout,
                             QGraphicsDropShadowEffect, QSizePolicy, QScrollArea, QDialog)

PAPER, INK, SUN = "#F3EADB", "#2D493B", "#FF7F50"
MUTED = "#617464"
C = Qt.AlignmentFlag.AlignCenter
LEFT = Qt.AlignmentFlag.AlignLeft
RIGHT = Qt.AlignmentFlag.AlignRight
TOP = Qt.AlignmentFlag.AlignTop
NOPEN = Qt.PenStyle.NoPen
NOBRUSH = Qt.BrushStyle.NoBrush
HAND = Qt.CursorShape.PointingHandCursor
EXPAND = QSizePolicy.Policy.Expanding

ICONS={
"plus":"12,4 12,20|4,12 20,12",
"search":"o10,10,6.7|15,15 21,21",
"panel":"r3,4,18,16,3|9,4 9,20",
"gear":"o12,12,3|o12,12,7.7|12,2 12,4|12,20 12,22|2,12 4,12|20,12 22,12|5,5 6.5,6.5|17.5,17.5 19,19|5,19 6.5,17.5|17.5,6.5 19,5",
"send":"12,19 12,5|5.5,11.5 12,5 18.5,11.5",
"stop":"r6,6,12,12,2","close":"6,6 18,18|6,18 18,6","chevron":"8,10 12,14 16,10",
"web":"o12,12,9|3,12 21,12|12,3 9,7 8,12 9,17 12,21 15,17 16,12 15,7 12,3",
"mic":"r9,2,6,13,3|5,10 5,13 7,17 10,18.5 14,18.5 17,17 19,13 19,10|12,19 12,22",
"lock":"r5,10,14,11,2|8,10 8,6 9,4 11,3 13,3 15,4 16,6 16,10|12,14 12,17",
"folder":"3,7 3,5 9,5 11.5,8 21,8 21,19 3,19 3,7|3,10 21,10",
"chat":"3,17 3,6 5,4 19,4 21,6 21,16 19,18 9,18 4,21 4,17 3,17",
"model":"12,2 21,7 21,17 12,22 3,17 3,7 12,2|3,7 12,12 21,7|12,12 12,22|7.5,4.5 16.5,9.5",
"note":"r4,3,16,18,2|8,8 16,8|8,12 16,12|8,16 13,16",
"more":"o5,12,1|o12,12,1|o19,12,1",
"code":"7,7 2,12 7,17|17,7 22,12 17,17|14,4 10,20",
"book":"12,6 8,4 2,4 2,18 8,18 12,20 16,18 22,18 22,4 16,4 12,6 12,20",
"image":"r3,3,18,18,3|o9,9,1.8|4,18 9,13.5 12,16.5 17,11 21,15",
"copy":"r8,8,13,13,2|15,5 15,3 3,3 3,15 5,15",
"edit":"4,15 16,3 21,8 9,20 3,21 4,15|13,6 18,11",
"audio":"3,9 7,9 12,5 12,19 7,15 3,15 3,9|16,8 18,12 16,16|19,5 21,8 22,12 21,16 19,19",
"again":"20,10 19,7 16,4 10,3 6,5 3,10 4,16 8,20 14,21 19,18|20,4 20,10 14,10",
"pin":"9,3 20,14 15,14 10,18 6,14 10,9 9,3|3,21 8,16",
"clock":"o12,12,9|12,7 12,12 16,14","check":"4,12 10,18 21,6",
"download":"12,3 12,15|7,10 12,15 17,10|4,16 4,21 20,21 20,16",
"logout":"9,4 4,4 4,20 9,20|10,12 21,12|16,7 21,12 16,17",
"branch":"o6,5,2|o18,6,2|o6,19,2|6,7 6,17|6,16 9,13 15,12 18,9 18,8",
"star":"12,2 14.5,9.5 22,12 14.5,14.5 12,22 9.5,14.5 2,12 9.5,9.5 12,2",
"trash":"4,7 20,7|6,7 7,21 17,21 18,7|9,7 9,3 15,3 15,7|10,11 10,17|14,11 14,17",
"attach":"18,9 10,17 7,17 6,14 15,5 18,4 21,6 21,9 10,20 6,21 3,19 2,15 4,11 13,2",
"arrow":"4,12 20,12|14,6 20,12 14,18",
"cloud":"6,18 4,18 2,16 2,12 5,10 7,10 8,6 11,4 15,4 18,7 18,10 21,11 22,15 20,18 18,18|8,16 11,19 16,13"
}


def icon(name, color=INK, size=20):
    pm = QPixmap(size*2, size*2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(size/12, size/12)
    if name == "moon":
        p.setPen(NOPEN)
        a,b = QPainterPath(), QPainterPath()
        a.addEllipse(QRectF(1,2,20,20))
        b.addEllipse(QRectF(7,-3,19,19))
        p.setBrush(QColor(color))
        p.drawPath(a.subtracted(b))
        p.setBrush(QColor(SUN))
        p.drawEllipse(QPointF(17.2,6.8), 4,4)
    elif name == "google":
        for col, start, degrees in [("#4285f4",-50,50),("#34a853",-145,95),("#fbbc05",-210,65),("#ea4335",-315,105)]:
            p.setPen(QPen(QColor(col),3.8,Qt.PenStyle.SolidLine,Qt.PenCapStyle.FlatCap))
            p.drawArc(QRectF(3,3,18,18), start*16, degrees*16)
        p.fillRect(QRectF(12,10.4,10.8,3.8),QColor("#4285f4"))
    else:
        p.setPen(QPen(QColor(color),1.75,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap,Qt.PenJoinStyle.RoundJoin))
        if name in ("more", "stop"):
            p.setBrush(QColor(color))
        for stroke in ICONS[name].split("|"):
            if stroke.startswith("o"):
                x,y,r = map(float,stroke[1:].split(","))
                p.drawEllipse(QPointF(x,y),r,r)
            elif stroke.startswith("r"):
                x,y,w,h,r = map(float,stroke[1:].split(","))
                p.drawRoundedRect(QRectF(x,y,w,h),r,r)
            else:
                p.drawPolyline(QPolygonF([QPointF(*map(float, pair.split(","))) for pair in stroke.split()]))
    p.end()
    pm.setDevicePixelRatio(2.0)
    return QIcon(pm)


def mark(name, size=24, color=INK):
    w = QLabel()
    w.setPixmap(icon(name,color,size).pixmap(QSize(size,size)))
    w.setFixedSize(size,size)
    return w


def radial(p, x, y, radius, ink, alpha):
    glow = QRadialGradient(x,y,radius)
    a = QColor(ink)
    a.setAlpha(alpha)
    glow.setColorAt(0,a)
    a.setAlpha(0)
    glow.setColorAt(1,a)
    p.setBrush(QBrush(glow))
    p.setPen(NOPEN)
    p.drawEllipse(QPointF(x,y),radius,radius)


def scenery(p, w, h, strong):
    p.fillRect(0,0,w,h,QColor(PAPER))
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    radial(p, w*.88,h*.02,w*.4, "#fffdf4",220)
    radial(p, w*.05,h*.65,w*.4, "#9eaf89",105 if strong else 55)
    radial(p, w*.9,h*.96,w*.42,SUN,72 if strong else 45)
    p.save()
    p.scale(w/1240,h/780)
    if not strong:
        p.setOpacity(.18)
    x,y = (332,342) if strong else (1005,575)
    radial(p,x,y,310,SUN,75)
    radial(p,x,y,163,"#ffad78",115)
    if strong:
        p.setPen(QPen(QColor(255,253,237,155),1))
        p.setBrush(NOBRUSH)
        for i in range(3):
            p.drawEllipse(QPointF(x,y),152+40*i,152+40*i)
        gradient = QLinearGradient(0,y-117,0,y+97)
        gradient.setColorAt(0,QColor(SUN))
        gradient.setColorAt(1,QColor("#ffbc8a"))
        p.setPen(NOPEN)
        p.setBrush(gradient)
        p.drawEllipse(QPointF(x,y),113,113)
        p.setPen(QPen(QColor(INK),2.5,Qt.PenStyle.SolidLine,Qt.PenCapStyle.RoundCap))
        for a,b,r in [(116,289,10),(153,251,7),(186,278,6),(487,201,11),(533,223,7),(571,173,6)]:
            path=QPainterPath(QPointF(a-r,b-r*.4))
            path.quadTo(a-r*.2,b-r*.2,a,b+r*.3)
            path.quadTo(a+r*.35,b-r*.6,a+r,b-r*.75)
            p.drawPath(path)
    p.translate(0,0 if strong else 221)
    layers=[
        ("#adb39c",[(0,335),(140,360),(250,440),(340,410),(450,399),(520,370),(670,330),(820,435),(1020,350),(1240,335)]),
        ("#8e9e88",[(0,390),(95,434),(205,421),(278,467),(441,460),(538,412),(645,413),(788,393),(985,485),(1240,332)]),
        ("#657f70",[(0,380),(134,450),(245,514),(375,523),(515,471),(590,480),(765,427),(930,482),(1060,458),(1240,435)]),
        ("#425f52",[(0,455),(97,505),(193,541),(313,555),(509,533),(697,471),(856,491),(965,558),(1153,535),(1240,480)])]
    rng=random.Random(274)
    def ground(col, points, jitter, gradient=True):
        line=QPainterPath(QPointF(-5,points[0][1]))
        for (xa,ya),(xb,yb) in zip(points,points[1:]):
            for a in range(xa,xb,3 if xb>xa else -3):
                k=(a-xa)/(xb-xa)
                level=ya+(yb-ya)*(1-math.cos(math.pi*k))/2
                line.lineTo(a,level+jitter*(math.sin(a/11)+rng.uniform(-.9,.9)+math.sin(a/22)))
        line.lineTo(points[-1][0]+3,points[-1][1])
        line.lineTo(1250,790)
        line.lineTo(-5,790)
        line.closeSubpath()
        g=QLinearGradient(0,min(t[1] for t in points),0,580)
        g.setColorAt(0,QColor(col))
        g.setColorAt(1,QColor("#dad2b6"))
        p.setBrush(g if gradient else QColor(col))
        p.setPen(NOPEN)
        p.drawPath(line)
    for index,(col,pts) in enumerate(layers):
        ground(col,pts,3.8-index*.5)
    lake=QLinearGradient(0,557,0,780)
    lake.setColorAt(0,QColor("#f3dfbf"))
    lake.setColorAt(1,QColor("#97ac91"))
    p.fillRect(QRectF(0,557,1240,223),lake)
    for i in range(190):
        a,b=rng.randrange(0,1240),rng.randrange(558,780)
        p.setPen(QPen(QColor(255,247,219,130),rng.uniform(.4,2)))
        p.drawLine(a,b,a+rng.randint(7,81),b)
    for i in range(56):
        a,b=rng.randrange(258,410),rng.randrange(558,715)
        p.setPen(QPen(QColor(255,169,107,135),rng.uniform(.3,2.5)))
        p.drawLine(a,b,a+rng.randint(4,58),b)
    ground("#587763",[(0,511),(101,559),(239,580),(264,590),(163,620),(241,665),(345,749),(432,786),(612,782),(705,698),(745,660),(583,618),(515,610),(503,606),(608,587),(684,543),(899,489),(1240,565)],1,False)
    ground(INK,[(0,580),(93,637),(200,670),(362,747),(425,784),(659,800),(734,725),(1007,639),(1240,604)],2,False)
    def tree(a,b,s,colour):
        p.setPen(NOPEN)
        p.setBrush(QColor(colour))
        p.drawRect(QRectF(a-s*.012,b-s*.9,s*.024,s*.95))
        for n in range(13):
            z=n/13
            width=s*(.025+z*.16)*rng.uniform(.65,1.3)
            yy=b-s+z*s*.75
            p.drawPolygon(QPolygonF([QPointF(a,yy),QPointF(a-width,yy+s*.18),QPointF(a,yy+s*.15),QPointF(a+width,yy+s*.18)]))
    if strong:
        for i in range(52):
            a=rng.randint(-30,209)
            tree(a,530+a*.24, rng.uniform(.38,1)*(140-a*.55),"#587763")
        for i in range(65):
            a=rng.randint(-38,327)
            tree(a,602+a*.47,rng.uniform(.28,1)*(230-a*.60),INK)
        for a in (15,78,111,173):
            tree(a,630+a*.46,247-a*.63,INK)
    p.restore()


class Scene(QWidget):
    def __init__(self, strong=False):
        super().__init__()
        self.strong = strong
        self.bg = None
    def paintEvent(self,event):
        if not self.bg or self.bg.size()!=self.size():
            self.bg=QPixmap(self.size())
            paint=QPainter(self.bg)
            scenery(paint,self.width(),self.height(),self.strong)
            paint.end()
        p=QPainter(self)
        p.drawPixmap(0,0,self.bg)
        if self.strong:
            for panel in self.findChildren(QFrame,"glass"):
                area=QRectF(panel.geometry())
                clip=QPainterPath()
                clip.addRoundedRect(area,30,30)
                p.setClipPath(clip)
                p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform)
                small=self.bg.scaled(max(10,self.width()//32), max(10,self.height()//32), Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.SmoothTransformation)
                p.drawPixmap(self.rect(),small)
        p.end()


def box(orientation="v", parent=None, margins=0, gap=0):
    result=(QHBoxLayout if orientation=="h" else QVBoxLayout)(parent)
    result.setSpacing(gap)
    result.setContentsMargins(*((margins,)*4 if isinstance(margins,int) else margins))
    return result


def frame(kind="plain", orientation="v", margins=0, gap=0):
    w=QFrame()
    w.setObjectName(kind)
    return w, box(orientation,w,margins,gap)


def label(t,size=15,color=INK,bold=False,serif=False,wrap=False):
    w=QLabel()
    w.setTextFormat(Qt.TextFormat.PlainText)
    w.setText(t)
    w.setWordWrap(wrap)
    font=QFont("Liberation Serif" if serif else "Lato")
    font.setPixelSize(size)
    font.setWeight(QFont.Weight.Bold if bold else QFont.Weight.Normal)
    w.setFont(font)
    w.setStyleSheet(f"color:{color}; background:transparent; border:0;")
    return w


def btn(text="",name=None,slot=None,kind="clear",tip="",size=18):
    b=QPushButton(text)
    b.setObjectName(kind)
    b.setCursor(HAND)
    if name:
        b.setIcon(icon(name, PAPER if kind=="primary" else INK,size))
        b.setIconSize(QSize(size,size))
    if slot:
        b.clicked.connect(lambda checked=False:slot())
    if tip:
        b.setToolTip(tip)
    if not text:
        b.setFixedSize(34,34)
        b.setAccessibleName(tip or name)
    return b


def shadow(widget, radius=42, alpha=28, y=8):
    effect=QGraphicsDropShadowEffect(widget)
    effect.setBlurRadius(radius)
    effect.setColor(QColor(45,73,59,alpha))
    effect.setOffset(0,y)
    widget.setGraphicsEffect(effect)


def scroll():
    s=QScrollArea()
    s.setFrameShape(QFrame.Shape.NoFrame)
    s.setWidgetResizable(True)
    s.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
    body=QWidget()
    content=box("v",body)
    content.setAlignment(TOP)
    s.setWidget(body)
    return s,content


def clear(layout):
    while layout.count():
        t=layout.takeAt(0)
        if t.widget():
            t.widget().hide()
            t.widget().deleteLater()
        if t.layout():
            clear(t.layout())


def dialog(parent,title,w=485):
    d=QDialog(parent)
    d.setWindowTitle(title+" • Nila")
    d.setMinimumWidth(w)
    l=box("v",d,24,12)
    l.addWidget(label(title,29,INK,False,True))
    return d,l


QSS="""
QWidget {color:#2D493B;selection-color:#fffaf1;selection-background-color:#446350;}
QWidget,QLabel,QFrame,QAbstractScrollArea,QScrollArea>QWidget>QWidget{background:transparent;border:none;}
QDialog,QMessageBox,QInputDialog,QMenu,QComboBox QAbstractItemView {background:#F9F3E8;}
QMenu {border:1px solid #d7d4c3;padding:6px;}
QMenu::item {padding:8px 21px 8px 12px;border-radius:6px;}
QMenu::item:selected {background:#e6e7d7;}
QToolTip {padding:6px;color:#fff9ef;background:#2d493b;border:0;}
QFrame#glass {background:rgba(255,253,246,193);border:1px solid rgba(255,255,255,215);border-radius:30px;}
QFrame#side {background:rgba(233,228,211,198);border-right:1px solid rgba(45,73,59,27);}
QFrame#compose {background:rgba(255,253,246,232);border:1px solid rgba(255,255,255,240);border-radius:25px;}
QFrame#assistant {background:rgba(255,252,244,182);border-radius:16px;}
QFrame#user {background:#dfe5d5;border-radius:17px;}
QFrame#tag {background:rgba(45,73,59,15);border-radius:11px;}
QFrame#line {background:rgba(45,73,59,32);max-height:1px;min-height:1px;}
QPushButton {padding:8px 13px;border-radius:12px;background:rgba(45,73,59,16);font:600 14px 'Lato';min-height:18px;}
QPushButton:hover {background:rgba(45,73,59,31);}
QPushButton:disabled {color:#92988a;}
QPushButton#clear {background:transparent;padding:6px 7px;border-radius:10px;}
QPushButton#clear:hover,QPushButton#nav:hover {background:rgba(45,73,59,20);}
QPushButton#nav,QPushButton#selected {padding:10px 9px;text-align:left;background:transparent;border-radius:11px;}
QPushButton#selected {background:rgba(45,73,59,26);}
QPushButton#primary {background:#2D493B;color:#fffaf0;border-radius:15px;padding:11px 15px;font: bold 15px 'Lato';}
QPushButton#primary:hover{background:#426451;}
QPushButton#accent {background:#FF7F50;color:#23392E;border-radius:16px;padding:10px 14px;font:bold 15px 'Lato';}
QPushButton#accent:hover {background:#ff9069;}
QPushButton#go{background:#FF7F50;border-radius:20px;min-height:40px;max-height:40px;min-width:40px;padding:0;}
QPushButton#go:hover{background:#ff966a;}
QPushButton#soft {background:rgba(255,253,248,137);border:1px solid rgba(45,73,59,35);border-radius:16px;padding:8px 13px;}
QPushButton#soft:hover,QPushButton#tile:hover {background:#fffaf3;border:1px solid #c4cbba;}
QPushButton#tile{background:rgba(255,253,246,130);border:1px solid rgba(255,255,255,205);text-align:left;border-radius:17px;padding:13px 14px;}
QPushButton#clear:checked,QPushButton#soft:checked {background:#ffdabf;border:1px solid #faaf88;}
QPushButton#danger {color:#933e26;background:#f8e1d6;}
QLineEdit,QComboBox,QTextEdit#field,QPlainTextEdit#field {background:#fffcf6;border-radius:11px;border:1px solid #d4d4c3;padding:9px;}
QLineEdit#find {background:rgba(255,252,241,125);padding:9px;border:1px solid rgba(45,73,59,25);border-radius:12px;}
QComboBox {padding:7px 12px;min-width:74px;}
QComboBox::drop-down {border:none;padding-right:7px;}
QComboBox::down-arrow {image:none;width:0;height:0;}
QComboBox QAbstractItemView {padding:5px;selection-background-color:#2D493B;selection-color:#fffaf1;}
QPlainTextEdit#prompt {font:17px 'Lato';border:none;padding:2px;background:transparent;}
QScrollBar:vertical {width:7px;background:transparent;margin:2px;}
QScrollBar::handle:vertical {background:rgba(45,73,59,60);min-height:22px;border-radius:3px;}
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical{height:0;}
QCheckBox {spacing:8px;}
QCheckBox::indicator {width:16px;height:16px;border:1px solid #9eaf99;background:#fffaf1;border-radius:5px;}
QCheckBox::indicator:checked {background:#2D493B;border:3px solid #acb9a1;}
"""
