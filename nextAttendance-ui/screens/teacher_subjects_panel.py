from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QListWidget, QListWidgetItem,
    QPushButton, QMessageBox, QFrame
)
from PyQt5.QtCore import Qt
from theme import make_card, attach_button_pop
from utils import api
from .base_panel import BasePanel


def _ensure_user_dict(u):
    """Accept dict or userId string; always return a user dict."""
    if isinstance(u, dict):
        return u
    if isinstance(u, str) and u.strip():
        try:
            return api.get_user(u.strip())
        except Exception:
            return {"userId": u.strip()}
    return {}


def _subjects_list(payload):
    """
    Normalize subjects payload from backend:
      - {"subjects":[...]} -> [...]
      - [{"_id":...}, ...] -> [...]
      - anything else -> []
    """
    if isinstance(payload, list):
        return payload
    if isinstance(payload, dict) and isinstance(payload.get("subjects"), list):
        return payload["subjects"]
    return []


class TeacherSubjectsPanel(BasePanel):
    panel_title = "Subjects"
    panel_subtitle = ""

    def _init_(self, navigator):
        super()._init_(navigator)
        self.user = None
        self._build_ui()

    # Build the UI
    def _build_ui(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(18)

        self.header = QLabel("")
        self.header.setObjectName("subtitle")

        card = make_card(QFrame(self))
        card_l = QVBoxLayout(card)
        card_l.setContentsMargins(18, 18, 18, 18)
        card_l.setSpacing(12)

        self.list = QListWidget(self)

        self.btn = QPushButton("Take Attendance")
        self.btn.setProperty("kind", "dashboard")  # black + red outline
        self.btn.setMinimumHeight(42)
        self.btn.clicked.connect(self.start_session)

        card_l.addWidget(self.list)
        card_l.addWidget(self.btn)

        root.addWidget(self.header)
        root.addWidget(card)

        attach_button_pop(self)

    # If something removed widgets, rebuild them
    def _ensure_widgets_built(self):
        if not hasattr(self, "header"):
            # wipe and rebuild
            lay = self.layout()
            if lay:
                while lay.count():
                    item = lay.takeAt(0)
                    w = item.widget()
                    if w:
                        w.setParent(None)
            self._build_ui()

    def on_enter(self, user: dict = None, **_):
        self._ensure_widgets_built()

        # normalize user
        if user is not None:
            self.user = _ensure_user_dict(user)
        elif self.user is not None:
            self.user = _ensure_user_dict(self.user)
        else:
            self.user = {}

        if not self.user or not self.user.get("userId"):
            QMessageBox.warning(self, "Missing user", "No teacher user loaded.")
            return

        # header
        self.panel_subtitle = self.user.get("userId", "")
        self.header.setText(f"Welcome, {self.user.get('name', '')}")
        if self.nav and self.nav._window:
            self.nav._window.set_header(self.panel_title, self.panel_subtitle, show_back=True)

        self.load_subjects()

    def load_subjects(self):
        self.list.clear()
        try:
            raw = api.get_teacher_subjects(self.user["userId"])
            subjects = _subjects_list(raw)
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load subjects:\n{e}")
            return

        for s in subjects:
            if not isinstance(s, dict):
                continue
            subject_name = str(s.get("subjectName", ""))
            dept = str(s.get("department", ""))
            item = QListWidgetItem(f"{subject_name} • {dept}")
            item.setData(32, s.get("_id"))  # Qt.UserRole = 32
            self.list.addItem(item)

    # ... (everything above unchanged)

    def start_session(self):
        it = self.list.currentItem()
        if not it:
            QMessageBox.warning(self, "Pick subject", "Select a subject")
            return
        subject_id = it.data(32)
        if not subject_id:
            QMessageBox.warning(self, "Invalid subject", "Selected subject has no ID")
            return

        self.btn.setEnabled(False)
        try:
            data = api.start_session(self.user["userId"], subject_id)
        except Exception as e:
            QMessageBox.critical(self, "Couldn't start session", str(e))
            self.btn.setEnabled(True)
            return
        finally:
            self.btn.setEnabled(True)

        # If router confirmed, go live; else show handshake screen.
        if bool(data.get("routerApplied")):
            self.nav.go("live_session", session=data, from_user=self.user)
        else:
            self.nav.go("wifi_setup", session=data, from_user=self.user)