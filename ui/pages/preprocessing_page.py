# ui/pages/preprocessing_page.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QLineEdit
)
import pyqtgraph as pg

from eeg.engine import EEGEngine


class PreprocessingPage(QWidget):
    def __init__(self, engine: EEGEngine):
        super().__init__()
        self.engine = engine
        self.current_view = "raw"
        self._build()

    def _build(self):
        lay = QVBoxLayout(self)
        lay.setSpacing(14)

        title = QLabel("Preprocessing")
        title.setObjectName("title")
        subtitle = QLabel("Bandpass filter, notch filter — toggle Raw vs Clean to see the effect")
        subtitle.setObjectName("subtitle")

        settings_row = QHBoxLayout()
        self.low_input = QLineEdit("1")
        self.low_input.setFixedWidth(60)
        self.high_input = QLineEdit("45")
        self.high_input.setFixedWidth(60)
        self.notch_combo = QComboBox()
        self.notch_combo.addItems(["50 Hz", "60 Hz", "None"])

        settings_row.addWidget(QLabel("Bandpass low (Hz):"))
        settings_row.addWidget(self.low_input)
        settings_row.addWidget(QLabel("high (Hz):"))
        settings_row.addWidget(self.high_input)
        settings_row.addWidget(QLabel("Notch:"))
        settings_row.addWidget(self.notch_combo)
        settings_row.addStretch()

        toggle_row = QHBoxLayout()
        self.raw_btn = QPushButton("Raw")
        self.clean_btn = QPushButton("Clean")
        self.raw_btn.clicked.connect(lambda: self.show_view("raw"))
        self.clean_btn.clicked.connect(lambda: self.show_view("clean"))
        toggle_row.addWidget(self.raw_btn)
        toggle_row.addWidget(self.clean_btn)
        toggle_row.addStretch()

        self.plot = pg.PlotWidget()
        self.plot.setBackground("#0f172a")
        self.plot.setLabel("bottom", "Samples")
        self.plot.setLabel("left", "Amplitude (μV)")
        self.curve = self.plot.plot(pen=pg.mkPen("#34d399", width=1.5))

        lay.addWidget(title)
        lay.addWidget(subtitle)
        lay.addLayout(settings_row)
        lay.addLayout(toggle_row)
        lay.addWidget(self.plot, stretch=1)

    def show_view(self, view):
        self.current_view = view
        self.refresh()

    def refresh(self):
        if not self.engine.is_connected():
            self.curve.setData([])
            return

        signal = self.engine.get_current_signal(channel_idx=0)
        if signal is None:
            return

        if self.current_view == "clean":
            try:
                from scipy.signal import butter, filtfilt
                low = float(self.low_input.text())
                high = float(self.high_input.text())
                nyq = 0.5 * self.engine.sfreq
                b, a = butter(4, [low / nyq, high / nyq], btype="band")
                clean = filtfilt(b, a, signal)
                self.curve.setData(clean)
            except Exception:
                self.curve.setData(signal)
        else:
            self.curve.setData(signal)