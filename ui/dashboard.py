# ui/dashboard.py

from PyQt6.QtWidgets import (
    QWidget, QHBoxLayout, QVBoxLayout, QLabel,
    QListWidget, QFrame, QStackedWidget, QPushButton,
    QMessageBox, QApplication
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QCloseEvent

from eeg.engine import EEGEngine
from ui.pages.styles import DARK
from ui.pages.home_page import HomePage
from ui.pages.upload_page import UploadPage
from ui.pages.session_page import SessionPage
from ui.pages.impedance_page import ImpedancePage
from ui.pages.settings_page import SettingsPage
from updater import check_for_update


class PlaceholderPage(QWidget):
    def __init__(self, name, subtitle="Coming soon."):
        super().__init__()
        lay = QVBoxLayout(self)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lbl = QLabel(name)
        lbl.setObjectName("title")
        lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        sub = QLabel(subtitle)
        sub.setObjectName("subtitle")
        sub.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(lbl)
        lay.addWidget(sub)


RESEARCHER_PAGES = [
    ("🏠  Home",        "Home"),
    ("📁  Upload File", "Upload File"),
    ("📊  Parameters",  "Parameters"),
    ("⚡  Impedance",   "Impedance Map"),
    ("📝  Session",     "Session"),
    ("⚙   Settings",   "Settings"),
]

STUDENT_PAGES = [
    ("🏠  Home",      "Home"),
    ("📝  Session",   "Session"),
    ("⚙   Settings", "Settings"),
]


class Dashboard(QWidget):

    def __init__(self, login_window=None, user_role="student", username="",
                 full_name="", age=None, gender=""):
        super().__init__()
        self.login_window = login_window
        self.user_role = user_role
        self.username  = username
        self.full_name = full_name
        self.age       = age
        self.gender    = gender
        self.engine    = EEGEngine()
        self.PAGES     = (RESEARCHER_PAGES if user_role == "researcher"
                          else STUDENT_PAGES)

        self.setWindowTitle("EEG Dashboard Pro")
        self.setGeometry(80, 60, 1280, 780)
        self.setMinimumSize(1000, 650)
        self.setStyleSheet(DARK)
        self._closing_for_logout = False
        self._build_ui()
        self._start_timer()
        QTimer.singleShot(5000, self._check_updates)

    def _check_updates(self):
        check_for_update(parent=self, silent=True)

    def _build_ui(self):
        root = QHBoxLayout(self)
        root.setSpacing(0)
        root.setContentsMargins(0, 0, 0, 0)

        if self.user_role == "researcher":
            sb_accent     = "#4f46e5"
            sb_logo_color = "#a78bfa"
            role_icon_txt = "🔬 Researcher"
        else:
            sb_accent     = "#059669"
            sb_logo_color = "#34d399"
            role_icon_txt = "🎓 Student"

        # ── Sidebar ───────────────────────────────────────────────
        sidebar = QFrame()
        sidebar.setFixedWidth(215)
        sidebar.setStyleSheet(
            "background-color:#1e293b; border-right:1px solid #334155;")

        sb = QVBoxLayout(sidebar)
        sb.setContentsMargins(0, 0, 0, 0)
        sb.setSpacing(0)

        # Banner
        banner = QFrame()
        banner.setStyleSheet(
            "background-color:" + sb_accent + "22;"
            "border-bottom:1px solid " + sb_accent + "44;")
        banner_lay = QVBoxLayout(banner)
        banner_lay.setContentsMargins(16, 14, 16, 12)
        banner_lay.setSpacing(2)
        logo_lbl = QLabel("⚡ EEG Pro")
        logo_lbl.setStyleSheet(
            "font-size:16px; font-weight:bold; color:" + sb_logo_color + ";")
        role_lbl = QLabel(role_icon_txt)
        role_lbl.setStyleSheet(
            "font-size:11px; color:" + sb_logo_color + "; font-weight:600;")
        banner_lay.addWidget(logo_lbl)
        banner_lay.addWidget(role_lbl)
        sb.addWidget(banner)

        # Nav list
        nav_style = (
            "QListWidget {"
            "  background: transparent; border: none; padding-top: 6px;"
            "}"
            "QListWidget::item {"
            "  padding: 11px 18px; border-radius: 8px;"
            "  margin: 1px 8px; color: #94a3b8; font-size: 13px;"
            "}"
            "QListWidget::item:selected {"
            "  background: " + sb_accent + "; color: white;"
            "}"
            "QListWidget::item:hover {"
            "  background: " + sb_accent + "44; color: #e2e8f0;"
            "}"
        )
        self.nav = QListWidget()
        self.nav.setStyleSheet(nav_style)
        for icon_name, _ in self.PAGES:
            self.nav.addItem(icon_name)
        self.nav.setCurrentRow(0)
        self.nav.currentRowChanged.connect(self._switch_page)
        sb.addWidget(self.nav, stretch=1)

        # User info + Logout
        user_frame = QFrame()
        user_frame.setStyleSheet(
            "border-top:1px solid #334155; background:transparent;")
        uf_lay = QVBoxLayout(user_frame)
        uf_lay.setContentsMargins(14, 10, 14, 12)
        uf_lay.setSpacing(6)

        info_row = QHBoxLayout()
        avatar = QLabel("🔬" if self.user_role == "researcher" else "🎓")
        avatar.setStyleSheet("font-size:20px;")
        avatar.setFixedWidth(28)
        name_col = QVBoxLayout()
        name_col.setSpacing(1)
        nm = QLabel(self.full_name or self.username)
        nm.setStyleSheet("color:#e2e8f0; font-size:12px; font-weight:bold;")
        rm = QLabel(self.user_role.title())
        rm.setStyleSheet("color:" + sb_logo_color + "; font-size:10px;")
        name_col.addWidget(nm)
        name_col.addWidget(rm)
        info_row.addWidget(avatar)
        info_row.addLayout(name_col)
        uf_lay.addLayout(info_row)

        logout_btn = QPushButton("⬅  Logout")
        logout_btn.setStyleSheet(
            "QPushButton {"
            "  background-color: #1e293b;"
            "  color: #f87171;"
            "  border: 1px solid #f8717144;"
            "  border-radius: 8px;"
            "  padding: 7px 12px;"
            "  font-size: 12px;"
            "  font-weight: 600;"
            "}"
            "QPushButton:hover {"
            "  background-color: #f8717122;"
            "  border: 1px solid #f87171;"
            "}"
        )
        logout_btn.clicked.connect(self._logout)
        uf_lay.addWidget(logout_btn)
        sb.addWidget(user_frame)

        # ── Right content ─────────────────────────────────────────
        right = QVBoxLayout()
        right.setContentsMargins(14, 12, 14, 12)
        right.setSpacing(10)

        top = QHBoxLayout()
        self.page_title = QLabel("Home")
        self.page_title.setObjectName("title")
        top.addWidget(self.page_title)
        top.addStretch()
        right.addLayout(top)

        self.stack = QStackedWidget()
        self._page_index = {}

        # Home — both roles
        self.home_page = HomePage(self.engine)
        self._add_page("Home", self.home_page)

        if self.user_role == "researcher":
            # Upload File
            self.upload_page = UploadPage(self.engine, self._on_source_connected)
            self._add_page("Upload File", self.upload_page)

            # Parameters
            try:
                from ui.pages.parameters_page import ParametersPage
                self.parameters_page = ParametersPage(self.engine)
            except ImportError:
                self.parameters_page = PlaceholderPage(
                    "Parameters",
                    "parameters_page.py not found in ui/pages/")
            self._add_page("Parameters", self.parameters_page)

            # Impedance
            self.impedance_page = ImpedancePage(self.engine)
            self._add_page("Impedance Map", self.impedance_page)

        # Session — both roles
        self.session_page = SessionPage(
            self.engine, self.username, self._on_session_saved)
        self._add_page("Session", self.session_page)

        # Settings — both roles (REAL page, not placeholder)
        self.settings_page = SettingsPage(engine=self.engine)
        self._add_page("Settings", self.settings_page)

        right.addWidget(self.stack, stretch=1)
        right_frame = QFrame()
        right_frame.setLayout(right)

        root.addWidget(sidebar)
        root.addWidget(right_frame, stretch=1)

    def _add_page(self, name, widget):
        idx = self.stack.addWidget(widget)
        self._page_index[name] = idx

    def _start_timer(self):
        self.timer = QTimer()
        self.timer.timeout.connect(self._tick)
        self.timer.start(150)

    def _tick(self):
        try:
            row = self.nav.currentRow()
            if row < 0 or row >= len(self.PAGES):
                return
            current_name = self.PAGES[row][1]
            if current_name == "Home":
                self.home_page.refresh()
            elif current_name == "Upload File" and self.user_role == "researcher":
                self.upload_page.refresh()
            elif current_name == "Parameters" and self.user_role == "researcher":
                if hasattr(self.parameters_page, "refresh"):
                    self.parameters_page.refresh()
            elif current_name == "Session":
                self.session_page.refresh()
        except Exception:
            import traceback
            traceback.print_exc()

    def _switch_page(self, row):
        if row < 0 or row >= len(self.PAGES):
            return
        _, name = self.PAGES[row]
        self.page_title.setText(name)
        idx = self._page_index.get(name, 0)
        self.stack.setCurrentIndex(idx)

    def _on_source_connected(self):
        self.home_page.refresh()

    def _on_session_saved(self):
        pass

    def _logout(self):
        reply = QMessageBox.question(
            self, "Logout",
            "Are you sure you want to logout?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No
        )
        if reply == QMessageBox.StandardButton.Yes:
            self.timer.stop()
            self.engine.disconnect_live()
            self._closing_for_logout = True
            if self.login_window:
                self.login_window.show()
            self.close()

    def closeEvent(self, event: QCloseEvent):
        if hasattr(self, 'timer'):
            self.timer.stop()
        if self.engine:
            self.engine.disconnect_live()
        if not self._closing_for_logout:
            app = QApplication.instance()
            if app:
                app.quit()
        event.accept()