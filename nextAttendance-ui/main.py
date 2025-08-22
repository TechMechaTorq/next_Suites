import sys, os
from PyQt5.QtWidgets import QApplication
from theme import apply_theme
from navigator import Navigator
from app_window import AppWindow

# Panels
from screens.login_panel import LoginPanel
from screens.admin_panel import AdminPanel
from screens.teacher_subjects_panel import TeacherSubjectsPanel
from screens.live_session_panel import LiveSessionPanel
from screens.register_self_panel import RegisterSelfPanel
from screens.face_login_dialog import FaceLoginPanel
from screens.wifi_setup_panel import WifiSetupPanel

def main():
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except Exception:
        pass

    app = QApplication(sys.argv)
    apply_theme(app)

    nav = Navigator()

    # register all panels
    nav.register("login", lambda n: LoginPanel(n))
    nav.register("admin", lambda n: AdminPanel(n))
    nav.register("teacher_subjects", lambda n: TeacherSubjectsPanel(n))
    nav.register("live_session", lambda n: LiveSessionPanel(n))
    nav.register("register_self", lambda n: RegisterSelfPanel(n))
    nav.register("face_login", lambda nav, **kw: FaceLoginPanel(nav, user_id=kw.get("user_id")))
    nav.register("wifi_setup", lambda n: WifiSetupPanel(n))
    
    win = AppWindow(nav)
    win.show()

    # start at login
    nav.go("login")

    sys.exit(app.exec_())

if __name__ == "__main__":
    main()
