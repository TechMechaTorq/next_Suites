from PyQt5.QtWidgets import QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QTableWidget, QTableWidgetItem, QAbstractItemView, QCheckBox, QPushButton, QComboBox, QSpacerItem, QSizePolicy
from theme import make_card, attach_aurora
from utils import api

class AdminScreen(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Admin • Users")

        root = QVBoxLayout(self); root.setContentsMargins(24,24,24,24); root.setSpacing(18)
        title = QLabel("Admin Dashboard"); title.setObjectName("title")
        subtitle = QLabel("Manage who requires Step-2 and re-registration locks"); subtitle.setObjectName("subtitle")

        card = make_card(QFrame(self))
        card_l = QVBoxLayout(card); card_l.setContentsMargins(18,18,18,18); card_l.setSpacing(12)

        fl = QHBoxLayout()
        fl.addWidget(QLabel("Role:")); self.role_cb = QComboBox(); self.role_cb.addItems(["All","admin","teacher","student"]); fl.addWidget(self.role_cb)
        fl.addWidget(QLabel("Step-2:")); self.step2_cb = QComboBox(); self.step2_cb.addItems(["All","true","false"]); fl.addWidget(self.step2_cb)
        fl.addWidget(QLabel("Requires:")); self.req_cb = QComboBox(); self.req_cb.addItems(["All","true","false"]); fl.addWidget(self.req_cb)
        self.refresh_btn = QPushButton("Refresh"); self.refresh_btn.setProperty("variant","secondary"); self.refresh_btn.clicked.connect(self.load); fl.addWidget(self.refresh_btn); fl.addStretch(1)

        self.table = QTableWidget(0, 7, self); self.table.setHorizontalHeaderLabels(["UserID","Name","Role","Dept","Requires","Face Reg","Lock"]); self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        card_l.addLayout(fl); card_l.addWidget(self.table)

        root.addWidget(title); root.addWidget(subtitle); root.addSpacerItem(QSpacerItem(20, 8, QSizePolicy.Minimum, QSizePolicy.Minimum)); root.addWidget(card)

        self.role_cb.currentIndexChanged.connect(self.load); self.step2_cb.currentIndexChanged.connect(self.load); self.req_cb.currentIndexChanged.connect(self.load)
        self.load()
        attach_aurora(self)

    def load(self):
        role = self.role_cb.currentText(); step2 = self.step2_cb.currentText(); req = self.req_cb.currentText()
        users = api.get_admin_users(role=None if role=="All" else role, step2=None if step2=="All" else step2, requires=None if req=="All" else req)
        self.table.setRowCount(len(users))
        for r,u in enumerate(users):
            uid = u.get("userId","")
            self.table.setItem(r,0, QTableWidgetItem(uid))
            self.table.setItem(r,1, QTableWidgetItem(u.get("name","")))
            self.table.setItem(r,2, QTableWidgetItem(str(u.get("role",""))))
            self.table.setItem(r,3, QTableWidgetItem(str(u.get("department",""))))

            req_cb = QCheckBox("Requires"); req_cb.setChecked(bool(u.get("requiresNextAttendance", False)))
            req_cb.stateChanged.connect(lambda _s, user_id=uid, box=req_cb: self._set_requires(user_id, box.isChecked()))
            self.table.setCellWidget(r,4, req_cb)

            self.table.setItem(r,5, QTableWidgetItem("Registered" if u.get("faceRegistered") else "Not Registered"))

            lock_cb = QCheckBox("Locked"); lock_cb.setChecked(bool(u.get("registrationLocked", False)))
            lock_cb.stateChanged.connect(lambda _s, user_id=uid, box=lock_cb: self._set_lock(user_id, box.isChecked()))
            self.table.setCellWidget(r,6, lock_cb)

    def _set_requires(self, user_id: str, requires: bool):
        try: api.set_requires(user_id, requires)
        except Exception: self.load()

    def _set_lock(self, user_id: str, locked: bool):
        try: api.set_registration_lock(user_id, locked)
        except Exception: self.load()
