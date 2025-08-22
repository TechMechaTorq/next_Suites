from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QListWidget, QListWidgetItem, QPushButton, QMessageBox, QFrame
from PyQt5.QtCore import Qt
from theme import make_card, attach_aurora
from utils import api

class TeacherSubjectsScreen(QWidget):
    def __init__(self, user, parent=None):
        super().__init__(parent)
        self.user = user
        self.setWindowTitle("Subjects")
        self._live = None  # guard against opening multiple sessions

        root = QVBoxLayout(self); root.setContentsMargins(24,24,24,24); root.setSpacing(18)
        title = QLabel(f"Welcome, {user.get('name','')}"); title.setObjectName("title")
        subtitle = QLabel(user.get('userId')); subtitle.setObjectName("subtitle")
        card = make_card(QFrame(self)); card_l = QVBoxLayout(card); card_l.setContentsMargins(18,18,18,18); card_l.setSpacing(12)

        self.list = QListWidget(self)
        self.btn = QPushButton("Take Attendance"); self.btn.clicked.connect(self.start_session)
        card_l.addWidget(self.list); card_l.addWidget(self.btn)

        root.addWidget(title); root.addWidget(subtitle); root.addWidget(card)
        attach_aurora(self)
        self.load_subjects()

    def load_subjects(self):
        try:
            subs = api.get_teacher_subjects(self.user["userId"])
        except Exception as e:
            QMessageBox.critical(self, "Error", f"Failed to load subjects:\n{e}")
            return
        self.list.clear()
        for s in subs:
            item = QListWidgetItem(f"{s.get('subjectName','')} • {s.get('department','')}")
            item.setData(Qt.UserRole, s.get("_id"))
            self.list.addItem(item)

    def start_session(self):
        # If already open, just focus it
        if getattr(self, "_live", None) is not None:
            self._live.raise_(); self._live.activateWindow(); return

        item = self.list.currentItem()
        if not item:
            QMessageBox.warning(self, "Pick subject", "Select a subject"); return

        subject_id = item.data(Qt.UserRole)
        self.btn.setEnabled(False)
        try:
            data = api.start_session(self.user["userId"], subject_id)
        except Exception as e:
            QMessageBox.critical(self, "Couldn't start session", str(e))
            self.btn.setEnabled(True)
            return
        finally:
            self.btn.setEnabled(True)

        from .live_session_screen import LiveSessionScreen
        # NOTE: no parent -> top-level window
        self._live = LiveSessionScreen(session=data)
        self._live.destroyed.connect(lambda *_: setattr(self, "_live", None))
        self._live.show()
        self._live.raise_()
        self._live.activateWindow()

    def _on_live_closed(self):
        self._live = None
