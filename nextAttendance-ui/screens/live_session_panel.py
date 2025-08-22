from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QTableWidget, QTableWidgetItem, QFileDialog, QMessageBox, QFrame
from PyQt5.QtCore import QTimer
from theme import make_card, attach_button_pop
from utils import api
from .base_panel import BasePanel
import os, csv

class LiveSessionPanel(BasePanel):
    panel_title = "Live Attendance"
    panel_subtitle = ""

    def __init__(self, navigator):
        super().__init__(navigator)
        self.session = None
        self.sec_left = 300

        root = QVBoxLayout(self); root.setContentsMargins(24,24,24,24); root.setSpacing(18)
        self.titleL = QLabel(""); self.titleL.setObjectName("title")
        self.subL = QLabel(""); self.subL.setObjectName("subtitle")

        card = make_card(QFrame(self)); card_l = QVBoxLayout(card); card_l.setContentsMargins(18,18,18,18); card_l.setSpacing(12)

        top = QHBoxLayout()
        self.lbl_timer = QLabel("05:00"); self.lbl_timer.setObjectName("subtitle")

        self.btn_extend = QPushButton("Extend 5 min")
        self.btn_extend.setProperty("variant","secondary")
        self.btn_extend.setMinimumHeight(36)
        self.btn_extend.clicked.connect(self.extend_session)

        self.btn_export = QPushButton("Export CSV")
        self.btn_export.setProperty("variant","secondary")
        self.btn_export.setProperty("kind","dashboard")
        self.btn_export.setMinimumHeight(36)
        self.btn_export.clicked.connect(self.export_csv)

        self.btn_end = QPushButton("End Session")
        self.btn_end.setProperty("kind","dashboard")
        self.btn_end.setMinimumHeight(36)
        self.btn_end.clicked.connect(self.end_session)

        top.addWidget(self.lbl_timer)
        top.addStretch(1)
        top.addWidget(self.btn_extend)
        top.addWidget(self.btn_export)
        top.addWidget(self.btn_end)

        self.table = QTableWidget(0, 4, self)
        self.table.setHorizontalHeaderLabels(["Roll No", "Name", "Face Detected", "Time"])

        card_l.addLayout(top); card_l.addWidget(self.table)
        root.addWidget(self.titleL); root.addWidget(self.subL); root.addWidget(card)

        self.timer = QTimer(self); self.timer.timeout.connect(self.tick)
        self.poll = QTimer(self); self.poll.timeout.connect(self.refresh_attendees)

        attach_button_pop(self)

    def on_enter(self, session: dict = None, **kwargs):
        if session is not None:
            self.session = session
        if not self.session:
            return

        self.titleL.setText(f"{self.session.get('dept','')} • {self.session.get('subjectName','')}")
        self.subL.setText(f"SSID: {self.session.get('ssid')}   •   PIN: {self.session.get('pin')}")
        self.panel_subtitle = self.session.get("sessionId","")
        self.nav._window.set_header(self.panel_title, self.panel_subtitle, show_back=True)

        # Reset countdown (prefer server endsAt when available)
        self.sec_left = 300
        endsAt = self.session.get("endsAt")
        if endsAt:
            # best-effort: show 5:00 anyway; full sync would need server time
            pass

        self.timer.start(1000)
        self.poll.start(2000)
        self.refresh_attendees()

    def on_leave(self):
        if hasattr(self, "timer") and self.timer: self.timer.stop()
        if hasattr(self, "poll") and self.poll: self.poll.stop()

    def tick(self):
        if self.sec_left <= 0:
            self.end_session(); return
        self.sec_left -= 1
        m,s = divmod(self.sec_left, 60); self.lbl_timer.setText(f"{m:02d}:{s:02d}")

    def refresh_attendees(self):
        try:
            data = api.get_attendees(self.session["sessionId"])
        except Exception:
            return
        rows = sorted(data.get("attendees", []), key=lambda x: x.get("rollNo",""))
        self.table.setRowCount(len(rows))
        for r,a in enumerate(rows):
            self.table.setItem(r,0, QTableWidgetItem(a.get("rollNo","")))
            self.table.setItem(r,1, QTableWidgetItem(a.get("name","")))
            self.table.setItem(r,2, QTableWidgetItem("✓" if a.get("faceDetected") else "✗"))
            self.table.setItem(r,3, QTableWidgetItem(str(a.get("at",""))))

    def export_csv(self):
        if not self.session:
            QMessageBox.warning(self, "No session", "No active session."); return
        sid = self.session.get("sessionId")
        if not sid:
            QMessageBox.warning(self, "No session", "Missing sessionId."); return
        try:
            data = api.get_attendees(sid)
            rows = data.get("attendees", []) if isinstance(data, dict) else (data or [])
        except Exception as e:
            QMessageBox.critical(self, "Export failed", str(e)); return

        default = f"attendance_{sid}.csv"
        path, _ = QFileDialog.getSaveFileName(self, "Save CSV", default, "CSV Files (*.csv)")
        if not path: return

        try:
            with open(path, "w", newline="", encoding="utf-8") as f:
                w = csv.writer(f)
                w.writerow(["rollNo", "name", "faceDetected", "timestamp"])
                for a in rows:
                    ts = a.get("at") or a.get("seenAt") or a.get("timestamp") or ""
                    w.writerow([a.get("rollNo",""), a.get("name",""), "yes" if a.get("faceDetected") else "no", ts])
            QMessageBox.information(self, "Exported", f"Saved to:\n{os.path.abspath(path)}")
        except Exception as e:
            QMessageBox.critical(self, "Export failed", str(e))

    def extend_session(self):
        try:
            api.extend_session(self.session["sessionId"], minutes=5)
            self.sec_left += 300
        except Exception as e:
            QMessageBox.critical(self, "Extend failed", str(e))

    def end_session(self):
        try:
            if self.session and self.session.get("sessionId"):
                api.end_session(self.session["sessionId"])
        except Exception:
            pass
        finally:
            self.on_leave()
            self.nav.back()
