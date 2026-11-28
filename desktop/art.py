"""Resolution-independent landscape artwork, drawn locally without network assets."""
import math
import random

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import QWidget


def polygon(p, points, color):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in points]))


def planet(p, x, y, r, color, rings=False):
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(color))
    p.drawEllipse(QPointF(x, y), r, r)
    p.setBrush(QColor(255, 255, 255, 24))
    p.drawEllipse(QRectF(x - r * .75, y - r * .85, r * .9, r * .65))
    if rings:
        p.save()
        p.translate(x, y)
        p.rotate(-23)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(QColor("#c4a9ec"), r * .15))
        p.drawEllipse(QRectF(-r * 1.6, -r * .4, r * 3.2, r * .8))
        p.restore()


def scene(p, world, width=300, height=130):
    p.save()
    p.scale(width / 300, height / 130)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    backgrounds = {"space": "#272b51", "animals": "#d6eee4", "science": "#dceef7", "world": "#f6e9d4", "sports": "#f7e1e5", "brain": "#e9e0f6"}
    p.fillRect(QRectF(0, 0, 300, 130), QColor(backgrounds[world]))
    if world == "space":
        rng = random.Random(2)
        for _ in range(32):
            x, y = rng.randrange(300), rng.randrange(130)
            p.setPen(QPen(QColor("#c9c3ee"), 1.4))
            p.drawPoint(QPointF(x, y))
        planet(p, 210, 64, 33, "#a190db", True)
        planet(p, 74, 102, 24, "#6f8bc7")
        polygon(p, [(122, 88), (136, 38), (152, 86), (136, 77)], "#f4f1ff")
        polygon(p, [(130, 87), (136, 104), (142, 87)], "#efc48c")
        planet(p, 136, 61, 5, "#8fa8cf")
    elif world == "animals":
        planet(p, 235, 26, 16, "#f6e2a6")
        polygon(p, [(0, 110), (83, 66), (160, 97), (230, 60), (300, 100), (300, 130), (0, 130)], "#aad6bd")
        polygon(p, [(0, 130), (0, 117), (180, 79), (300, 117), (300, 130)], "#7ab79a")
        for x, y, scale in [(62, 60, 1), (247, 76, .8), (35, 85, .65)]:
            p.fillRect(QRectF(x - 3, y + 15, 6, 35), QColor("#6c9278"))
            for dy in (0, 17):
                polygon(p, [(x, y - 31 * scale + dy), (x - 24 * scale, y + 22 * scale + dy), (x + 24 * scale, y + 22 * scale + dy)], "#468b73")
        planet(p, 160, 89, 15, "#f1c291")
        polygon(p, [(146, 81), (148, 65), (158, 76)], "#b78260")
        polygon(p, [(163, 76), (175, 66), (174, 86)], "#b78260")
        p.setPen(QPen(QColor("#64564d"), 2.8))
        p.drawPoint(QPointF(155, 88)); p.drawPoint(QPointF(166, 88))
    elif world == "science":
        for x, y, r in [(57, 28, 5), (220, 28, 7), (242, 60, 4), (80, 92, 4)]:
            planet(p, x, y, r, "#aad0e2")
        p.setPen(QPen(QColor("#88b9d3"), 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for angle in (0, 60, 120):
            p.save(); p.translate(223, 88); p.rotate(angle); p.drawEllipse(QRectF(-29, -10, 58, 20)); p.restore()
        planet(p, 223, 88, 5, "#7970bc")
        polygon(p, [(122, 20), (155, 20), (155, 57), (181, 106), (177, 117), (101, 117), (96, 106), (122, 57)], "#f4faff")
        polygon(p, [(113, 81), (164, 81), (177, 107), (174, 112), (104, 112), (101, 107)], "#78bfb7")
        planet(p, 133, 94, 5, "#b6e7d6"); planet(p, 147, 105, 3, "#b6e7d6")
        p.fillRect(QRectF(117, 16, 43, 7), QColor("#95aaca"))
    elif world == "world":
        planet(p, 234, 30, 21, "#efd29c")
        polygon(p, [(0, 130), (58, 69), (102, 113), (154, 39), (227, 113), (300, 82), (300, 130)], "#ccba9b")
        polygon(p, [(154, 39), (127, 76), (150, 66), (167, 77), (180, 69)], "#fff7e8")
        polygon(p, [(0, 130), (0, 107), (65, 86), (158, 130), (242, 90), (300, 108), (300, 130)], "#92b9a8")
        p.setPen(QPen(QColor("#8094a0"), 3)); p.drawLine(77, 48, 77, 100)
        polygon(p, [(79, 48), (107, 57), (79, 66)], "#cf837e")
    elif world == "sports":
        p.setPen(QPen(QColor("#d4a3af"), 3)); p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(207, 22, 38, 13)); p.drawLine(245, 28, 245, 113)
        polygon(p, [(0, 130), (0, 110), (300, 89), (300, 130)], "#ce9caa")
        planet(p, 119, 77, 36, "#f0b77c")
        p.setPen(QPen(QColor("#b77b61"), 2))
        p.drawEllipse(QRectF(101, 41, 35, 72)); p.drawLine(83, 77, 155, 77)
        polygon(p, [(202, 36), (204, 57), (239, 57), (242, 36)], "#efcfda")
    else:
        for x, y, size, color, rotation in [(77, 77, 54, "#b5a1d3", -15), (142, 52, 53, "#f1d09a", 15), (206, 87, 55, "#9ebfc1", -8)]:
            p.save(); p.translate(x, y); p.rotate(rotation); p.setBrush(QColor(color)); p.setPen(Qt.PenStyle.NoPen); p.drawRoundedRect(QRectF(-size / 2, -size / 2, size, size), 9, 9)
            p.setPen(QColor("#ffffff")); p.setFont(QFont("Segoe UI", 25, QFont.Weight.Bold)); p.drawText(QRectF(-size / 2, -size / 2, size, size), Qt.AlignmentFlag.AlignCenter, {77: "?", 142: "+", 206: "÷"}[x]); p.restore()
    p.restore()


class WorldArt(QWidget):
    def __init__(self, world, parent=None):
        super().__init__(parent)
        self.world = world
        self.setMinimumHeight(114)
        self.setMaximumHeight(130)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        path = QPainterPath(); path.addRoundedRect(QRectF(self.rect()), 13, 13)
        p.setClipPath(path)
        scene(p, self.world, self.width(), self.height())


class AdventureMap(QWidget):
    activated = Signal(str)

    def __init__(self, unlocked, animated=True):
        super().__init__()
        self.unlocked = unlocked
        self.phase = 0
        self.setMinimumHeight(315)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName("Adventure map. Select a world to begin.")
        self.positions = [(0.17, .57), (.39, .38), (.62, .54), (.82, .33)]
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.tick)
        if animated:
            self.timer.start(80)

    def tick(self):
        self.phase += .045
        self.update()

    def paintEvent(self, event):
        p = QPainter(self); p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        path = QPainterPath(); path.addRoundedRect(QRectF(self.rect()), 18, 18); p.setClipPath(path)
        grad = QLinearGradient(0, 0, w, h); grad.setColorAt(0, QColor("#222942")); grad.setColorAt(1, QColor("#37305a")); p.fillRect(self.rect(), grad)
        rng = random.Random(72)
        for i in range(90):
            alpha = int(65 + 70 * (.5 + .5 * math.sin(self.phase + i)))
            p.setPen(QPen(QColor(202, 198, 237, alpha), 1.5 if i % 5 else 2.5))
            p.drawPoint(QPointF(rng.random() * w, rng.random() * h))
        p.setPen(QColor("#c1b7ec")); p.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold)); p.drawText(27, 32, "YOUR ADVENTURE MAP")
        p.setFont(QFont("Segoe UI", 20, QFont.Weight.Bold)); p.setPen(QColor("#ffffff")); p.drawText(26, 65, "Big worlds. Little discoveries.")
        p.setPen(QPen(QColor("#71628f"), 1.6, Qt.PenStyle.DashLine))
        route = QPainterPath()
        coords = [(x * w, y * h + 10) for x, y in self.positions]
        route.moveTo(*coords[0])
        for index in range(1, 4):
            x1, y1 = coords[index - 1]; x2, y2 = coords[index]
            route.cubicTo(x1 + 55, y1 - 30, x2 - 65, y2 + 30, x2, y2)
        p.drawPath(route)
        labels = [("Space Explorer", "space", "#b3a0ec"), ("Animal Kingdom", "animals", "#91c3ac"), ("Science Lab", "science", "#99c7de"), ("World Explorer", "world", "#e2bc86")]
        for i, ((x, y), (label, world, color)) in enumerate(zip(coords, labels)):
            offset = math.sin(self.phase + i) * 2
            p.save(); p.translate(x, y + offset)
            p.setBrush(QColor(8, 12, 26, 50)); p.setPen(Qt.PenStyle.NoPen); p.drawEllipse(QRectF(-45, 33, 90, 13))
            polygon(p, [(-48, 9), (0, 29), (48, 9), (23, 48), (-5, 59), (-28, 40)], "#61557f")
            polygon(p, [(-48, 9), (-18, -10), (26, -9), (48, 9), (0, 29)], color)
            if world == "space":
                planet(p, 0, -17, 22, "#b4a4e2", True)
            elif world == "animals":
                p.fillRect(QRectF(-4, -33, 7, 43), QColor("#608c79"))
                polygon(p, [(0, -64), (-24, -19), (24, -19)], "#5c9b84")
                polygon(p, [(0, -45), (-29, -1), (29, -1)], "#69aa8e")
            elif world == "science":
                polygon(p, [(-9, -49), (8, -49), (8, -25), (26, 4), (-26, 4), (-9, -25)], "#c5ddec")
                polygon(p, [(-16, -10), (15, -10), (23, 4), (-23, 4)], "#77b2c4")
            else:
                polygon(p, [(-29, 7), (0, -48), (30, 7)], "#be9f7c")
                polygon(p, [(0, -48), (-13, -24), (1, -29), (10, -22), (15, -22)], "#eee5d7")
            p.setPen(QColor("#eeebf8")); p.setFont(QFont("Segoe UI", 9, QFont.Weight.DemiBold)); p.drawText(QRectF(-85, 65, 170, 23), Qt.AlignmentFlag.AlignCenter, label)
            p.restore()
        p.setFont(QFont("Segoe UI", 9)); p.setPen(QColor("#afa6c5")); p.drawText(27, h - 20, "Choose a world. Follow your curiosity.")
        p.end()

    def mousePressEvent(self, event):
        for i, (x, y) in enumerate(self.positions):
            if abs(event.position().x() - x * self.width()) < 75 and abs(event.position().y() - (y * self.height() + 20)) < 80:
                self.activated.emit(("space", "animals", "science", "world")[i])
                return
