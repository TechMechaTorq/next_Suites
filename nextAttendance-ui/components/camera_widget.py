import cv2, numpy as np
from PyQt5.QtWidgets import QWidget, QLabel, QVBoxLayout
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QImage, QPixmap

import mediapipe as mp
mp_fd = mp.solutions.face_detection

try:
    import sip
    def _is_deleted(obj):
        try: return sip.isdeleted(obj)
        except Exception: return False
except Exception:
    def _is_deleted(obj): return False

class CameraWidget(QWidget):
    """
    Webcam widget with MediaPipe face detection overlay.
    - Auto-finds a working camera backend/index on Windows.
    - .start() will (re)open the camera if needed.
    - .stop() cleanly stops the timer and releases camera.
    - mirror=False by default (set True for natural selfie preview).
    Exposes: get_last_detection(), get_last_metrics(), grab_jpeg()
    """
    def __init__(self, cam_index=0, parent=None, mirror=False):
        if isinstance(cam_index, QWidget) and parent is None:
            parent = cam_index
            cam_index = 0
        super().__init__(parent)
        self.setMinimumHeight(360)

        self.mirror = bool(mirror)
        self._closing = False
        self._want_index = int(cam_index)
        self._debug = ""
        self._last_frame = None
        self._last_detection = None
        self._last_metrics = None

        self.detector = mp_fd.FaceDetection(model_selection=0, min_detection_confidence=0.6)

        self.label = QLabel("Camera")
        self.label.setAlignment(Qt.AlignCenter)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0,0,0,0)
        layout.addWidget(self.label)

        self.cap = None
        self._open_camera()  # try immediately

        self.timer = QTimer(self)
        self.timer.timeout.connect(self._update)
        self.timer.start(30)

    # ---------- camera open helpers ----------
    def _try_open(self, index, backend=None):
        if backend is None:
            cap = cv2.VideoCapture(int(index))
        else:
            cap = cv2.VideoCapture(int(index), backend)
        if cap and cap.isOpened():
            return cap
        try:
            if cap: cap.release()
        except Exception:
            pass
        return None

    def _open_camera(self):
        """Find a working camera: try backends & indices."""
        # Close existing first
        try:
            if self.cap: self.cap.release()
        except Exception:
            pass
        self.cap = None

        backends = [cv2.CAP_DSHOW, cv2.CAP_MSMF, None]  # order works well on Win11
        indices = [self._want_index, 0, 1, 2, 3]

        for idx in indices:
            for be in backends:
                cap = self._try_open(idx, be)
                if cap:
                    self.cap = cap
                    self._debug = f"Camera opened (idx={idx}, backend={'DEFAULT' if be is None else be})"
                    return True

        self._debug = "No camera available"
        return False

    # ---------- public API ----------
    def set_mirror(self, on: bool):
        self.mirror = bool(on)

    def start(self):
        """(Re)start timer and (re)open camera if needed."""
        self._closing = False
        if self.cap is None or (not self.cap.isOpened()):
            self._open_camera()
        if self.timer and not self.timer.isActive():
            self.timer.start(30)

    def stop(self):
        """Stop timer & release resources safely."""
        if self._closing:
            return
        self._closing = True
        try:
            if self.timer and self.timer.isActive():
                self.timer.stop()
        except Exception:
            pass
        try:
            if self.cap is not None:
                self.cap.release()
        except Exception:
            pass
        # keep detector around; it’s lightweight

    def get_last_frame(self):
        return self._last_frame

    def get_last_detection(self):
        return self._last_detection

    def get_last_metrics(self):
        return self._last_metrics

    def grab_jpeg(self, quality=90):
        if self._last_frame is None:
            return None
        encode_param = [int(cv2.IMWRITE_JPEG_QUALITY), int(quality)]
        ok, buf = cv2.imencode('.jpg', self._last_frame, encode_param)
        if not ok:
            return None
        return buf.tobytes()

    # ---------- internal update ----------
    def _update(self):
        if self._closing or (self.label is None) or _is_deleted(self.label) or not self.isVisible():
            self.stop()
            return

        if self.cap is None or (not self.cap.isOpened()):
            # Show debug message on empty frame
            self._render_debug()
            return

        ok, frame = self.cap.read()
        if not ok or frame is None:
            self._render_debug("Cannot read from camera")
            return

        if self.mirror:
            frame = cv2.flip(frame, 1)

        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        res = self.detector.process(rgb)

        self._last_detection = None
        self._last_metrics = None

        if res and res.detections:
            det = max(res.detections, key=lambda d: d.location_data.relative_bounding_box.width *
                                                    d.location_data.relative_bounding_box.height)
            self._last_detection = self._to_abs(det, w, h)
            self._last_metrics = self._metrics(frame, self._last_detection)
            # draw overlay
            x,y,bw,bh = self._last_detection["bbox"]
            cv2.rectangle(frame, (x,y), (x+bw, y+bh), (0,255,0), 2)
            for name,(kx,ky) in self._last_detection["keypoints"].items():
                cv2.circle(frame, (kx,ky), 3, (0,255,0), -1)

        self._last_frame = frame
        self._paint(frame)

    def _paint(self, frame):
        try:
            h, w = frame.shape[:2]
            disp = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            img = QImage(disp.data, w, h, 3*w, QImage.Format_RGB888)
            if self.label and not _is_deleted(self.label):
                self.label.setPixmap(QPixmap.fromImage(img).scaled(
                    self.label.width(), self.label.height(),
                    Qt.KeepAspectRatio, Qt.SmoothTransformation
                ))
        except RuntimeError:
            self.stop()

    def _render_debug(self, msg=None):
        if msg: self._debug = msg
        canvas = np.zeros((360, 640, 3), dtype=np.uint8)
        txt = self._debug or "Initializing camera…"
        cv2.putText(canvas, txt, (20, 200), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (200, 200, 200), 2, cv2.LINE_AA)
        self._last_frame = canvas
        self._paint(canvas)

    def _to_abs(self, detection, w, h):
        r = detection.location_data.relative_bounding_box
        x = max(0, int(r.xmin * w)); y = max(0, int(r.ymin * h))
        bw = max(1, int(r.width * w)); bh = max(1, int(r.height * h))
        kps = {}
        names = ["right_eye","left_eye","nose","mouth","right_ear","left_ear"]
        for name, kp in zip(names, detection.location_data.relative_keypoints):
            kps[name] = (int(kp.x * w), int(kp.y * h))
        return {"bbox": (x,y,bw,bh), "keypoints": kps}

    def _metrics(self, frame, det):
        k = det["keypoints"]
        w = frame.shape[1]; h = frame.shape[0]
        le_x, re_x = k["left_eye"][0], k["right_eye"][0]
        mid_eyes_x = 0.5 * (le_x + re_x)
        nose_x = k["nose"][0]
        dx = float(le_x - re_x)
        base = abs(dx) if abs(dx) > 1e-6 else 1.0
        sign = 1.0 if dx >= 0 else -1.0
        yaw = sign * ((nose_x - mid_eyes_x) / base)
        x, y, bw, bh = det["bbox"]
        area_ratio = (bw * bh) / float(w * h)
        face = frame[max(0, y):min(h, y + bh), max(0, x):min(w, x + bw)]
        gray = cv2.cvtColor(face, cv2.COLOR_BGR2GRAY) if face.size else np.zeros((1, 1), np.uint8)
        blur = float(cv2.Laplacian(gray, cv2.CV_64F).var())
        return {"yaw": yaw, "area_ratio": area_ratio, "blur": blur}

    def closeEvent(self, e):
        try:
            self.stop()
        finally:
            super().closeEvent(e)
