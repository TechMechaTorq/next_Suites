from PyQt5.QtWidgets import QWidget, QVBoxLayout, QLabel, QProgressBar, QMessageBox, QFrame
from PyQt5.QtCore import Qt, QTimer
from theme import make_card, attach_aurora
from components.camera_widget import CameraWidget
from utils.face_embed_client import compute_embedding
from utils import api

STEPS = ["LEFT", "RIGHT", "CENTER"]
YAW_THR = 0.25; CENTER_THR = 0.08; AREA_MIN = 0.06; BLUR_MIN = 60.0; STABLE_FRAMES = 8

class RegisterSelfScreen(QWidget):
    def __init__(self, user_payload: dict, parent=None):
        super().__init__(parent)
        self.user = user_payload
        self.setWindowTitle("Register Face (Step-2)")
        self.resize(960, 720)

        root = QVBoxLayout(self); root.setContentsMargins(24,24,24,24); root.setSpacing(18)
        title = QLabel(f"Hello {self.user.get('name','')}, let’s capture LEFT → RIGHT → CENTER"); title.setObjectName("title")

        card = make_card(QFrame(self))
        c = QVBoxLayout(card); c.setContentsMargins(18,18,18,18); c.setSpacing(12)

        self.cam = CameraWidget(cam_index=0, parent=self, mirror=True)  # preview feels natural
        self.progress = QProgressBar(self); self.progress.setRange(0, len(STEPS)); self.progress.setValue(0)
        self.hint = QLabel("Keep your face inside the green box. Auto-capture triggers when stable.")
        self.hint.setObjectName("subtitle"); self.hint.setAlignment(Qt.AlignCenter)

        c.addWidget(self.cam, 1); c.addWidget(self.hint); c.addWidget(self.progress)
        root.addWidget(title); root.addWidget(card)

        self._images = []; self._step = 0; self._stable = 0
        self.timer = QTimer(self); self.timer.timeout.connect(self._tick); self.timer.start(60)

        attach_aurora(self)

    def _wanted(self, yaw: float) -> bool:
        s = STEPS[self._step]
        if s == "LEFT": return yaw <= -YAW_THR
        if s == "RIGHT": return yaw >= YAW_THR
        return abs(yaw) <= CENTER_THR

    def _tick(self):
        det = self.cam.get_last_detection(); met = self.cam.get_last_metrics()
        if det is None or met is None:
            self._stable = 0; self.hint.setText("Searching for face…"); return
        yaw, area, blur = met["yaw"], met["area_ratio"], met["blur"]
        if area < AREA_MIN: self._stable = 0; self.hint.setText("Move closer to the camera."); return
        if blur < BLUR_MIN: self._stable = 0; self.hint.setText("Hold still (image too blurry)."); return
        if self._wanted(yaw):
            self._stable += 1; self.hint.setText(f"Hold… capturing in {max(0, STABLE_FRAMES - self._stable)}")
        else:
            self._stable = 0; self.hint.setText(f"Turn {STEPS[self._step]}…")
        if self._stable >= STABLE_FRAMES:
            self._stable = 0; self._auto_capture()

    def _auto_capture(self):
        jpeg = self.cam.grab_jpeg()
        if not jpeg: return
        self._images.append(jpeg); self._step += 1; self.progress.setValue(self._step)
        if self._step >= len(STEPS):
            self.timer.stop(); self.finish_registration()

    def finish_registration(self):
        try:
            emb = compute_embedding(self._images)
            api.register_face(self.user["userId"], emb)
            QMessageBox.information(self, "Done", "Face registered successfully. Please log in again.")
            self.close()
        except Exception as e:
            QMessageBox.critical(self, "Failed", f"Registration failed: {e}")
            self._images.clear(); self._step = 0; self.progress.setValue(0); self.timer.start(60)
