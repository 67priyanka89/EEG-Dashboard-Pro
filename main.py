# main.py

import sys
import os

# Fix paths for PyInstaller .exe
if getattr(sys, 'frozen', False):
    os.chdir(os.path.dirname(sys.executable))
from PyQt6.QtWidgets import QApplication

from database.database import init_db
from ui.login_window import LoginWindow


def main():
    init_db()

    app = QApplication(sys.argv)
    app.setQuitOnLastWindowClosed(False)

    window = LoginWindow()
    window.show()

    sys.exit(app.exec())


if __name__ == "__main__":
    main()