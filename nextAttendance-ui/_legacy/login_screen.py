from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QLineEdit, QPushButton, QFrame, QMessageBox, QSpacerItem, QSizePolicy
from PyQt5.QtCore import Qt
from utils import api
from theme import make_card, attach_aurora

class LoginScreen(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("nextAttendance • Login")
        self.resize(560, 440)

        root = QVBoxLayout(self); root.setContentsMargins(24,24,24,24); root.setSpacing(18)
        card = make_card(QFrame(self)); card_l = QVBoxLayout(card); card_l.setContentsMargins(24,24,24,24); card_l.setSpacing(14)

        title = QLabel("nextAttendance"); title.setObjectName("title"); title.setAlignment(Qt.AlignCenter)
        subtitle = QLabel("Please sign in"); subtitle.setObjectName("subtitle"); subtitle.setAlignment(Qt.AlignCenter)

        self.user = QLineEdit(self); self.user.setPlaceholderText("User ID")
        self.pw = QLineEdit(self); self.pw.setPlaceholderText("Password"); self.pw.setEchoMode(QLineEdit.Password)
        self.btn_pw = QPushButton("Login"); self.btn_face = QPushButton("Login with Face ID"); self.btn_face.setProperty("variant","secondary")
        self.btn_pw.clicked.connect(self.login_pw); self.btn_face.clicked.connect(self.login_face)

        card_l.addWidget(title); card_l.addWidget(subtitle); card_l.addSpacing(6)
        card_l.addWidget(self.user); card_l.addWidget(self.pw); card_l.addSpacing(6)
        card_l.addWidget(self.btn_pw); card_l.addWidget(self.btn_face)
        root.addSpacerItem(QSpacerItem(20,20,QSizePolicy.Minimum,QSizePolicy.Expanding)); root.addWidget(card); root.addSpacerItem(QSpacerItem(20,20,QSizePolicy.Minimum,QSizePolicy.Expanding))

        attach_aurora(self)

    def route_after_login(self, u: dict):
        role = str(u.get("role","")).lower()
        face_reg = bool(u.get("faceRegistered", False))
        requires = bool(u.get("requiresNextAttendance", False))

        if role == "admin":
            from .admin_screen import AdminScreen
            self.w = AdminScreen(); self.w.show(); return
        if role == "teacher":
            if not face_reg:
                from .register_self_screen import RegisterSelfScreen
                self.w = RegisterSelfScreen(u); self.w.show(); return
            from .teacher_subjects_screen import TeacherSubjectsScreen
            self.w = TeacherSubjectsScreen(u); self.w.show(); return
        if role == "student":
            if requires and not face_reg:
                from .register_self_screen import RegisterSelfScreen
                self.w = RegisterSelfScreen(u); self.w.show(); return
            QMessageBox.information(self, "Welcome", "No extra features for students in this app.")
            return
        QMessageBox.information(self, "Info", "This account does not use nextAttendance features.")

    def login_pw(self):
        uid, pw = self.user.text().strip(), self.pw.text().strip()
        if not uid or not pw:
            QMessageBox.warning(self, "Missing", "Enter User ID and Password"); return
        try:
            data = api.login(uid, pw)
            self.route_after_login(data)
        except Exception as e:
            QMessageBox.critical(self, "Login failed", str(e))

    def login_face(self):
        uid = self.user.text().strip()
        if not uid:
            QMessageBox.warning(self, "Missing", "Enter your User ID first."); return
        try:
            from .face_login_dialog import FaceLoginDialog
            dlg = FaceLoginDialog(uid, parent=self)
            ok = dlg.exec_()
            user_payload = dlg.get_user() if ok else None
            dlg.deleteLater()  # ensure dialog + camera are torn down
            if ok and user_payload:
                self.route_after_login(user_payload)
        except Exception as e:
            QMessageBox.critical(self, "Face login error", str(e))
