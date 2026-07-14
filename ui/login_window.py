# ui/login_window.py

from PyQt6.QtWidgets import (
    QWidget, QLabel, QLineEdit, QPushButton,
    QVBoxLayout, QHBoxLayout,
    QMessageBox, QFrame, QComboBox, QStackedWidget,
    QGraphicsDropShadowEffect, QApplication
)
from PyQt6.QtCore import Qt
from PyQt6.QtGui import QColor, QCloseEvent

from database.database import login_user, register_user

STYLE = """
QWidget { background-color: #0b1120; color: #e2e8f0; font-family: Segoe UI; }

QFrame#card {
    background-color: #131c31;
    border-radius: 18px;
}

QLineEdit, QComboBox {
    background-color: #1b2640;
    border: 1px solid #2c3a5e;
    border-radius: 10px;
    padding: 12px 14px;
    font-size: 14px;
    color: #e2e8f0;
}
QLineEdit:focus { border: 1px solid #818cf8; background-color: #1f2c4d; }

QPushButton {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #4f46e5, stop:1 #2563eb);
    color: white; border: none;
    border-radius: 10px; padding: 12px;
    font-size: 14px; font-weight: 600;
}
QPushButton:hover {
    background-color: qlineargradient(x1:0, y1:0, x2:1, y2:0,
        stop:0 #6366f1, stop:1 #3b82f6);
}

QPushButton#link {
    background-color: transparent;
    border: none; color: #818cf8;
    font-size: 12px; padding: 4px;
}
QPushButton#link:hover { color: #a5b4fc; }

QLabel#section { font-size: 11px; color: #6b7fa8; font-weight: 600; letter-spacing: 1px; }
"""


class RoleCard(QFrame):
    def __init__(self, icon, title, desc, color, on_select):
        super().__init__()
        self.setFixedHeight(68)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self._color = color
        self._selected = False
        self._on_select = on_select
        self._build(icon, title, desc)
        self._update_style()

    def _build(self, icon, title, desc):
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)

        icon_lbl = QLabel(icon)
        icon_lbl.setStyleSheet("font-size:24px; color:" + self._color + ";")
        icon_lbl.setFixedWidth(36)

        text_col = QVBoxLayout()
        self.title_lbl = QLabel(title)
        self.title_lbl.setStyleSheet(
            "font-size:13px; font-weight:bold; color:" + self._color + ";")
        self.desc_lbl = QLabel(desc)
        self.desc_lbl.setStyleSheet("font-size:10px; color:#64748b;")
        text_col.addWidget(self.title_lbl)
        text_col.addWidget(self.desc_lbl)
        text_col.setSpacing(2)

        lay.addWidget(icon_lbl)
        lay.addLayout(text_col)
        lay.addStretch()

    def _update_style(self):
        if self._selected:
            self.setStyleSheet(
                "QFrame{"
                "background:" + self._color + "22;"
                "border:2px solid " + self._color + ";"
                "border-radius:10px;}"
            )
        else:
            self.setStyleSheet(
                "QFrame{"
                "background:#1b2640;"
                "border:1px solid #2c3a5e;"
                "border-radius:10px;}"
            )

    def set_selected(self, val):
        self._selected = val
        self._update_style()

    def mousePressEvent(self, event):
        self._on_select()


class LoginWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("EEG Dashboard Pro")
        self.setFixedSize(460, 720)
        self.setStyleSheet(STYLE)
        self.dashboard = None
        self._selected_login_role = "student"
        self._selected_reg_role   = "student"
        self._build_ui()

    def _build_ui(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(20, 30, 20, 30)
        outer.setAlignment(Qt.AlignmentFlag.AlignCenter)

        card = QFrame()
        card.setObjectName("card")
        card.setFixedWidth(400)

        shadow = QGraphicsDropShadowEffect()
        shadow.setBlurRadius(50)
        shadow.setColor(QColor(37, 99, 235, 160))
        shadow.setOffset(0, 12)
        card.setGraphicsEffect(shadow)

        card_lay = QVBoxLayout(card)
        card_lay.setContentsMargins(0, 0, 0, 0)
        card_lay.setSpacing(0)

        header = QVBoxLayout()
        header.setContentsMargins(40, 32, 40, 8)
        header.setSpacing(4)

        logo = QLabel("⚡")
        logo.setStyleSheet("font-size:38px;")
        logo.setAlignment(Qt.AlignmentFlag.AlignCenter)

        title = QLabel("EEG Dashboard Pro")
        title.setStyleSheet("font-size:22px; font-weight:800; color:#93c5fd;")
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)

        subtitle = QLabel("Brainwave analysis platform")
        subtitle.setStyleSheet("font-size:11px; color:#475569;")
        subtitle.setAlignment(Qt.AlignmentFlag.AlignCenter)

        header.addWidget(logo)
        header.addWidget(title)
        header.addWidget(subtitle)
        card_lay.addLayout(header)

        self.stack = QStackedWidget()
        self.stack.addWidget(self._build_login_page())
        self.stack.addWidget(self._build_register_page())
        card_lay.addWidget(self.stack)

        outer.addWidget(card)

    def _build_login_page(self):
        page = QFrame()
        lay  = QVBoxLayout(page)
        lay.setContentsMargins(40, 18, 40, 32)
        lay.setSpacing(0)

        self.username = QLineEdit()
        self.username.setPlaceholderText("Username")
        self.password = QLineEdit()
        self.password.setPlaceholderText("Password")
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.password.returnPressed.connect(self.login)

        lay.addWidget(self.username)
        lay.addSpacing(10)
        lay.addWidget(self.password)
        lay.addSpacing(20)

        role_lbl = QLabel("LOGIN AS")
        role_lbl.setObjectName("section")
        lay.addWidget(role_lbl)
        lay.addSpacing(8)

        self.login_researcher_card = RoleCard(
            "🔬", "Researcher",
            "Full access — all EEG tools, parameters & analysis",
            "#a78bfa",
            lambda: self._select_login_role("researcher")
        )
        self.login_student_card = RoleCard(
            "🎓", "Student",
            "Session recording, reports & basic dashboard",
            "#34d399",
            lambda: self._select_login_role("student")
        )
        self._select_login_role("student")

        lay.addWidget(self.login_researcher_card)
        lay.addSpacing(6)
        lay.addWidget(self.login_student_card)
        lay.addSpacing(22)

        login_btn = QPushButton("Sign In")
        login_btn.clicked.connect(self.login)
        lay.addWidget(login_btn)
        lay.addSpacing(12)

        switch_btn = QPushButton("Don't have an account? Create one")
        switch_btn.setObjectName("link")
        switch_btn.clicked.connect(lambda: self.stack.setCurrentIndex(1))
        lay.addWidget(switch_btn)
        lay.addStretch()
        return page

    def _select_login_role(self, role):
        self._selected_login_role = role
        self.login_researcher_card.set_selected(role == "researcher")
        self.login_student_card.set_selected(role == "student")

    def _build_register_page(self):
        page = QFrame()
        lay  = QVBoxLayout(page)
        lay.setContentsMargins(40, 18, 40, 24)
        lay.setSpacing(0)

        self.reg_username = QLineEdit()
        self.reg_username.setPlaceholderText("Choose a username")
        self.reg_password = QLineEdit()
        self.reg_password.setPlaceholderText("Choose a password")
        self.reg_password.setEchoMode(QLineEdit.EchoMode.Password)

        lay.addWidget(self.reg_username)
        lay.addSpacing(8)
        lay.addWidget(self.reg_password)
        lay.addSpacing(14)

        info_lbl = QLabel("PERSONAL INFO")
        info_lbl.setObjectName("section")
        lay.addWidget(info_lbl)
        lay.addSpacing(6)

        self.reg_fullname = QLineEdit()
        self.reg_fullname.setPlaceholderText("Full name")
        lay.addWidget(self.reg_fullname)
        lay.addSpacing(8)

        ag_row = QHBoxLayout()
        self.reg_age    = QLineEdit()
        self.reg_age.setPlaceholderText("Age")
        self.reg_gender = QComboBox()
        self.reg_gender.addItems(["Male", "Female", "Other"])
        ag_row.addWidget(self.reg_age)
        ag_row.addWidget(self.reg_gender)
        lay.addLayout(ag_row)
        lay.addSpacing(14)

        role_lbl = QLabel("ACCOUNT TYPE")
        role_lbl.setObjectName("section")
        lay.addWidget(role_lbl)
        lay.addSpacing(6)

        self.reg_researcher_card = RoleCard(
            "🔬", "Researcher",
            "Full access to all parameters and analysis tools",
            "#a78bfa",
            lambda: self._select_reg_role("researcher")
        )
        self.reg_student_card = RoleCard(
            "🎓", "Student",
            "Session recording, reports & basic tools only",
            "#34d399",
            lambda: self._select_reg_role("student")
        )
        self._select_reg_role("student")

        lay.addWidget(self.reg_researcher_card)
        lay.addSpacing(6)
        lay.addWidget(self.reg_student_card)
        lay.addSpacing(18)

        create_btn = QPushButton("Create Account")
        create_btn.clicked.connect(self.register)
        lay.addWidget(create_btn)
        lay.addSpacing(10)

        back_btn = QPushButton("Already have an account? Sign in")
        back_btn.setObjectName("link")
        back_btn.clicked.connect(lambda: self.stack.setCurrentIndex(0))
        lay.addWidget(back_btn)
        lay.addStretch()
        return page

    def _select_reg_role(self, role):
        self._selected_reg_role = role
        self.reg_researcher_card.set_selected(role == "researcher")
        self.reg_student_card.set_selected(role == "student")

    def login(self):
        username = self.username.text().strip()
        password = self.password.text().strip()
        if not username or not password:
            QMessageBox.warning(self, "Missing Info",
                                "Please enter both username and password.")
            return
        user = login_user(username, password)
        if not user:
            QMessageBox.warning(self, "Login Failed",
                                "Invalid username or password.")
            return
        db_username, role, full_name, age, gender = user
        selected_role = self._selected_login_role
        if role != selected_role:
            QMessageBox.warning(
                self, "Access Denied",
                f"This account is registered as '{role}', not '{selected_role}'.\n"
                f"Please select the correct role.")
            return
        self.open_dashboard(db_username, role, full_name, age, gender)

    def register(self):
        username  = self.reg_username.text().strip()
        password  = self.reg_password.text().strip()
        full_name = self.reg_fullname.text().strip()
        age_text  = self.reg_age.text().strip()
        gender    = self.reg_gender.currentText()
        if not username or not password or not full_name or not age_text:
            QMessageBox.warning(self, "Missing Info", "Please fill all fields.")
            return
        try:
            age = int(age_text)
        except ValueError:
            QMessageBox.warning(self, "Invalid Age", "Age must be a number.")
            return
        role    = self._selected_reg_role
        success = register_user(username, password, role, full_name, age, gender)
        if success:
            QMessageBox.information(
                self, "Account Created",
                f"Account created as {role.title()}. You can now sign in.")
            self.stack.setCurrentIndex(0)
        else:
            QMessageBox.warning(self, "Error", "Username already exists.")

    def open_dashboard(self, username, role, full_name, age, gender):
        try:
            from ui.dashboard import Dashboard
            self.dashboard = Dashboard(
                login_window=self, user_role=role, username=username,
                full_name=full_name, age=age, gender=gender
            )
            self.dashboard.show()
            self.dashboard.raise_()
            self.dashboard.activateWindow()
            self.hide()
        except Exception as e:
            import traceback
            traceback.print_exc()
            QMessageBox.critical(
                self, "Dashboard Error",
                f"Failed to open dashboard:\n{e}\n\n"
                "Check console for details."
                "See console (terminal window) for full error details."
            )

    def closeEvent(self, event: QCloseEvent):
        app = QApplication.instance()
        if app:
            app.quit()
        event.accept()