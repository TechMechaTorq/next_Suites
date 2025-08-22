from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QFileDialog, QMessageBox, QFrame
from PyQt5.QtCore import QTimer
from theme import make_card, attach_aurora
from utils import api
from PyQt5.QtCore import QTimer, Qt 

class LiveSessionScreen(QWidget):
    def __init__(self, session: dict, parent=None):
        # force a top-level window regardless of parent
        super().__init__(None)
        self.setWindowFlag(Qt.Window, True)
        self.setAttribute(Qt.WA_DeleteOnClose, True)
        self.session = session
        self.setWindowTitle("Live Attendance")
        self.resize(920, 600)

        root = QVBoxLayout(self); root.setContentsMargins(24,24,24,24); root.setSpacing(18)
        title = QLabel(f"{session.get('dept','')} • {session.get('subjectName','')}"); title.setObjectName("title")
        subtitle = QLabel(f"SSID: {session.get('ssid')}   •   PIN: {session.get('pin')}"); subtitle.setObjectName("subtitle")

        card = make_card(QFrame(self)); card_l = QVBoxLayout(card); card_l.setContentsMargins(18,18,18,18); card_l.setSpacing(12)

        top = QHBoxLayout()
        self.lbl_timer = QLabel("05:00"); self.lbl_timer.setObjectName("subtitle")
        self.btn_export = QPushButton("Export CSV"); self.btn_export.setProperty("variant","secondary"); self.btn_export.clicked.connect(self.export_csv)
        self.btn_end = QPushButton("End Session"); self.btn_end.clicked.connect(self.end_session)
        top.addWidget(self.lbl_timer); top.addStretch(1); top.addWidget(self.btn_export); top.addWidget(self.btn_end)

        self.table = QTableWidget(0, 4, self); self.table.setHorizontalHeaderLabels(["Roll No", "Name", "Face Detected", "Time"])

        card_l.addLayout(top); card_l.addWidget(self.table)
        root.addWidget(title); root.addWidget(subtitle); root.addWidget(card)

        self.sec_left = 300
        self.timer = QTimer(self); self.timer.timeout.connect(self.tick); self.timer.start(1000)
        self.poll = QTimer(self); self.poll.timeout.connect(self.refresh_attendees); self.poll.start(2000)

        attach_aurora(self)

    def tick(self):
        if self.sec_left <= 0: self.end_session(); return
        self.sec_left -= 1; m, s = divmod(self.sec_left, 60); self.lbl_timer.setText(f"{m:02d}:{s:02d}")

    def refresh_attendees(self):
        try:
            data = api.get_attendees(self.session["sessionId"])
        except Exception:
            # swallow intermittent timeouts; keep window alive
            return

        rows = sorted(data.get("attendees", []), key=lambda x: x.get("rollNo",""))
        self.table.setRowCount(len(rows))
        for r, a in enumerate(rows):
            self.table.setItem(r, 0, QTableWidgetItem(a.get("rollNo","")))
            self.table.setItem(r, 1, QTableWidgetItem(a.get("name","")))
            self.table.setItem(r, 2, QTableWidgetItem("✓" if a.get("faceDetected") else "✗"))
            self.table.setItem(r, 3, QTableWidgetItem(str(a.get("at",""))))

    def export_csv(self):
        try:
            content = api.export_csv(self.session["sessionId"])
            from pathlib import Path
            default = f"attendance_{self.session['sessionId']}.csv"
            path, _ = QFileDialog.getSaveFileName(self, "Save CSV", default, "CSV Files (*.csv)")
            if path: Path(path).write_bytes(content)
        except Exception as e:
            QMessageBox.critical(self, "Export failed", str(e))

    def end_session(self):
        try:
            api.end_session(self.session["sessionId"])
        finally:
            if hasattr(self, "timer") and self.timer: self.timer.stop()
            if hasattr(self, "poll") and self.poll: self.poll.stop()
            self.close()

    def closeEvent(self, e):
        try:
            if hasattr(self, "timer") and self.timer: self.timer.stop()
            if hasattr(self, "poll") and self.poll: self.poll.stop()
        finally:
            super().closeEvent(e)
