# ui/pages/report_page.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QListWidget, QListWidgetItem, QPushButton, QTextEdit, QFileDialog, QMessageBox
)
from datetime import datetime

from database.database import get_user_sessions


class ReportPage(QWidget):
    def __init__(self, engine, username, full_name="", age=None, gender=""):
        super().__init__()
        self.engine = engine
        self.username = username
        self.full_name = full_name
        self.age = age
        self.gender = gender
        self._build()
        self._load_sessions()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setSpacing(14)

        title = QLabel("Reports")
        title.setObjectName("title")
        subtitle = QLabel("Select a session below to preview and download its report")
        subtitle.setObjectName("subtitle")

        body = QHBoxLayout()

        self.session_list = QListWidget()
        self.session_list.setFixedWidth(260)
        self.session_list.itemClicked.connect(self.preview_report)

        right = QVBoxLayout()
        self.preview_box = QTextEdit()
        self.preview_box.setReadOnly(True)
        self.preview_box.setStyleSheet("background-color:#1e293b; border-radius:8px; padding:14px; font-family: Consolas;")
        self.preview_box.setPlaceholderText("Select a session to preview its report...")

        download_btn = QPushButton("⬇ Download as PDF")
        download_btn.clicked.connect(self.download_pdf)

        right.addWidget(self.preview_box, stretch=1)
        right.addWidget(download_btn)

        body.addWidget(self.session_list)
        body.addLayout(right, stretch=1)

        outer.addWidget(title)
        outer.addWidget(subtitle)
        outer.addLayout(body, stretch=1)

    def _load_sessions(self):
        self.session_list.clear()
        sessions = get_user_sessions(self.username)
        self.sessions_data = sessions
        for sid, protocol, date, notes, report_path, iapf, raw_csv_path, duration_secs, params_json in sessions:
            item = QListWidgetItem(f"{date}  —  {protocol}")
            item.setData(1, sid)
            self.session_list.addItem(item)

    def refresh(self):
        self._load_sessions()

    def preview_report(self, item):
        sid = item.data(1)
        session = next((s for s in self.sessions_data if s[0] == sid), None)
        if not session:
            return

        _, protocol, date, notes, report_path, iapf, raw_csv_path, duration_secs, params_json = session

        text = (
            f"{'='*50}\n"
            f"           EEG SESSION REPORT\n"
            f"{'='*50}\n\n"
            f"Patient Name : {self.full_name or self.username}\n"
            f"Age          : {self.age or '--'}\n"
            f"Gender       : {self.gender or '--'}\n"
            f"Date         : {date}\n"
            f"Protocol     : {protocol}\n\n"
            f"{'-'*50}\n"
            f"SUMMARY\n"
            f"{'-'*50}\n\n"
            f"This is a placeholder summary. Once cognitive index\n"
            f"calculations are connected, this report will include\n"
            f"band powers, ratios, and attention/stress scores\n"
            f"recorded during this session.\n\n"
            f"{'-'*50}\n"
            f"RECOMMENDATIONS\n"
            f"{'-'*50}\n\n"
            f"- Continue protocol as advised.\n"
            f"- Repeat recording if artifacts exceeded threshold.\n"
        )
        self.preview_box.setText(text)
        self._current_text = text

    def download_pdf(self):
        if not hasattr(self, "_current_session"):
            QMessageBox.information(self, "No Report Selected",
                                    "Click a session on the left first.")
            return

        save_path, _ = QFileDialog.getSaveFileName(
            self, "Save Report", "session_report.pdf", "PDF Files (*.pdf)")
        if not save_path:
            return

        try:
            import json
            from eeg.readings import get_current_readings
            from eeg.report_generator import generate_report
            from database.database import get_user_baseline_iapf
            from ui.pages.session_runner import _readings_from_full_parameters

            _, protocol, date, _, _, iapf, raw_csv_path, duration_secs, params_json = self._current_session

            try:
                full_parameters = json.loads(params_json) if params_json else None
            except Exception:
                full_parameters = None

            readings = _readings_from_full_parameters(full_parameters)
            if readings is None:
                readings = get_current_readings(self.engine)

            baseline_iapf = get_user_baseline_iapf(self.username)

            generate_report(
                save_path=save_path,
                username=self.username,
                full_name=self.full_name or self.username,
                age=self.age,
                gender=self.gender or "",
                protocol=protocol,
                date=date,
                elapsed_secs=duration_secs or 0,
                readings=readings,
                calibration_done=bool(iapf),
                baseline_iapf=baseline_iapf,
                full_parameters=full_parameters,
            )
            QMessageBox.information(self, "Saved", f"Report saved to:\n{save_path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))

    def preview_report(self, item):
        sid = item.data(1)
        session = next((s for s in self.sessions_data if s[0] == sid), None)
        if not session:
            return
        self._current_session = session
        _, protocol, date, notes, _, iapf, raw_csv_path, duration_secs, params_json = session

        text = (
            f"{'='*48}\n"
            f"       EEG SESSION REPORT\n"
            f"{'='*48}\n\n"
            f"Patient  : {self.full_name or self.username}\n"
            f"Age      : {self.age or '--'}   Gender: {self.gender or '--'}\n"
            f"Date     : {date}\n"
            f"Protocol : {protocol}\n\n"
            f"{'-'*48}\n"
            f"Click  ⬇ Download as PDF  to get the full\n"
            f"visual report with charts and interpretation.\n"
            f"{'-'*48}\n\n"
            f"The PDF includes:\n"
            f"  • Band Power pie chart and bar chart\n"
            f"  • Cognitive Parameters with color indicators\n"
            f"  • EEG Ratios with normal range reference\n"
            f"  • Plain-language interpretation\n"
        )
        self.preview_box.setText(text)