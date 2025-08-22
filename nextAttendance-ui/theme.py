import os
from PyQt5.QtCore import Qt, QEvent, QEasingCurve, QPropertyAnimation, QObject, QTimer
from PyQt5.QtGui import QColor
from PyQt5.QtWidgets import (
    QFrame, QApplication, QPushButton, QGraphicsDropShadowEffect, QWidget
)
from aurora import AuroraWidget

# ---------- Theme loader ----------
def apply_theme(app: QApplication):
    qss_path = os.path.join(os.path.dirname(__file__), "styles", "theme.qss")
    try:
        with open(qss_path, "r", encoding="utf-8") as f:
            app.setStyleSheet(f.read())
    except Exception:
        pass

# ---------- Card helper ----------
def make_card(frame: QFrame) -> QFrame:
    frame.setObjectName("card")
    return frame

# ---------- Aurora background (maximize/HiDPI proof) ----------
class _ResizeFilter(QObject):
    def __init__(self, on_resize): super().__init__(); self._cb = on_resize
    def eventFilter(self, obj, ev):
        if ev.type() in (
            QEvent.Resize, QEvent.Show, QEvent.Move,
            QEvent.LayoutRequest, QEvent.PolishRequest,
            QEvent.WindowStateChange, QEvent.ScreenChangeInternal
        ):
            try: self._cb()
            except Exception: pass
        return False

def attach_aurora(host: QWidget):
    """
    Mount a full-area aurora under the UI and keep it fitted even after maximize,
    DPI/screen changes, etc.

    Strategy:
      - Prefer parenting to centralWidget() so coordinates match content.
      - Else parent to the top-level window/dialog.
      - Re-fit on a wide set of events + a tiny periodic check.
    """
    if not isinstance(host, QWidget):
        return None

    top = host.window()
    central = getattr(top, "centralWidget", lambda: None)()
    base = central if isinstance(central, QWidget) else top

    aw = AuroraWidget(base, fps=24)
    aw.setObjectName("auroraLayer")
    aw.setAttribute(Qt.WA_TransparentForMouseEvents, True)
    aw.setAttribute(Qt.WA_TranslucentBackground, True)
    aw.setAutoFillBackground(False)

    def _fit():
        # Fill exactly the base area (central widget or whole window/dialog)
        try:
            aw.setGeometry(base.rect())
            aw.lower()  # keep under normal content in same parent
        except Exception:
            pass

    # Event-driven fits
    filt = _ResizeFilter(_fit)
    base.installEventFilter(filt)
    if top is not base:
        top.installEventFilter(filt)

    # Also react to screen/DPI changes if available
    try:
        wh = top.windowHandle()
        if wh is not None:
            wh.screenChanged.connect(lambda *_: QTimer.singleShot(0, _fit))
    except Exception:
        pass

    # Initial & delayed fits (handles maximize/restore settling and HiDPI)
    QTimer.singleShot(0, _fit)
    QTimer.singleShot(50, _fit)
    QTimer.singleShot(200, _fit)

    # Keep-alive: if user drags/maximizes and some platforms skip events
    keeper = QTimer(aw)
    keeper.setInterval(400)   # light touch
    keeper.timeout.connect(_fit)
    keeper.start()
    aw._keeper = keeper  # hold ref

    return aw

# ---------- Button hover "pop" effect ----------
class _HoverPop(QObject):
    def eventFilter(self, obj, ev):
        if not isinstance(obj, QPushButton):
            return False
        if ev.type() == QEvent.Enter:
            self._ensure_shadow(obj)
            self._animate(obj, to_blur=28, to_y=6, to_opacity=0.35, dur=150)
        elif ev.type() == QEvent.Leave:
            self._ensure_shadow(obj)
            self._animate(obj, to_blur=16, to_y=2, to_opacity=0.18, dur=130)
        return False

    def _ensure_shadow(self, btn: QPushButton):
        fx = btn.graphicsEffect()
        if not isinstance(fx, QGraphicsDropShadowEffect):
            fx = QGraphicsDropShadowEffect(btn)
            fx.setOffset(0, 2)
            fx.setBlurRadius(16)
            fx.setColor(Qt.black)
            btn.setGraphicsEffect(fx)

    def _animate(self, btn: QPushButton, to_blur, to_y, to_opacity, dur=160):
        fx = btn.graphicsEffect()
        if not isinstance(fx, QGraphicsDropShadowEffect):
            return
        a1 = QPropertyAnimation(fx, b"blurRadius", btn)
        a1.setDuration(dur); a1.setEasingCurve(QEasingCurve.OutCubic)
        a1.setStartValue(fx.blurRadius()); a1.setEndValue(to_blur)

        a2 = QPropertyAnimation(fx, b"yOffset", btn)
        a2.setDuration(dur); a2.setEasingCurve(QEasingCurve.OutCubic)
        try: cur_y = fx.yOffset()
        except Exception: cur_y = 2
        a2.setStartValue(cur_y); a2.setEndValue(to_y)

        a3 = QPropertyAnimation(fx, b"color", btn)
        a3.setDuration(dur); a3.setEasingCurve(QEasingCurve.OutCubic)
        start_c = fx.color(); end_c = QColor(start_c); end_c.setAlphaF(float(to_opacity))
        a3.setStartValue(start_c); a3.setEndValue(end_c)

        btn._hoverAnims = [a1, a2, a3]
        for a in btn._hoverAnims: a.start()

_hover_filter = _HoverPop()

def attach_button_pop(root_widget):
    for b in root_widget.findChildren(QPushButton):
        b.setCursor(Qt.PointingHandCursor)
        b.installEventFilter(_hover_filter)
