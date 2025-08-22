# nextAttendance-ui/screens/admin_panel.py
from functools import partial

from PyQt5.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QFrame, QTableWidget,
    QTableWidgetItem, QAbstractItemView, QCheckBox, QPushButton, QComboBox
)
from PyQt5.QtCore import Qt

from theme import make_card
from utils import api
from .base_panel import BasePanel


COL_USERID = 0
COL_NAME = 1
COL_ROLE = 2
COL_DEPT = 3
COL_REQ = 4
COL_FACEREG = 5
COL_ALLOW = 6


class AdminPanel(BasePanel):
    panel_title = "Admin Dashboard"
    panel_subtitle = "Manage Step-2 status and re-registration"

    def __init__(self, navigator):
        super().__init__(navigator)

        self._pending = set()  # userIds that admin has marked to de-register (pending submit)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        root.setSpacing(18)

        # ---- Filters/header ----
        card = make_card(QFrame(self))
        card_l = QVBoxLayout(card)
        card_l.setContentsMargins(18, 18, 18, 18)
        card_l.setSpacing(12)

        fl = QHBoxLayout()
        fl.addWidget(QLabel("Role:"))
        self.role_cb = QComboBox()
        self.role_cb.addItems(["All", "admin", "teacher", "student"])
        fl.addWidget(self.role_cb)

        fl.addWidget(QLabel("Step:"))
        # Step=2 == faceRegistered True, Step=1 == faceRegistered False
        self.step_cb = QComboBox()
        self.step_cb.addItems(["All", "1", "2"])
        fl.addWidget(self.step_cb)

        fl.addWidget(QLabel("Requires:"))
        self.req_cb = QComboBox()
        self.req_cb.addItems(["All", "true", "false"])
        fl.addWidget(self.req_cb)

        self.refresh_btn = QPushButton("Refresh")
        self.refresh_btn.setProperty("variant", "secondary")
        self.refresh_btn.clicked.connect(self.load)
        fl.addWidget(self.refresh_btn)
        fl.addStretch(1)

        # ---- Table ----
        # Columns: UserID | Name | Role | Dept | Requires | Face Reg | Allow Re-Register
        self.table = QTableWidget(0, 7, self)
        self.table.setHorizontalHeaderLabels([
            "UserID", "Name", "Role", "Dept", "Requires", "Face Reg", "Allow Re-Register"
        ])
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.verticalHeader().setVisible(False)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)

        # ---- Footer (Submit) ----
        footer = QHBoxLayout()
        footer.addStretch(1)
        self.submit_btn = QPushButton("Submit")
        self.submit_btn.setObjectName("adminSubmit")      # styled in QSS
        self.submit_btn.setProperty("variant", "secondary")
        self.submit_btn.clicked.connect(self._submit_pending)
        self.submit_btn.setVisible(False)  # only shows when there is something pending
        footer.addWidget(self.submit_btn, 0, Qt.AlignRight)

        card_l.addLayout(fl)
        card_l.addWidget(self.table)
        card_l.addLayout(footer)
        root.addWidget(card)

        # Auto refresh on filter change
        self.role_cb.currentIndexChanged.connect(self.load)
        self.step_cb.currentIndexChanged.connect(self.load)
        self.req_cb.currentIndexChanged.connect(self.load)

    def on_enter(self, **kwargs):
        self.load()

    # --------- filters / loading ----------
    def _parse_filters(self):
        role_txt = self.role_cb.currentText()
        step_txt = self.step_cb.currentText()
        req_txt = self.req_cb.currentText()

        role = None if role_txt == "All" else role_txt
        step = None if step_txt == "All" else int(step_txt)
        requires = None
        if req_txt == "true":
            requires = True
        elif req_txt == "false":
            requires = False

        return role, step, requires

    def load(self):
        # reset pending on refresh to reflect server truth
        self._pending.clear()
        self._update_submit_visibility()

        role, step, requires = self._parse_filters()
        users = api.get_admin_users(
            role=role,
            step=step,
            requiresNextAttendance=requires
        )

        # client-side filter for step if backend doesn't supply "step"
        def derive_step(u):
            if "step" in u:
                try:
                    return int(u.get("step", 0))
                except Exception:
                    pass
            return 2 if u.get("faceRegistered") else 1

        if step is not None:
            users = [u for u in users if derive_step(u) == step]

        self.table.setRowCount(len(users) if users else 0)
        if not users:
            return

        for r, u in enumerate(users):
            uid = str(u.get("userId", ""))

            # Plain cells
            self.table.setItem(r, COL_USERID, QTableWidgetItem(uid))
            self.table.setItem(r, COL_NAME, QTableWidgetItem(str(u.get("name", ""))))
            self.table.setItem(r, COL_ROLE, QTableWidgetItem(str(u.get("role", ""))))
            self.table.setItem(r, COL_DEPT, QTableWidgetItem(str(u.get("department", ""))))

            # Requires (read-only in UI)
            req_cb = QCheckBox("Requires")
            req_cb.setChecked(bool(u.get("requiresNextAttendance", False)))
            req_cb.setEnabled(False)
            self.table.setCellWidget(r, COL_REQ, req_cb)

            # Face registered text
            face_reg_txt = "Registered" if u.get("faceRegistered") else "Not Registered"
            self.table.setItem(r, COL_FACEREG, QTableWidgetItem(face_reg_txt))

            # Allow Re-Register (interactive)
            allow_cb = QCheckBox("Allow")
            allow_cb.setChecked(bool(u.get("allowReRegister", False)))
            allow_cb.stateChanged.connect(partial(self._on_allow_changed, uid))
            self.table.setCellWidget(r, COL_ALLOW, allow_cb)

    # find row by userId
    def _find_row_by_uid(self, user_id: str) -> int:
        for r in range(self.table.rowCount()):
            it = self.table.item(r, COL_USERID)
            if it and it.text() == user_id:
                return r
        return -1

    def _update_submit_visibility(self):
        self.submit_btn.setVisible(len(self._pending) > 0)

    # checkbox handler
    def _on_allow_changed(self, user_id: str, state: int):
        allow = (state == Qt.Checked)
        try:
            api.set_allow_reregister(user_id, allow)
        except Exception:
            # revert UI if server failed
            row = self._find_row_by_uid(user_id)
            if row >= 0:
                cb = self.table.cellWidget(row, COL_ALLOW)
                if cb:
                    cb.blockSignals(True)
                    cb.setChecked(not allow)
                    cb.blockSignals(False)
            return

        row = self._find_row_by_uid(user_id)
        if row < 0:
            return

        # When turning ON allow -> mark pending and show "De-registered (pending)"
        if allow:
            self._pending.add(user_id)
            self.table.setItem(row, COL_FACEREG, QTableWidgetItem("De-registered (pending)"))
        else:
            # Turning OFF allow before submit -> cancel pending and restore
            if user_id in self._pending:
                self._pending.discard(user_id)
            # best-effort restore to current server truth (most recent we know)
            self.table.setItem(row, COL_FACEREG, QTableWidgetItem("Registered"))

        self._update_submit_visibility()

    # submit all pending de-registrations
    def _submit_pending(self):
        if not self._pending:
            return

        # copy to iterate; we will clear on success
        targets = list(self._pending)
        any_fail = False

        for uid in targets:
            try:
                # finalize de-registration on server
                api.deregister_user(uid)
                # update the row locally to confirmed state
                row = self._find_row_by_uid(uid)
                if row >= 0:
                    self.table.setItem(row, COL_FACEREG, QTableWidgetItem("De-registered"))
                    # keep Allow checked so the user is permitted to register again
                    cb = self.table.cellWidget(row, COL_ALLOW)
                    if cb and not cb.isChecked():
                        cb.blockSignals(True)
                        cb.setChecked(True)
                        cb.blockSignals(False)
            except Exception:
                any_fail = True

        if not any_fail:
            self._pending.clear()
            self._update_submit_visibility()
        else:
            # if some failed, keep submit visible so admin can retry
            self._update_submit_visibility()
