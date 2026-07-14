# ui/pages/settings_page.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QLineEdit, QScrollArea,
    QSpinBox, QFrame
)
from PyQt6.QtCore import Qt

from version import VERSION
from updater import check_for_update


class SectionTitle(QLabel):
    def __init__(self, text):
        super().__init__(text)
        self.setStyleSheet(
            "font-size:14px; font-weight:bold; color:#60a5fa; "
            "margin-top:16px; margin-bottom:4px;"
        )


class SettingsPage(QWidget):
    def __init__(self, engine=None):
        super().__init__()
        self.engine = engine
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setSpacing(0)
        outer.setContentsMargins(0, 0, 0, 0)

        title = QLabel("Settings")
        title.setObjectName("title")
        title.setContentsMargins(0, 0, 0, 8)
        outer.addWidget(title)

        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("border:none;")

        content = QWidget()
        lay = QVBoxLayout(content)
        lay.setSpacing(8)
        lay.setContentsMargins(8, 8, 8, 24)

        # ── Device ──────────────────────────────────────────────
        lay.addWidget(SectionTitle("Device Connection"))

        row = QHBoxLayout()
        row.addWidget(QLabel("EEG Device:"))
        self.device_combo = QComboBox()
        self.device_combo.addItems([
            "Auto-detect (LSL)", "Mitsar (500 Hz)",
            "Brain Products (1000 Hz)", "Generic LSL"
        ])
        self.device_combo.setFixedWidth(220)
        row.addWidget(self.device_combo)
        row.addStretch()
        lay.addLayout(row)

        lsl_row = QHBoxLayout()
        self.lsl_test_btn = QPushButton("🔌 Test LSL Connection")
        self.lsl_test_btn.setFixedWidth(200)
        self.lsl_test_btn.clicked.connect(self.test_lsl)
        self.lsl_status = QLabel("Not tested.")
        self.lsl_status.setStyleSheet("color:#94a3b8; font-size:12px;")
        lsl_row.addWidget(self.lsl_test_btn)
        lsl_row.addWidget(self.lsl_status)
        lsl_row.addStretch()
        lay.addLayout(lsl_row)

        # ── Channels ────────────────────────────────────────────
        lay.addWidget(SectionTitle("Channel Configuration"))

        ch_row = QHBoxLayout()
        ch_row.addWidget(QLabel("Default Channel Count:"))
        self.ch_combo = QComboBox()
        self.ch_combo.addItems(["19 Channels", "32 Channels"])
        self.ch_combo.setFixedWidth(140)
        ch_row.addWidget(self.ch_combo)
        ch_row.addStretch()
        lay.addLayout(ch_row)

        montage_row = QHBoxLayout()
        montage_row.addWidget(QLabel("Channel Montage:"))
        self.montage_combo = QComboBox()
        self.montage_combo.addItems(["Standard 10-20", "10-10", "Custom"])
        self.montage_combo.setFixedWidth(160)
        montage_row.addWidget(self.montage_combo)
        montage_row.addStretch()
        lay.addLayout(montage_row)

        # ── Preprocessing ────────────────────────────────────────
        lay.addWidget(SectionTitle("Preprocessing Defaults"))

        bp_row = QHBoxLayout()
        bp_row.addWidget(QLabel("Bandpass Low (Hz):"))
        self.bp_low = QLineEdit("1")
        self.bp_low.setFixedWidth(60)
        bp_row.addWidget(self.bp_low)
        bp_row.addWidget(QLabel("  High (Hz):"))
        self.bp_high = QLineEdit("45")
        self.bp_high.setFixedWidth(60)
        bp_row.addWidget(self.bp_high)
        bp_row.addStretch()
        lay.addLayout(bp_row)

        notch_row = QHBoxLayout()
        notch_row.addWidget(QLabel("Notch Filter:"))
        self.notch_combo = QComboBox()
        self.notch_combo.addItems(["50 Hz", "60 Hz", "None"])
        self.notch_combo.setFixedWidth(100)
        notch_row.addWidget(self.notch_combo)
        notch_row.addStretch()
        lay.addLayout(notch_row)

        # ── Calibration ──────────────────────────────────────────
        lay.addWidget(SectionTitle("Calibration"))

        note = QLabel(
            "A 30-second Eyes Open resting baseline is recorded before each session "
            "to establish your personal EEG baseline. Adjust duration here."
        )
        note.setStyleSheet("color:#94a3b8; font-size:12px;")
        note.setWordWrap(True)
        lay.addWidget(note)

        cal_row = QHBoxLayout()
        cal_row.addWidget(QLabel("Calibration Duration (seconds):"))
        self.cal_dur = QSpinBox()
        self.cal_dur.setRange(10, 120)
        self.cal_dur.setValue(30)
        self.cal_dur.setFixedWidth(70)
        cal_row.addWidget(self.cal_dur)
        cal_row.addStretch()
        lay.addLayout(cal_row)

        # ── Report ───────────────────────────────────────────────
        lay.addWidget(SectionTitle("Report Customization"))

        inst_row = QHBoxLayout()
        inst_row.addWidget(QLabel("Institution Name:"))
        self.inst_input = QLineEdit()
        self.inst_input.setPlaceholderText("e.g. IIT Delhi")
        self.inst_input.setFixedWidth(280)
        inst_row.addWidget(self.inst_input)
        inst_row.addStretch()
        lay.addLayout(inst_row)

        doc_row = QHBoxLayout()
        doc_row.addWidget(QLabel("Researcher / Doctor:"))
        self.doc_input = QLineEdit()
        self.doc_input.setPlaceholderText("e.g. Dr. Sharma")
        self.doc_input.setFixedWidth(280)
        doc_row.addWidget(self.doc_input)
        doc_row.addStretch()
        lay.addLayout(doc_row)

        # ── Display ──────────────────────────────────────────────
        lay.addWidget(SectionTitle("Display"))

        disp_info = QLabel("Dark mode is always on. Window is resizable.")
        disp_info.setStyleSheet("color:#94a3b8; font-size:12px;")
        lay.addWidget(disp_info)

        # ── Updates ────────────────────────────────────────────────
        lay.addWidget(SectionTitle("Updates"))

        upd_row = QHBoxLayout()
        self.upd_btn = QPushButton("🔁  Check for Updates")
        self.upd_btn.setFixedWidth(200)
        self.upd_btn.clicked.connect(self.check_updates)
        self.upd_status = QLabel(f"Current version: {VERSION}")
        self.upd_status.setStyleSheet("color:#94a3b8; font-size:12px;")
        upd_row.addWidget(self.upd_btn)
        upd_row.addWidget(self.upd_status)
        upd_row.addStretch()
        lay.addLayout(upd_row)

        # ── Save ─────────────────────────────────────────────────
        lay.addSpacing(20)
        save_btn = QPushButton("💾  Save Settings")
        save_btn.setFixedWidth(160)
        save_btn.clicked.connect(self.save_settings)
        lay.addWidget(save_btn)

        lay.addStretch()
        scroll.setWidget(content)
        outer.addWidget(scroll, stretch=1)

    def check_updates(self):
        from updater import check_for_update as _check
        _check(parent=self, silent=False)

    def test_lsl(self):
        if not self.engine:
            self.lsl_status.setText("Engine not connected.")
            return
        self.lsl_status.setText("Searching...")
        ok, msg = self.engine.lsl.find_stream(timeout=4)
        if ok:
            self.lsl_status.setStyleSheet("color:#34d399; font-size:12px;")
            self.lsl_status.setText(f"✓ {msg}")
        else:
            self.lsl_status.setStyleSheet("color:#f87171; font-size:12px;")
            self.lsl_status.setText(f"❌ {msg}")

    def save_settings(self):
        from PyQt6.QtWidgets import QMessageBox
        QMessageBox.information(self, "Saved", "Settings saved for this session.")

    def get_settings(self):
        return {
            "device": self.device_combo.currentText(),
            "channels": 19 if "19" in self.ch_combo.currentText() else 32,
            "montage": self.montage_combo.currentText(),
            "bp_low": float(self.bp_low.text() or 1),
            "bp_high": float(self.bp_high.text() or 45),
            "notch": self.notch_combo.currentText(),
            "cal_duration": self.cal_dur.value(),
            "institution": self.inst_input.text(),
            "researcher": self.doc_input.text(),
        }