from PyQt5.QtWidgets import QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QMessageBox, QProgressBar
from PyQt5.QtCore import QTimer
from theme import make_card, attach_button_pop
from .base_panel import BasePanel
from utils import api

class WifiSetupPanel(BasePanel):
    panel_title = "Configuring Wi-Fi…"
    panel_subtitle = ""
    panel_back = True
    panel_transient = True  # safe to skip on back

    def _init_(self, navigator):
        super()._init_(navigator)
        self.session = {}
        self._user = {}
        self._ticks = 0
        self.poll = None
        self._build_ui()

    # Build UI once; use presence of titleL to detect if already built
    def _build_ui(self):
        if getattr(self, "titleL", None) is not None:
            return

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(16)

        title_label = QLabel("")
        title_label.setObjectName("title")
        # expose both spellings to avoid crashes from old code
        self.title_label = title_label
        self.titleL = title_label
        self.titlel = title_label

        subtitle_label = QLabel("")
        subtitle_label.setObjectName("subtitle")
        self.subtitle_label = subtitle_label
        self.subL = subtitle_label
        self.subl = subtitle_label

        card = make_card(QFrame(self))
        cl = QVBoxLayout(card)
        cl.setContentsMargins(18, 18, 18, 18)
        cl.setSpacing(10)

        self.info = QLabel("Applying SSID on router…")
        self.info.setObjectName("subtitle")

        self.progress = QProgressBar()
        self.progress.setRange(0, 0)  # indeterminate

        self.details = QLabel("")
        self.details.setWordWrap(True)
        self.details.setObjectName("subtitle")

        btns = QHBoxLayout()
        self.btn_retry  = QPushButton("Retry")
        self.btn_skip   = QPushButton("Skip")
        self.btn_cancel = QPushButton("Cancel")
        for b in (self.btn_retry, self.btn_skip, self.btn_cancel):
            b.setProperty("kind", "dashboard")
            b.setMinimumHeight(36)
        btns.addStretch(1)
        btns.addWidget(self.btn_retry)
        btns.addWidget(self.btn_skip)
        btns.addWidget(self.btn_cancel)

        cl.addWidget(self.info)
        cl.addWidget(self.progress)
        cl.addWidget(self.details)
        cl.addLayout(btns)

        root.addWidget(self.title_label)
        root.addWidget(self.subtitle_label)
        root.addWidget(card)

        # timer
        self.poll = QTimer(self)
        self.poll.setInterval(1000)
        self.poll.timeout.connect(self._tick)

        self.btn_retry.clicked.connect(self.retry_apply)
        self.btn_skip.clicked.connect(self.skip_to_live)
        self.btn_cancel.clicked.connect(self.cancel_session)

        attach_button_pop(self)

    # belt & braces: legacy attribute typos
    def _getattr_(self, name):
        if name == "titlel" and hasattr(self, "titleL"):
            return self.titleL
        if name == "subl" and hasattr(self, "subL"):
            return self.subL
        raise AttributeError(f"{type(self)._name_} has no attribute {name!r}")

    def on_enter(self, session: dict = None, from_user: dict = None, **_):
        self._build_ui()  # ensure widgets exist

        if session is not None:
            self.session = session
        if from_user is not None:
            self._user = from_user
        if not self.session:
            return

        self._ticks = 0
        self.panel_subtitle = self.session.get("sessionId", "")
        if self.nav and self.nav._window:
            self.nav._window.set_header(self.panel_title, self.panel_subtitle, show_back=True)

        dept = self.session.get("dept", "")
        name = self.session.get("subjectName", "")
        ssid = self.session.get("ssid", "")
        pin  = self.session.get("pin", "")

        # make sure we use a bullet, not the stray 'ò'
        self.titleL.setText(f"{dept} • {name}")
        self.subL.setText(f"SSID: {ssid}   •   PIN: {pin or '(open)'}")
        self.details.setText("Waiting for router handshake…")

        # Try a single backend apply if not already applied
        if not bool(self.session.get("routerApplied")) and self.session.get("sessionId"):
            try:
                api.apply_wifi(self.session["sessionId"])
            except Exception as e:
                self.details.setText(f"Apply error: {e}")

        if self.poll and not self.poll.isActive():
            self.poll.start()

    def on_leave(self):
        if self.poll and self.poll.isActive():
            self.poll.stop()

    def _tick(self):
        sid = self.session.get("sessionId")
        if not sid:
            self.details.setText("Missing sessionId")
            self.on_leave()
            return

        try:
            s = api.get_session(sid)
            self.session = s
        except Exception as e:
            self.details.setText(f"Error: {e}")
            return

        if s.get("routerApplied"):
            self.details.setText("Router applied ✓")
            self.on_leave()
            self.nav.go("live_session", session=s, from_user=self._user)
            return

        msg = s.get("routerMsg", "")
        self.details.setText(("Router not ready… " + msg) if msg else "Waiting for router…")

        self._ticks += 1
        if self._ticks >= 20:
            self.details.setText("Router not ready after ~20s. You can Retry or Cancel.")

    def retry_apply(self):
        sid = self.session.get("sessionId")
        if not sid:
            return
        try:
            r = api.apply_wifi(sid)
            if r.get("ok"):
                self.details.setText("Re-applied; waiting for handshake…")
                self._ticks = 0
            else:
                self.details.setText("Retry failed: " + str(r.get("msg", "")))
        except Exception as e:
            QMessageBox.warning(self, "Retry failed", str(e))

    def skip_to_live(self):
        self.on_leave()
        self.nav.go("live_session", session=self.session, from_user=self._user)

    def cancel_session(self):
        sid = self.session.get("sessionId")
        try:
            if sid:
                api.end_session(sid)
        except Exception:
            pass
        self.on_leave()
        # Go back to subjects (not to progress)
        self.nav.go("teacher_subjects", user=self._user)