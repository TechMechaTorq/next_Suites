from PyQt5.QtCore import Qt, QTimer, QPoint, QRect, QRectF
from PyQt5.QtGui import QPainter, QPainterPath, QPixmap
from PyQt5.QtWidgets import QFrame, QWidget, QGraphicsDropShadowEffect

class GlassFrame(QFrame):
    """
    Frosted 'glass' card:
      • Blurs what's behind (aurora) and shows a soft white tint
      • Rounded corners + subtle border + soft shadow
    """
    def __init__(self, parent: QWidget = None, radius: int = 18):
        super().__init__(parent)
        self._radius = radius
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setAutoFillBackground(False)
        self.setObjectName("loginCard")   # keep same object name for QSS

        # Soft drop shadow
        sh = QGraphicsDropShadowEffect(self)
        sh.setOffset(0, 18)
        sh.setBlurRadius(42)
        sh.setColor(Qt.black)
        self.setGraphicsEffect(sh)

        # Refresh periodically (cheap because we blur a downscaled copy)
        self._timer = QTimer(self)
        self._timer.setInterval(80)
        self._timer.timeout.connect(self.update)
        self._timer.start()

    # ---- internal helpers ----
    def _grab_backdrop(self) -> QPixmap:
        top = self.window()
        if not isinstance(top, QWidget):
            return QPixmap()

        # Prefer the aurora layer if present (named in theme.attach_aurora)
        src_widget = top.findChild(QWidget, "auroraLayer") or top
        full = src_widget.grab()

        # This card's rect in src coords
        gp = self.mapToGlobal(QPoint(0, 0))
        sp = src_widget.mapFromGlobal(gp)
        rect = QRect(sp, self.size()).intersected(full.rect())
        if rect.isEmpty():
            return QPixmap()
        return full.copy(rect)

    def _blur_pixmap(self, pm: QPixmap) -> QPixmap:
        """Fast blur by downsampling then upsampling."""
        if pm.isNull():
            return pm
        w, h = pm.width(), pm.height()
        if w < 4 or h < 4:
            return pm
        factor = 6  # smaller => stronger blur (e.g., 4)
        small = pm.scaled(max(1, w // factor), max(1, h // factor),
                          Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        return small.scaled(w, h, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)

    # ---- painting ----
    def paintEvent(self, e):
        r = self.rect()
        if r.isEmpty():
            return

        path = QPainterPath()
        path.addRoundedRect(QRectF(r), float(self._radius), float(self._radius))  # QRectF fix

        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform, True)
        p.setClipPath(path)

        # Backdrop blur
        src = self._grab_backdrop()
        if not src.isNull():
            p.drawPixmap(0, 0, self._blur_pixmap(src))

        # Frosted tint
        p.setOpacity(0.16)         # increase for stronger glass (0.20–0.28)
        p.fillRect(r, Qt.white)

        # Border
        p.setOpacity(0.22)
        p.setPen(Qt.white)
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.end()
