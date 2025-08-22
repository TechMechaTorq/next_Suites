from PyQt5.QtWidgets import QWidget

class BasePanel(QWidget):
    panel_title = ""
    panel_subtitle = ""
    panel_back = True  # show back button in header

    def __init__(self, navigator, parent=None):
        super().__init__(parent)
        self.nav = navigator

    # optional hooks
    def on_enter(self, **kwargs): pass
    def on_leave(self): pass
