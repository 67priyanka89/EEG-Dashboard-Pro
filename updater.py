import json
import os
import sys
import tempfile
import threading
from urllib.request import urlopen, Request
from urllib.error import URLError

from PyQt6.QtWidgets import (
    QDialog, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QProgressBar, QMessageBox
)
from PyQt6.QtCore import Qt, QTimer
from PyQt6.QtGui import QFont

from version import VERSION, APP_NAME, GITHUB_OWNER, GITHUB_REPO


UPDATE_URL = f"https://api.github.com/repos/{GITHUB_OWNER}/{GITHUB_REPO}/releases/latest"


def _parse_version(v: str) -> tuple:
    return tuple(int(x) for x in v.lstrip("vV").split("."))


class UpdateCheckThread(threading.Thread):
    def __init__(self, callback):
        super().__init__(daemon=True)
        self.callback = callback

    def run(self):
        try:
            req = Request(UPDATE_URL, headers={"User-Agent": "EEG-Dashboard-Pro"})
            resp = urlopen(req, timeout=10)
            data = json.loads(resp.read().decode("utf-8"))
            latest_tag = data.get("tag_name", "")
            if not latest_tag:
                self.callback(None, "No version tag found")
                return
            assets = data.get("assets", [])
            if not assets:
                self.callback(None, "No download assets found")
                return
            exe_asset = None
            for asset in assets:
                name = asset.get("name", "")
                if name.endswith(".exe") and APP_NAME.replace(" ", "") in name.replace(" ", ""):
                    exe_asset = asset
                    break
            if not exe_asset:
                exe_asset = assets[0]
            download_url = exe_asset.get("browser_download_url")
            self.callback((latest_tag, download_url), None)
        except URLError as e:
            self.callback(None, f"Network error: {e.reason}")
        except Exception as e:
            self.callback(None, str(e))


class UpdateDialog(QDialog):
    def __init__(self, current_ver, new_ver, download_url, parent=None):
        super().__init__(parent)
        self.download_url = download_url
        self.new_ver = new_ver
        self._setup_ui(current_ver, new_ver)

    def _setup_ui(self, current_ver, new_ver):
        self.setWindowTitle("Update Available")
        self.setFixedSize(420, 200)
        layout = QVBoxLayout(self)

        title = QLabel(f"New version available: {new_ver}")
        title_font = QFont()
        title_font.setPointSize(14)
        title_font.setBold(True)
        title.setFont(title_font)
        title.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(title)

        info = QLabel(f"Current: {current_ver}  →  New: {new_ver}")
        info.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(info)

        self.progress = QProgressBar()
        self.progress.setVisible(False)
        layout.addWidget(self.progress)

        self.status_label = QLabel("")
        self.status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        layout.addWidget(self.status_label)

        btn_layout = QHBoxLayout()
        self.install_btn = QPushButton("Download & Install")
        self.install_btn.clicked.connect(self._start_download)
        self.skip_btn = QPushButton("Skip")
        self.skip_btn.clicked.connect(self.reject)
        btn_layout.addWidget(self.install_btn)
        btn_layout.addWidget(self.skip_btn)
        layout.addLayout(btn_layout)

    def _start_download(self):
        self.install_btn.setEnabled(False)
        self.skip_btn.setEnabled(False)
        self.progress.setVisible(True)
        self.progress.setRange(0, 0)
        self.status_label.setText("Downloading update...")
        QTimer.singleShot(100, self._download)

    def _download(self):
        thread = threading.Thread(target=self._do_download, daemon=True)
        thread.start()

    def _do_download(self):
        try:
            temp_dir = tempfile.gettempdir()
            exe_name = f"{APP_NAME.replace(' ', '')}_v{self.new_ver}.exe"
            update_path = os.path.join(temp_dir, exe_name)

            req = Request(self.download_url, headers={"User-Agent": "EEG-Dashboard-Pro"})
            resp = urlopen(req, timeout=120)
            total = int(resp.headers.get("Content-Length", 0))
            downloaded = 0
            chunk_size = 8192

            with open(update_path, "wb") as f:
                while True:
                    chunk = resp.read(chunk_size)
                    if not chunk:
                        break
                    f.write(chunk)
                    downloaded += len(chunk)
                    if total > 0:
                        pct = int(downloaded * 100 / total)
                        self._update_progress(pct)

            self._update_progress(100)
            self.status_label.setText("Download complete. Installing...")
            self._install_update(update_path)
        except Exception as e:
            self._show_error(f"Download failed: {e}")

    def _update_progress(self, pct):
        def _set():
            self.progress.setRange(0, 100)
            self.progress.setValue(pct)
            self.status_label.setText(f"Downloading... {pct}%")
        QTimer.singleShot(0, _set)

    def _install_update(self, new_exe_path):
        if not getattr(sys, 'frozen', False):
            QMessageBox.information(
                self, "Update Downloaded",
                f"Update downloaded to:\n{new_exe_path}\n\n"
                "Replace the old exe manually (running from source)."
            )
            self.accept()
            return

        current_exe = sys.executable
        script_path = os.path.join(
            os.path.dirname(current_exe),
            f"_update_{APP_NAME.replace(' ', '')}.cmd"
        )
        script_content = (
            f'@echo off\n'
            f'taskkill /f /im "{os.path.basename(current_exe)}" >nul 2>&1\n'
            f'timeout /t 2 /nobreak >nul\n'
            f'move /y "{new_exe_path}" "{current_exe}"\n'
            f'start "" "{current_exe}"\n'
            f'del "%~f0"\n'
        )
        with open(script_path, "w") as f:
            f.write(script_content)

        self.status_label.setText("Restarting...")
        os.startfile(script_path)
        sys.exit(0)

    def _show_error(self, msg):
        def _show():
            QMessageBox.critical(self, "Update Error", msg)
            self.reject()
        QTimer.singleShot(0, _show)


def check_for_update(parent=None, silent=False):
    def _on_result(result, error):
        if error:
            if not silent:
                QMessageBox.information(parent, "Update Check", f"Could not check: {error}")
            return
        latest_tag, download_url = result
        try:
            if _parse_version(latest_tag) > _parse_version(VERSION):
                dialog = UpdateDialog(VERSION, latest_tag, download_url, parent)
                dialog.exec()
            else:
                if not silent:
                    QMessageBox.information(parent, "Update Check", "You have the latest version.")
        except Exception:
            if not silent:
                QMessageBox.information(parent, "Update Check", "Could not compare versions.")

    thread = UpdateCheckThread(_on_result)
    thread.start()
