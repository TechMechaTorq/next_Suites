from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QMessageBox
from PyQt5.QtCore import Qt, QTimer
from theme import make_card, attach_button_pop
from .base_panel import BasePanel
from utils import api

class WifiSetupPanel(BasePanel):
    panel_title = "Configuring Wi-Fi…"
    panel_subtitle = ""
    panel_back = True

    def __init__(self, navigator):
        super().__init__(navigator)
        self.session = None

        root = QVBoxLayout(self); root.setContentsMargins(24,24,24,24); root.setSpacing(16)
        self.titleL = QLabel(""); self.titleL.setObjectName("title")
        self.subL = QLabel(""); self.subL.setObjectName("subtitle")

        card = make_card(QFrame(self))
        cl = QVBoxLayout(card); cl.setContentsMargins(18,18,18,18); cl.setSpacing(10)

        self.info = QLabel("Applying SSID on router…")
        self.info.setObjectName("subtitle")
        self.details = QLabel("")
        self.details.setObjectName("subtitle")

        btns = QHBoxLayout()
        self.btn_retry = QPushButton("Retry")
        self.btn_skip  = QPushButton("Skip")
        self.btn_cancel= QPushButton("Cancel")
        for b in (self.btn_retry, self.btn_skip, self.btn_cancel):
            b.setProperty("kind","dashboard")
            b.setMinimumHeight(36)
        btns.addStretch(1); btns.addWidget(self.btn_retry); btns.addWidget(self.btn_skip); btns.addWidget(self.btn_cancel)

        cl.addWidget(self.info)
        cl.addWidget(self.details)
        cl.addLayout(btns)

        root.addWidget(self.titleL); root.addWidget(self.subL); root.addWidget(card)

        self.poll = QTimer(self); self.poll.timeout.connect(self._tick)

        self.btn_retry.clicked.connect(self.retry_apply)
        self.btn_skip.clicked.connect(self.skip_to_live)
        self.btn_cancel.clicked.connect(self.cancel_session)

        attach_button_pop(self)

    def on_enter(self, session: dict = None, **kwargs):
        if session is not None:
            self.session = session
        if not self.session:
            return
        self.panel_subtitle = self.session.get("sessionId","")
        self.nav._window.set_header(self.panel_title, self.panel_subtitle, show_back=True)

        dept = self.session.get("dept","")
        name = self.session.get("subjectName","")
        self.titleL.setText(f"{dept} • {name}")
        self.subL.setText(f"SSID: {self.session.get('ssid')}   •   PIN: {self.session.get('pin')}")
        self.details.setText("Waiting for router handshake…")
        if not self.poll.isActive():
            self.poll.start(1000)  # 1s

    def on_leave(self):
        if self.poll and self.poll.isActive():
            self.poll.stop()

    def _tick(self):
        try:
            s = api.get_session(self.session["sessionId"])
            if s.get("routerApplied"):
                self.details.setText("Router applied ✓")
                self.on_leave()
                self.nav.go("live_session", session=s)
            else:
                msg = s.get("routerMsg","")
                self.details.setText(("Router not ready… " + msg) if msg else "Waiting for router…")
        except Exception as e:
            self.details.setText(f"Error: {e}")

    def retry_apply(self):
        try:
            r = api.apply_wifi(self.session["sessionId"])
            if r.get("ok"):
                self.details.setText("Re-applied; waiting for handshake…")
            else:
                self.details.setText("Retry failed: " + str(r.get("msg","")))
        except Exception as e:
            QMessageBox.warning(self, "Retry failed", str(e))

    def skip_to_live(self):
        # Allow proceeding even if router didn't confirm (teacher can still view table)
        self.on_leave()
        self.nav.go("live_session", session=self.session)

    def cancel_session(self):
        try:
            api.end_session(self.session["sessionId"])
        except Exception:
            pass
        self.on_leave()
        self.nav.back()
