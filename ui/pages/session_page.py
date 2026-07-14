# ui/pages/session_page.py
import os
import json
import shutil
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QStackedWidget, QGridLayout, QFrame, QScrollArea
)
from PyQt6.QtCore import Qt

from eeg.engine import EEGEngine
from database.database import get_user_sessions
from ui.pages.session_runner import SessionRunner


# (name, icon, duration_sec, voice_cue)
PROTOCOLS = [
    ("Calibration",      "🧪",  30,  "Calibration starting. Open your eyes and relax."),
    ("Eyes Open",        "👁",  300, "Eyes open session. Stay relaxed, look at a fixed point."),
    ("Eyes Closed",      "😌",  300, "Eyes closed session. Close your eyes and breathe naturally."),
    ("Inhale-Exhale",    "🌬",  300, "Inhale for 4 seconds, exhale for 4 seconds. Begin now."),
    ("Box Breathing",    "⬜",  300, "Box breathing. Inhale 4, hold 4, exhale 4, hold 4."),
    ("Trataka",          "🕯",  300, "Trataka starting. Gaze steadily at the candle flame."),
    ("Watching Video",   "📺",  300, "Video session. Watch the screen naturally."),
    ("Meditation",       "🧘",  600, "Meditation starting. Close your eyes and focus inward."),
    ("Mental Arithmetic","🔢",  300, "Mental arithmetic. Solve the problems shown on screen."),
    # 👇 ADD THESE TWO LINES
    ("SART",              "🎯", 300, "SART starting. Respond to every number except 3."),
    ("Eye Blink",         "👀", 30,  "Eye blink task. Blink your eyes normally when prompted."),
]


class ProtocolCard(QFrame):
    def __init__(self, name, icon, duration, on_select):
        super().__init__()
        self.setObjectName("card")
        self.setFixedSize(145, 115)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

        lay = QVBoxLayout(self)
        lay.setSpacing(4)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setAlignment(Qt.AlignmentFlag.AlignCenter)

        icon_lbl = QLabel(icon)
        icon_lbl.setStyleSheet("font-size:30px;")
        icon_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        name_lbl = QLabel(name)
        name_lbl.setStyleSheet("font-size:11px; color:#e2e8f0; font-weight:bold;")
        name_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name_lbl.setWordWrap(True)

        m, s = divmod(duration, 60)
        dur_lbl = QLabel(f"{m}:{s:02d}")
        dur_lbl.setStyleSheet("font-size:10px; color:#64748b;")
        dur_lbl.setAlignment(Qt.AlignmentFlag.AlignCenter)

        lay.addWidget(icon_lbl)
        lay.addWidget(name_lbl)
        lay.addWidget(dur_lbl)

        self.mousePressEvent = lambda e: on_select(name)

    def set_hover(self, on):
        if on:
            self.setStyleSheet(
                "QFrame#card{background:#2563eb;border-radius:12px;border:2px solid #60a5fa;}"
            )
        else:
            self.setStyleSheet(
                "QFrame#card{background:#1e293b;border-radius:12px;border:1px solid #334155;}"
            )

    def enterEvent(self, e):
        self.set_hover(True)

    def leaveEvent(self, e):
        self.set_hover(False)


class SessionPage(QWidget):
    def __init__(self, engine: EEGEngine, username, on_session_saved_callback=None):
        super().__init__()
        self.engine = engine
        self.username = username
        self.on_session_saved_callback = on_session_saved_callback
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)

        self.stack = QStackedWidget()

        # ── View 0: Card grid ──
        self.stack.addWidget(self._build_card_view())

        # ── View 1: Session runner ──
        self.runner = SessionRunner(self.engine, self.username, self._show_cards)
        self.stack.addWidget(self.runner)

        self.stack.setCurrentIndex(0)
        outer.addWidget(self.stack)

    def _build_card_view(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setSpacing(14)

        title = QLabel("Session")
        title.setObjectName("title")

        self.headset_label = QLabel("● Demo Mode — connect headset on Home for real data")
        self.headset_label.setStyleSheet("color:#facc15; font-size:12px; font-weight:bold;")

        subtitle = QLabel("Click a protocol to enter the session:")
        subtitle.setStyleSheet("font-size:13px; color:#94a3b8;")

        # Card grid
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border:none;")
        grid_widget = QWidget()
        grid = QGridLayout(grid_widget)
        grid.setSpacing(12)
        grid.setContentsMargins(4, 4, 4, 4)

        row = col = 0
        for name, icon, duration, cue in PROTOCOLS:
            card = ProtocolCard(name, icon, duration,
                                lambda n=name, d=duration, c=cue: self._open_runner(n, d, c))
            grid.addWidget(card, row, col)
            col += 1
            if col >= 5:
                col = 0
                row += 1
        scroll.setWidget(grid_widget)

        # Recent sessions
        hist_label = QLabel("Recent Sessions")
        hist_label.setStyleSheet("font-size:13px; font-weight:bold; color:#94a3b8;")

        from PyQt6.QtWidgets import QListWidget
        self.history_list = QListWidget()
        self.history_list.setMaximumHeight(100)
        self.history_list.itemDoubleClicked.connect(self._on_history_item_clicked)

        lay.addWidget(title)
        lay.addWidget(self.headset_label)
        lay.addWidget(subtitle)
        lay.addWidget(scroll)
        lay.addWidget(hist_label)
        lay.addWidget(self.history_list)
        return w

    def _open_runner(self, name, duration, cue):
        self.runner.load_protocol(name, duration, cue)
        self.stack.setCurrentIndex(1)

    def _show_cards(self):
        self.stack.setCurrentIndex(0)
        self._load_history()
        if self.on_session_saved_callback:
            self.on_session_saved_callback()

    def refresh(self):
        live = self.engine.is_connected() and self.engine.mode == "live"
        if live:
            self.headset_label.setText("✓ Headset connected — live recording active")
            self.headset_label.setStyleSheet("color:#34d399; font-size:12px; font-weight:bold;")
        else:
            self.headset_label.setText("● Demo Mode — connect headset on Home for real data")
            self.headset_label.setStyleSheet("color:#facc15; font-size:12px; font-weight:bold;")

    def _load_history(self):
        self.history_list.clear()
        from PyQt6.QtWidgets import QListWidgetItem
        sessions = get_user_sessions(self.username)
        for row in sessions[:8]:
            sid, protocol, date, notes, report_path, iapf, raw_csv_path, duration_secs, params_json = row
            item = QListWidgetItem(f"{date}  —  {protocol}   (double-click to download)")
            item.setData(Qt.ItemDataRole.UserRole, row)
            self.history_list.addItem(item)

    def _on_history_item_clicked(self, item):
        row = item.data(Qt.ItemDataRole.UserRole)
        if not row:
            return
        sid, protocol, date, notes, report_path, iapf, raw_csv_path, duration_secs, params_json = row
        self._show_download_dialog(protocol, date, iapf, raw_csv_path, params_json)

    def _show_download_dialog(self, protocol, date, iapf, raw_csv_path, params_json):
        from PyQt6.QtWidgets import (
            QDialog, QVBoxLayout, QPushButton,
            QLabel, QFileDialog, QMessageBox
        )
        import os, shutil, json

        dlg = QDialog(self)
        dlg.setWindowTitle(f"{protocol} — {date}")
        dlg.setMinimumWidth(340)
        lay = QVBoxLayout(dlg)
        lay.setSpacing(10)

        info = QLabel(
            f"<b>Protocol:</b> {protocol}<br>"
            f"<b>Date:</b> {date}<br>"
            f"<b>Calibration IAPF:</b> {f'{iapf} Hz' if iapf else 'Not recorded'}"
        )
        info.setStyleSheet("color:#e2e8f0; font-size:12px;")
        lay.addWidget(info)

        def download_csv():
            if not raw_csv_path or not os.path.exists(raw_csv_path):
                QMessageBox.information(dlg, "Not Available",
                                        "Raw CSV not found for this session.")
                return
            dest, _ = QFileDialog.getSaveFileName(
                dlg, "Save Raw EEG CSV",
                os.path.basename(raw_csv_path), "CSV Files (*.csv)")
            if dest:
                shutil.copy(raw_csv_path, dest)
                QMessageBox.information(dlg, "Saved", f"CSV saved to:\n{dest}")

        def download_edf():
            if not raw_csv_path:
                QMessageBox.information(dlg, "Not Available",
                                        "No recording found for this session.")
                return
            edf_path = raw_csv_path.replace("_raw.csv", "_raw.edf")
            if not os.path.exists(edf_path):
                QMessageBox.information(dlg, "Not Available",
                                        "EDF file not found.\n"
                                        "(EDF is saved alongside CSV during recording)")
                return
            dest, _ = QFileDialog.getSaveFileName(
                dlg, "Save Raw EEG EDF",
                os.path.basename(edf_path), "EDF Files (*.edf)")
            if dest:
                shutil.copy(edf_path, dest)
                QMessageBox.information(dlg, "Saved", f"EDF saved to:\n{dest}")

        def download_report():
            save_path, _ = QFileDialog.getSaveFileName(
                dlg, "Save Session Report",
                f"Report_{protocol.replace(' ', '_')}_{date.replace(':', '-').replace(' ', '_')}.pdf",
                "PDF Files (*.pdf)")
            if not save_path:
                return
            try:
                import json as _json
                from eeg.report_generator import generate_report
                from ui.pages.session_runner import _readings_from_full_parameters
                from eeg.readings import get_current_readings
                from database.database import get_user_baseline_iapf

                try:
                    full_parameters = _json.loads(params_json) if params_json else None
                except Exception:
                    full_parameters = None

                readings = _readings_from_full_parameters(full_parameters)
                if readings is None:
                    readings = get_current_readings(self.engine)

                baseline_iapf = get_user_baseline_iapf(self.username)

                generate_report(
                    save_path=save_path,
                    username=self.username,
                    full_name="",
                    age=None,
                    gender="",
                    protocol=protocol,
                    date=date,
                    elapsed_secs=0,
                    readings=readings,
                    calibration_done=bool(iapf),
                    baseline_iapf=baseline_iapf,
                    full_parameters=full_parameters,
                )
                QMessageBox.information(dlg, "Saved", f"Report saved to:\n{save_path}")
            except Exception as e:
                QMessageBox.critical(dlg, "Error", str(e))

        btn_report = QPushButton("📄 Download Session Report (PDF)")
        btn_csv    = QPushButton("⬇ Download Raw EEG — CSV")
        btn_edf    = QPushButton("⬇ Download Raw EEG — EDF")

        btn_report.clicked.connect(download_report)
        btn_csv.clicked.connect(download_csv)
        btn_edf.clicked.connect(download_edf)

        lay.addWidget(btn_report)
        lay.addWidget(btn_csv)
        lay.addWidget(btn_edf)
        dlg.exec()