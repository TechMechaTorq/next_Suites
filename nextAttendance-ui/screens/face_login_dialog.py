from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QLabel, QMessageBox, QFrame, QDialog
)
from PyQt5.QtCore import Qt, QTimer

from .base_panel import BasePanel
from components.glass import GlassFrame
from components.camera_widget import CameraWidget
from utils.face_embed_client import compute_embedding
from utils import api

# Same tuning as registration screen
CENTER_THR = 0.08
AREA_MIN   = 0.06
BLUR_MIN   = 60.0
STABLE_FRAMES = 8


# =========================
# Single-window Face ID Panel
# =========================
class FaceLoginPanel(BasePanel):
    panel_title    = "Face ID"
    panel_subtitle = "Center your face. Hold steady…"
    panel_back     = True

    def __init__(self, navigator, user_id: str = ""):
        super().__init__(navigator)
        self.user_id = user_id
        self._stable = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 16, 16, 16)
        root.setSpacing(12)

        # Header info
        self.info = QLabel(f"User: {self.user_id}")
        self.info.setObjectName("subtitle")
        root.addWidget(self.info, 0, Qt.AlignLeft)

        # Camera + status inside a glass card
        card = GlassFrame(self)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 16, 16, 16)
        cl.setSpacing(8)

        # mirror=True so on-screen head turn directions match user’s intuition
        self.cam = CameraWidget(cam_index=0, parent=self, mirror=True)
        self.status = QLabel("Center your face. Hold steady…")
        self.status.setAlignment(Qt.AlignCenter)
        self.status.setObjectName("subtitle")

        cl.addWidget(self.cam, 1)
        cl.addWidget(self.status)
        root.addWidget(card, 1)

        # Periodic verify loop
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(60)

    # ----- lifecycle from Navigator -----
    def on_enter(self, user_id=None, **_):
        if user_id:
            self.user_id = user_id
            self.info.setText(f"User: {self.user_id}")
        self._stable = 0
        self.status.setText("Center your face. Hold steady…")
        try:
            if self.timer and not self.timer.isActive():
                self.timer.start(60)
            if hasattr(self.cam, "start"):
                self.cam.start()
        except Exception:
            pass

    def on_leave(self):
        # Make sure camera/timer are stopped when leaving the screen
        try:
            if self.timer and self.timer.isActive():
                self.timer.stop()
            if hasattr(self.cam, "stop"):
                self.cam.stop()
        except Exception:
            pass

    # ----- periodic check -----
    def _tick(self):
        det = self.cam.get_last_detection()
        met = self.cam.get_last_metrics()
        if not det or not met:
            self._stable = 0
            return

        yaw, area, blur = met["yaw"], met["area_ratio"], met["blur"]
        good = (abs(yaw) <= CENTER_THR) and (area >= AREA_MIN) and (blur >= BLUR_MIN)
        self._stable = self._stable + 1 if good else 0

        if self._stable >= STABLE_FRAMES:
            # enough steady frames → capture & verify once
            self.timer.stop()
            self._verify_once()

    # ----- one-shot verify -----
    def _verify_once(self):
        jpeg = self.cam.grab_jpeg()
        if not jpeg:
            self._stable = 0
            self.status.setText("No frame — try again.")
            self.timer.start(60)
            return
        try:
            emb = compute_embedding([jpeg])
            resp = api.face_verify(self.user_id, emb)

            # Expect a dict like {"match": bool, "score": ..., "user": {...}} (shape may vary)
            if not isinstance(resp, dict) or not resp.get("match"):
                try:
                    if hasattr(self.cam, "stop"): self.cam.stop()
                except Exception:
                    pass
                score = (resp.get("score", 0.0) if isinstance(resp, dict) else 0.0)
                QMessageBox.warning(self, "Not matched", f"Face did not match. Score={score:.3f}")
                self.nav.back()
                return

            # Normalize user payload from varied shapes
            u = self._extract_user(resp)
            if not isinstance(u, dict):
                raise ValueError(f"Verify returned no user payload: {resp}")

            try:
                if hasattr(self.cam, "stop"): self.cam.stop()
            except Exception:
                pass

            self._route_after_login(u)

        except Exception as e:
            try:
                if hasattr(self.cam, "stop"): self.cam.stop()
            except Exception:
                pass
            QMessageBox.critical(self, "Error", str(e))
            self.nav.back()

    def _extract_user(self, resp: dict) -> dict:
        """
        Accept any of:
          {"user": {...}}
          {"data": {...}}
          {... user fields inline ...}
          {"user_norm": {...}}  # if api.py already normalized
        """
        if isinstance(resp.get("user_norm"), dict):
            return resp["user_norm"]
        if isinstance(resp.get("user"), dict):
            return resp["user"]
        if isinstance(resp.get("data"), dict):
            return resp["data"]
        if resp.get("userId") and resp.get("role"):
            return resp
        return None

    # ----- route after success -----
    def _route_after_login(self, u: dict):
        role = str(u.get("role","")).lower()
        face_reg = bool(u.get("faceRegistered", False))
        requires = bool(u.get("requiresNextAttendance", False))

        if role == "admin":
            return self.nav.go("admin")
        if role == "teacher":
            if not face_reg:
                return self.nav.go("register_self", user=u)
            return self.nav.go("teacher_subjects", user=u)
        if role == "student":
            if requires and not face_reg:
                return self.nav.go("register_self", user=u)
            QMessageBox.information(self, "Welcome", "No extra features for students in this app.")
            return
        QMessageBox.information(self, "Info", "This account does not use nextAttendance features.")


# =========================
# Legacy modal dialog (fallback used by LoginPanel)
# =========================
class FaceLoginDialog(QDialog):
    def __init__(self, user_id: str, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Face ID Login")
        self.setModal(True)
        self.user_id = user_id
        self.result_user = None
        self.resize(780, 600)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(18)

        title = QLabel(f"User: {user_id} — Look at the camera")
        title.setObjectName("title")
        subtitle = QLabel("Auto-verify when centered & sharp")
        subtitle.setObjectName("subtitle")

        card = QFrame(self)
        cl = QVBoxLayout(card)
        cl.setContentsMargins(16, 16, 16, 16)
        cl.setSpacing(8)

        self.cam = CameraWidget(cam_index=0, parent=self, mirror=True)
        self.status = QLabel("Center your face. Hold steady…")
        self.status.setAlignment(Qt.AlignCenter)
        self.status.setObjectName("subtitle")

        cl.addWidget(self.cam, 1)
        cl.addWidget(self.status)

        root.addWidget(title)
        root.addWidget(subtitle)
        root.addWidget(card, 1)

        self._stable = 0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(60)

    def _tick(self):
        det = self.cam.get_last_detection()
        met = self.cam.get_last_metrics()
        if not det or not met:
            self._stable = 0
            return
        yaw, area, blur = met["yaw"], met["area_ratio"], met["blur"]
        good = (abs(yaw) <= CENTER_THR) and (area >= AREA_MIN) and (blur >= BLUR_MIN)
        self._stable = self._stable + 1 if good else 0
        if self._stable >= STABLE_FRAMES:
            self.timer.stop()
            self._verify_once()

    def _verify_once(self):
        jpeg = self.cam.grab_jpeg()
        if not jpeg:
            self._stable = 0
            self.status.setText("No frame — try again.")
            self.timer.start(60)
            return
        try:
            emb = compute_embedding([jpeg])
            resp = api.face_verify(self.user_id, emb)
            if not isinstance(resp, dict) or not resp.get("match"):
                try:
                    if hasattr(self.cam, "stop"): self.cam.stop()
                except Exception:
                    pass
                QMessageBox.warning(self, "Not matched", "Face did not match.")
                self.reject()
                return

            u = FaceLoginPanel._extract_user(self, resp)
            if not isinstance(u, dict):
                raise ValueError(f"Verify returned no user payload: {resp}")

            try:
                if hasattr(self.cam, "stop"): self.cam.stop()
            except Exception:
                pass
            self.result_user = u
            self.accept()
        except Exception as e:
            try:
                if hasattr(self.cam, "stop"): self.cam.stop()
            except Exception:
                pass
            QMessageBox.critical(self, "Error", str(e))
            self.reject()

    def get_user(self):
        return self.result_user

    def closeEvent(self, e):
        try:
            if self.timer and self.timer.isActive():
                self.timer.stop()
            if hasattr(self.cam, "stop"):
                self.cam.stop()
        finally:
            super().closeEvent(e)
