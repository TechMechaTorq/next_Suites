from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QPushButton, QProgressBar, QMessageBox, QSizePolicy
from PyQt5.QtCore import Qt, QTimer
from .base_panel import BasePanel
from components.glass import GlassFrame
from components.camera_widget import CameraWidget
from utils.face_embed_client import compute_embedding
from utils import api

# Tuning
CENTER_THR = 0.08
AREA_MIN   = 0.06
BLUR_MIN   = 60.0
STABLE_FRAMES = 8
STEPS = ["LEFT", "CENTER", "RIGHT"]

class RegisterSelfPanel(BasePanel):
    panel_title    = "Register your face"
    panel_subtitle = "Follow the prompts: left • center • right"
    panel_back     = True

    def __init__(self, navigator, user=None):
        super().__init__(navigator)
        self.user = user or {}
        self._stable = 0
        self._step_idx = 0
        self._captures = []  # list of JPEG bytes

        root = QVBoxLayout(self)
        root.setContentsMargins(16,16,16,16)
        root.setSpacing(12)

        self.info = QLabel("")
        self.info.setObjectName("subtitle")
        root.addWidget(self.info, 0, Qt.AlignLeft)

        card = GlassFrame(self)
        card.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        cl = QVBoxLayout(card); cl.setContentsMargins(16,16,16,16); cl.setSpacing(8)

        self.cam = CameraWidget(cam_index=0, parent=self, mirror=True)
        self.prompt = QLabel("Turn LEFT and hold…")
        self.prompt.setAlignment(Qt.AlignCenter)
        self.prompt.setObjectName("subtitle")

        self.progress = QProgressBar(self)
        self.progress.setRange(0, len(STEPS) * STABLE_FRAMES)
        self.progress.setValue(0)

        self.btn_submit = QPushButton("Submit")
        self.btn_submit.setEnabled(False)
        self.btn_submit.clicked.connect(self._submit)

        cl.addWidget(self.cam, 1)
        cl.addWidget(self.prompt)
        cl.addWidget(self.progress)
        cl.addWidget(self.btn_submit)
        root.addWidget(card, 1)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._tick)
        self.timer.start(60)

    # --------- lifecycle ----------
    def on_enter(self, user=None, **_):
        if user:
            self.user = user

        # Enrich with latest flags so admin toggle applies immediately
        try:
            uid = self.user.get("userId","")
            if uid:
                flags = api.get_user_flags(uid)  # may be {}
                if flags:
                    self.user.update(flags)
        except Exception:
            pass

        uid = self.user.get("userId","")
        self.info.setText(f"User: {uid}")

        # Compute allow / lock
        if "allowReRegister" in self.user:
            allow_re = bool(self.user.get("allowReRegister"))
        else:
            # registrationLocked=True => NOT allowed (default to locked if missing)
            allow_re = not bool(self.user.get("registrationLocked", True))

        # If already registered and NOT allowed to re-register -> stop here
        if self.user.get("faceRegistered") and not allow_re:
            self.prompt.setText("Admin approval required to re-register.")
            self.btn_submit.setEnabled(False)
            try:
                if self.timer and self.timer.isActive(): self.timer.stop()
                if self.cam: self.cam.stop()
            except Exception:
                pass
            return

        # Reset
        self._stable = 0
        self._step_idx = 0
        self._captures = []
        self.progress.setValue(0)
        self.btn_submit.setEnabled(False)
        self.prompt.setText("Turn LEFT and hold…")

        # Start camera/timer
        try:
            if self.timer and not self.timer.isActive(): self.timer.start(60)
            if self.cam: self.cam.start()
        except Exception:
            pass

    def on_leave(self):
        try:
            if self.timer and self.timer.isActive(): self.timer.stop()
            if self.cam: self.cam.stop()
        except Exception:
            pass

    # --------- capture loop ----------
    def _tick(self):
        det = self.cam.get_last_detection()
        met = self.cam.get_last_metrics()
        if not det or not met:
            self._stable = 0
            return

        yaw, area, blur = met["yaw"], met["area_ratio"], met["blur"]
        need = STEPS[self._step_idx]

        good = False
        if need == "LEFT":
            good = (yaw < -CENTER_THR) and area >= AREA_MIN and blur >= BLUR_MIN
        elif need == "CENTER":
            good = (abs(yaw) <= CENTER_THR) and area >= AREA_MIN and blur >= BLUR_MIN
        elif need == "RIGHT":
            good = (yaw > CENTER_THR) and area >= AREA_MIN and blur >= BLUR_MIN

        self._stable = self._stable + 1 if good else 0
        self.progress.setValue(min(self.progress.maximum(),
                                   self._step_idx * STABLE_FRAMES + self._stable))

        if self._stable >= STABLE_FRAMES:
            jpg = self.cam.grab_jpeg()
            if jpg:
                self._captures.append(jpg)
            self._step_idx += 1
            self._stable = 0

            if self._step_idx >= len(STEPS):
                self.prompt.setText("All angles captured. Ready to submit.")
                self.btn_submit.setEnabled(True)
                self.timer.stop()
            else:
                self.prompt.setText(f"Turn {STEPS[self._step_idx]} and hold…")

    # --------- submit ----------
    def _submit(self):
        if len(self._captures) < len(STEPS):
            QMessageBox.warning(self, "Incomplete", "Please capture all angles first.")
            return
        try:
            emb = compute_embedding(self._captures)
            payload = {"userId": self.user.get("userId",""), "embedding": emb}
            resp = api.face_register(payload)

            ok = False
            if isinstance(resp, dict):
                ok = bool(resp.get("ok") or resp.get("success"))

            if ok:
                QMessageBox.information(self, "Success", "Face registered successfully.")
                # Mark locally; route appropriately
                self.user["faceRegistered"] = True
                role = str(self.user.get("role","")).lower()
                if role == "teacher":
                    self.nav.go("teacher_subjects", user=self.user)
                else:
                    self.nav.back()
            else:
                raise RuntimeError(str(resp))
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))
