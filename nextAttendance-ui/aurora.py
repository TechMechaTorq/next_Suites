from PyQt5.QtWidgets import QWidget
from PyQt5.QtCore import Qt, QTimer, QRectF
from PyQt5.QtGui import QPainter, QRadialGradient, QColor, QBrush
import math, random

class AuroraWidget(QWidget):
    """Soft moving blobs: crimson/rose/burgundy on near-black."""
    def __init__(self, parent=None, fps=24):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents, True)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self._t = 0.0
        self._dt = 1.0 / float(max(1, fps))

        # Dull reds with subtle alpha
        self._colors = [
            QColor(190, 18, 60, 85),   # rose-700
            QColor(239, 68, 68, 70),   # red-500
            QColor(244, 63, 94, 60),   # rose-500
            QColor(127, 29, 29, 55),   # red-900 (deep, very subtle)
        ]

        self._blobs = []
        rng = random.Random(77)
        for i in range(6):
            c = self._colors[i % len(self._colors)]
            self._blobs.append({
                "color": c,
                "ampx": 0.30 + 0.05 * rng.random(),
                "ampy": 0.30 + 0.05 * rng.random(),
                "wx": 0.18 + 0.10 * rng.random(),   # slower sweep
                "wy": 0.16 + 0.10 * rng.random(),
                "phase": rng.random() * math.tau,
                "radius": 0.48 + 0.10 * rng.random(),
            })

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._step)
        self._timer.start(int(1000 / fps))

    def _step(self):
        self._t += self._dt
        self.update()

    def paintEvent(self, ev):
        if self.width() <= 0 or self.height() <= 0: return
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform, True)
        p.setCompositionMode(QPainter.CompositionMode_Plus)

        W, H = self.width(), self.height()
        s = min(W, H)
        cx, cy = W * 0.5, H * 0.5

        for b in self._blobs:
            x = cx + b["ampx"] * W * math.sin(self._t * b["wx"] + b["phase"])
            y = cy + b["ampy"] * H * math.cos(self._t * b["wy"] + b["phase"] * 0.7)
            r = max(120.0, b["radius"] * s)

            grad = QRadialGradient(x, y, r)
            col = b["color"]
            center = QColor(col.red(), col.green(), col.blue(), col.alpha())
            edge = QColor(col.red(), col.green(), col.blue(), 0)
            grad.setColorAt(0.0, center)
            grad.setColorAt(0.65, QColor(center.red(), center.green(), center.blue(), int(center.alpha()*0.42)))
            grad.setColorAt(1.0, edge)

            p.setBrush(QBrush(grad))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QRectF(x - r, y - r, 2*r, 2*r))
        p.end()
