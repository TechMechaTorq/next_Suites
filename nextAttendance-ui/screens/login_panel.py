from PyQt5.QtWidgets import (
    QVBoxLayout, QLabel, QLineEdit, QPushButton, QMessageBox,
    QSizePolicy, QWidget
)
from PyQt5.QtCore import Qt
from utils import api
from .base_panel import BasePanel
from theme import attach_button_pop
from components.glass import GlassFrame   # glass card


class LoginPanel(BasePanel):
    panel_title = "nextAttendance"
    panel_subtitle = "Please sign in"
    panel_back = False

    def __init__(self, navigator):
        super().__init__(navigator)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 24, 0, 24)
        root.setSpacing(0)

        # Glass login card (blurred background + tint)
        card = GlassFrame(self)
        card.setMaximumWidth(460)
        card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)

        card_l = QVBoxLayout(card)
        card_l.setContentsMargins(28, 28, 28, 28)
        card_l.setSpacing(14)

        title = QLabel("nextAttendance"); title.setObjectName("title"); title.setAlignment(Qt.AlignCenter)
        subtitle = QLabel("Sign in with password or Face ID"); subtitle.setObjectName("subtitle"); subtitle.setAlignment(Qt.AlignCenter)

        self.user = QLineEdit(self); self.user.setPlaceholderText("User ID")
        self.pw = QLineEdit(self); self.pw.setPlaceholderText("Password"); self.pw.setEchoMode(QLineEdit.Password)

        self.btn_pw = QPushButton("Login with Password")
        self.btn_face = QPushButton("Login with Face ID"); self.btn_face.setProperty("variant", "secondary")

        # Visibility + hover animation
        self.btn_pw.setMinimumHeight(44)
        self.btn_face.setMinimumHeight(44)

        card_l.addWidget(title)
        card_l.addWidget(subtitle)
        card_l.addSpacing(4)
        card_l.addWidget(self.user)
        card_l.addWidget(self.pw)
        card_l.addSpacing(8)
        card_l.addWidget(self.btn_pw)
        card_l.addWidget(self.btn_face)

        # Center the card vertically & horizontally
        root.addStretch(1)
        wrapper = QWidget(self)
        wl = QVBoxLayout(wrapper); wl.setContentsMargins(16, 0, 16, 0)
        wl.addWidget(card, 0, Qt.AlignHCenter)
        root.addWidget(wrapper)
        root.addStretch(2)

        # Wire actions + hover pop
        self.btn_pw.clicked.connect(self.login_pw)
        self.btn_face.clicked.connect(self.login_face)
        attach_button_pop(self)

    # ---------- helpers ----------
    def _merge_latest_flags(self, u: dict) -> dict:
        """
        Pull latest admin flags so Allow Re-Register affects routing immediately.
        Safe if endpoint is missing.
        """
        try:
            uid = u.get("userId", "")
            if not uid:
                return u
            flags = api.get_user_flags(uid)  # returns {registrationLocked, faceRegistered, requiresNextAttendance} or {}
            if flags:
                u = {**u, **flags}
        except Exception:
            pass
        return u

    def _allow_reregister(self, u: dict) -> bool:
        """Prefer explicit allowReRegister; otherwise derive from registrationLocked."""
        if "allowReRegister" in u:
            return bool(u.get("allowReRegister"))
        # registrationLocked=True => NOT allowed; default to locked if unknown
        return not bool(u.get("registrationLocked", True))

    # ---------- routing ----------
    def _route_after_login(self, u: dict):
        u = self._merge_latest_flags(u)

        role     = str(u.get("role","")).lower()
        face_reg = bool(u.get("faceRegistered", False))
        requires = bool(u.get("requiresNextAttendance", False))
        allow_re = self._allow_reregister(u)

        if role == "admin":
            return self.nav.go("admin")

        if role == "teacher":
            # Teacher must complete step-2 or re-register when allowed
            if (not face_reg) or allow_re:
                return self.nav.go("register_self", user=u)
            return self.nav.go("teacher_subjects", user=u)

        if role == "student":
            # Students only use nextAttendance when required
            if requires and ((not face_reg) or allow_re):
                return self.nav.go("register_self", user=u)
            QMessageBox.information(self, "Welcome", "No extra features for students in this app.")
            return

        QMessageBox.information(self, "Info", "This account does not use nextAttendance features.")

    # ---------- actions ----------
    def login_pw(self):
        uid, pw = self.user.text().strip(), self.pw.text().strip()
        if not uid or not pw:
            QMessageBox.warning(self, "Missing", "Enter User ID and Password"); return
        try:
            user = api.login(uid, pw)  # normalized to a user dict
            self._route_after_login(user)
        except Exception as e:
            QMessageBox.critical(self, "Login failed", str(e))

    def login_face(self):
        uid = self.user.text().strip()
        if not uid:
            QMessageBox.warning(self, "Missing", "Enter your User ID first."); return
        # Prefer single-window panel
        try:
            self.nav.go("face_login", user_id=uid)
            return
        except Exception as e:
            print("[LoginPanel] nav.go face_login failed:", e)
        # Fallback to legacy dialog if route not registered
        try:
            from .face_login_dialog import FaceLoginDialog
            dlg = FaceLoginDialog(uid, parent=self)
            ok = dlg.exec_()
            user_payload = dlg.get_user() if ok else None
            dlg.deleteLater()
            if ok and user_payload:
                self._route_after_login(user_payload)
        except Exception as e2:
            QMessageBox.critical(self, "Face login error", str(e2))
