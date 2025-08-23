from PyQt5.QtWidgets import QVBoxLayout, QLabel, QPushButton, QHBoxLayout, QProgressBar, QFrame
from PyQt5.QtCore import QTimer
from theme import make_card, attach_button_pop
from .base_panel import BasePanel
from utils import api

class WifiProgressPanel(BasePanel):
    """Alternative progress screen (same logic; with spinner)."""
    panel_title = "Applying Wi-Fi"
    panel_subtitle = ""
    panel_back = True
    panel_transient = True

    def _init_(self, navigator):
        super()._init_(navigator)
        self._session = {}
        self._user = {}
        self._ticks = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        self.head = QLabel("Applying SSID on router…")
        self.head.setObjectName("title")

        self.sub = QLabel("")
        self.sub.setWordWrap(True)

        card = make_card(QFrame(self))
        card_l = QVBoxLayout(card)
        card_l.setContentsMargins(18, 18, 18, 18)
        card_l.setSpacing(12)

        self.status = QLabel("Waiting for router…")
        self.status.setWordWrap(True)

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)

        btn_row = QHBoxLayout()
        self.btn_retry  = QPushButton("Retry apply")
        self.btn_cancel = QPushButton("Cancel")
        self.btn_skip   = QPushButton("Skip")
        for b in (self.btn_retry, self.btn_cancel, self.btn_skip):
            b.setProperty("kind", "dashboard")
            b.setMinimumHeight(36)
        btn_row.addStretch(1)
        btn_row.addWidget(self.btn_retry)
        btn_row.addWidget(self.btn_cancel)
        btn_row.addWidget(self.btn_skip)

        self.btn_retry.clicked.connect(self._retry)
        self.btn_cancel.clicked.connect(self._cancel)
        self.btn_skip.clicked.connect(self._skip)

        card_l.addWidget(self.progress)
        card_l.addWidget(self.status)
        card_l.addLayout(btn_row)

        root.addWidget(self.head)
        root.addWidget(self.sub)
        root.addWidget(card)

        attach_button_pop(self)

        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._poll)

    def on_enter(self, session: dict = None, from_user: dict = None, **_):
        self._session = session or {}
        self._user = from_user or {}
        self._ticks = 0

        self.panel_subtitle = self._user.get("userId", "") or self._session.get("sessionId", "")
        if getattr(self.nav, "_window", None):
            self.nav._window.set_header(self.panel_title, self.panel_subtitle, show_back=True)

        ssid = self._session.get("ssid", "")
        pin  = self._session.get("pin", "")
        self.sub.setText(f"SSID: {ssid}    PIN: {pin or '(open)'}")
        self.status.setText("Applying on router…")

        if not bool(self._session.get("routerApplied")) and self._session.get("sessionId"):
            try:
                api.apply_wifi(self._session["sessionId"])
            except Exception as e:
                self.status.setText(f"Apply error: {e}")

        self._timer.start()

    def on_leave(self, **_):
        self._timer.stop()

    def _poll(self):
        sid = self._session.get("sessionId")
        if not sid:
            self.status.setText("Missing sessionId")
            self._timer.stop()
            return

        self._ticks += 1
        try:
            s = api.get_session(sid)
            self._session = s
        except Exception as e:
            self.status.setText(f"Poll error: {e}")
            return

        if s.get("routerApplied"):
            self._timer.stop()
            self.nav.go("live_session", session=s, from_user=self._user)
            return

        msg = s.get("routerMsg") or "Router not ready yet…"
        self.status.setText(msg)

        if self._ticks >= 20:
            self._timer.stop()
            self.status.setText("Router not ready after ~20s. Retry or Cancel.")

    def _retry(self):
        sid = self._session.get("sessionId")
        if not sid:
            return
        try:
            r = api.apply_wifi(sid)
            m = r.get("msg", "")
            if m:
                self.status.setText(f"Retry: {m}")
        except Exception as e:
            self.status.setText(f"Retry error: {e}")
        self._ticks = 0
        self._timer.start()

    def _cancel(self):
        self._timer.stop()
        try:
            if self._session.get("sessionId"):
                api.end_session(self._session["sessionId"])
        except Exception:
            pass
        self.nav.go("teacher_subjects", user=self._user)

    def _skip(self):
        self._timer.stop()
        self.nav.go("live_session", session=self._session, from_user=self._user)