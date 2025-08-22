from PyQt5.QtWidgets import QMainWindow, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton, QFrame, QStackedWidget
from PyQt5.QtCore import Qt, QEvent
from theme import make_card, attach_aurora

class AppWindow(QMainWindow):
    def __init__(self, navigator, parent=None):
        super().__init__(parent)
        self.setWindowTitle("nextAttendance")
        self.resize(1100, 760)
        self.setObjectName("rootWindow")  # for QSS

        # Central container
        central = QWidget(self)
        central.setObjectName("centralWidget")  # for QSS transparency rule
        central.setAutoFillBackground(False)
        self.setCentralWidget(central)

        root = QVBoxLayout(central)
        root.setContentsMargins(16,16,16,16)
        root.setSpacing(16)

        # Header (glass card)
        header_card = make_card(QFrame(self))
        hl = QHBoxLayout(header_card); hl.setContentsMargins(14,14,14,14); hl.setSpacing(10)
        self.back_btn = QPushButton("← Back"); self.back_btn.setProperty("variant","secondary")
        self.back_btn.clicked.connect(navigator.back)
        self.title = QLabel("nextAttendance"); self.title.setObjectName("title")
        self.subtitle = QLabel(""); self.subtitle.setObjectName("subtitle")
        title_box = QVBoxLayout(); title_box.setContentsMargins(0,0,0,0)
        title_box.addWidget(self.title); title_box.addWidget(self.subtitle)
        hl.addWidget(self.back_btn); hl.addLayout(title_box); hl.addStretch(1)

        # Content stack (transparent via QSS)
        self.stack = QStackedWidget(self)
        self.stack.setObjectName("contentStack")

        root.addWidget(header_card)
        root.addWidget(self.stack, 1)

        # Attach aurora (parented to central so it matches content size)
        self._aurora = attach_aurora(self)

        navigator._bind(self, self.stack)

    def set_header(self, title: str = "", subtitle: str = "", show_back: bool = True):
        if title is not None: self.title.setText(title or "")
        if subtitle is not None: self.subtitle.setText(subtitle or "")
        self.back_btn.setVisible(bool(show_back))

    # Belt & suspenders: if the window changes state, refit the aurora
    def changeEvent(self, e):
        super().changeEvent(e)
        if e.type() == QEvent.WindowStateChange and getattr(self, "_aurora", None):
            base = self.centralWidget() or self
            self._aurora.setGeometry(base.rect())
            self._aurora.lower()

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if getattr(self, "_aurora", None):
            base = self.centralWidget() or self
            self._aurora.setGeometry(base.rect())
            self._aurora.lower()
