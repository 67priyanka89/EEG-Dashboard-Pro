# ui/pages/upload_page.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QFileDialog, QMessageBox,
    QScrollArea, QGridLayout, QMenu
)
import numpy as np
import pyqtgraph as pg

from eeg.engine import EEGEngine
from eeg.file_exporter import export_to_csv, export_to_edf, export_to_set
from eeg.readings import get_current_readings
from ui.pages.widgets import CognitiveCard, ParamIconSwitcher, PSDGauge

GAUGE_COLORS = {
    "delta": "#60a5fa", "theta": "#22d3ee", "alpha": "#34d399",
    "beta": "#facc15", "gamma": "#f87171"
}
GAUGE_MAX = {"delta": 60, "theta": 50, "alpha": 60, "beta": 40, "gamma": 20}
THRESHOLD_UV = 80

PERCENT_PARAMS = [
    "Attention Index", "Focus Index", "Concentration Index", "Engagement Index",
    "Stress Index", "Relaxation Index", "Meditation Index", "Fatigue Index",
    "Drowsiness Index", "Vigilance Index", "Workload Index"
]
RATIO_PARAMS = [
    "Theta/Beta Ratio", "Alpha/Beta Ratio", "Alpha/Theta Ratio",
    "Delta/Beta Ratio", "Frontal Asymmetry"
]
COG_COLORS = ["#60a5fa", "#34d399", "#facc15", "#f87171",
              "#a78bfa", "#22d3ee", "#fb923c", "#e879f9",
              "#4ade80", "#38bdf8", "#fbbf24"]


class UploadPage(QWidget):
    def __init__(self, engine: EEGEngine, on_connected_callback):
        super().__init__()
        self.engine = engine
        self.on_connected_callback = on_connected_callback
        self.raw_curves = []
        self.raw_labels = []
        self.built_for_channels = None
        self.selected_electrode_idx = 0
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setSpacing(10)
        outer.setContentsMargins(10, 10, 10, 10)

        top_row = QHBoxLayout()
        upload_btn = QPushButton("📁 Choose File (.set / .edf / .csv)")
        upload_btn.clicked.connect(self.choose_file)
        top_row.addWidget(upload_btn)
        top_row.addSpacing(10)
        top_row.addWidget(QLabel("Electrode:"))
        self.electrode_combo = QComboBox()
        self.electrode_combo.currentIndexChanged.connect(self._on_electrode_change)
        self.electrode_combo.setFixedWidth(90)
        top_row.addWidget(self.electrode_combo)
        top_row.addStretch()
        outer.addLayout(top_row)

        self.info_label = QLabel("No file loaded.")
        self.info_label.setStyleSheet("color:#94a3b8; font-size:12px;")
        self.info_label.setWordWrap(True)
        outer.addWidget(self.info_label)

        psd_label = QLabel("Mean PSD (averaged across all electrodes)")
        psd_label.setStyleSheet("font-size:12px; color:#94a3b8; font-weight:bold;")
        outer.addWidget(psd_label)

        self.plot = pg.PlotWidget()
        self.plot.setBackground("#0f172a")
        self.plot.setLabel("left", "Power (μV²/Hz)", color="#94a3b8")
        self.plot.setLabel("bottom", "Frequency (Hz)", color="#94a3b8")
        self.plot.setMinimumHeight(130)
        self.plot.setMaximumHeight(160)
        self.curve = self.plot.plot(pen=pg.mkPen("#facc15", width=2))
        outer.addWidget(self.plot)

        self.switcher = ParamIconSwitcher()
        self.switcher.add_pages(
            self._build_band_page(),
            self._build_cognitive_page(),
            self._build_raw_page()
        )
        outer.addWidget(self.switcher, stretch=1)

    def _build_band_page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 8, 8, 8)
        title = QLabel("Band Power — PSD peak (μV²/Hz)")
        title.setStyleSheet("font-size:14px; font-weight:bold; color:#60a5fa;")
        lay.addWidget(title)
        row = QHBoxLayout()
        row.setSpacing(20)
        self.gauges = {}
        for b in ["delta", "theta", "alpha", "beta", "gamma"]:
            g = PSDGauge(b.upper(), GAUGE_COLORS[b], max_value=GAUGE_MAX[b])
            g.setFixedSize(100, 120)
            self.gauges[b] = g
            row.addWidget(g)
        row.addStretch()
        lay.addLayout(row)
        lay.addStretch()
        return w

    def _build_cognitive_page(self):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea{border:none;}")
        container = QWidget()
        lay = QVBoxLayout(container)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(12)

        title1 = QLabel("Cognitive Parameters")
        title1.setStyleSheet("font-size:14px; font-weight:bold; color:#34d399;")
        lay.addWidget(title1)

        cog_grid_w = QWidget()
        grid = QGridLayout(cog_grid_w)
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(14)
        self.cog_gauges = {}
        r = c = 0
        for i, name in enumerate(PERCENT_PARAMS):
            g = PSDGauge(name, COG_COLORS[i % len(COG_COLORS)], max_value=100)
            g.setFixedSize(100, 120)
            self.cog_gauges[name] = g
            grid.addWidget(g, r, c)
            c += 1
            if c >= 4:
                c = 0
                r += 1
        lay.addWidget(cog_grid_w)

        title2 = QLabel("Ratios")
        title2.setStyleSheet(
            "font-size:13px; font-weight:bold; color:#facc15; margin-top:10px;")
        lay.addWidget(title2)

        ratio_grid_w = QWidget()
        rgrid = QGridLayout(ratio_grid_w)
        rgrid.setHorizontalSpacing(14)
        rgrid.setVerticalSpacing(10)
        self.cog_numeric = {}
        r2 = c2 = 0
        for name in RATIO_PARAMS:
            card = CognitiveCard(name)
            card.setFixedWidth(160)
            self.cog_numeric[name] = card
            rgrid.addWidget(card, r2, c2)
            c2 += 1
            if c2 >= 4:
                c2 = 0
                r2 += 1
        lay.addWidget(ratio_grid_w)
        lay.addStretch()
        scroll.setWidget(container)
        return scroll

    def _build_raw_page(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 8, 8, 8)

        top = QHBoxLayout()
        title = QLabel("Raw Data — Electrode wise")
        title.setStyleSheet("font-size:14px; font-weight:bold; color:#f87171;")
        self.raw_info_label = QLabel("No file loaded.")
        self.raw_info_label.setStyleSheet("color:#94a3b8; font-size:11px;")
        top.addWidget(title)
        top.addStretch()
        top.addWidget(self.raw_info_label)
        lay.addLayout(top)

        btn_row = QHBoxLayout()
        download_btn = QPushButton("⬇ Download Raw Data")
        download_btn.clicked.connect(self.open_download_menu)
        report_btn = QPushButton("📄 Download Parameter Report")
        report_btn.clicked.connect(self._download_report)
        report_btn.setFixedWidth(220)
        btn_row.addWidget(download_btn)
        btn_row.addWidget(report_btn)
        btn_row.addStretch()
        lay.addLayout(btn_row)

        raw_scroll = QScrollArea()
        raw_scroll.setWidgetResizable(True)
        raw_scroll.setStyleSheet("QScrollArea{border:none;}")
        self.raw_scroll_content = QWidget()
        self.raw_scroll_layout = QVBoxLayout(self.raw_scroll_content)
        self.raw_scroll_layout.setSpacing(2)
        self.raw_scroll_layout.setContentsMargins(0, 0, 0, 0)
        raw_scroll.setWidget(self.raw_scroll_content)
        lay.addWidget(raw_scroll, stretch=1)
        return w

    def open_download_menu(self):
        menu = QMenu(self)
        menu.addAction("CSV", lambda: self.export_raw("csv"))
        menu.addAction("EDF", lambda: self.export_raw("edf"))
        menu.addAction("SET", lambda: self.export_raw("set"))
        btn = self.sender()
        menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))

    def _download_report(self):
        if not self.engine.is_connected() or self.engine.mode != "file":
            QMessageBox.warning(self, "No File", "Upload a file first.")
            return
        from datetime import datetime
        save_path, _ = QFileDialog.getSaveFileName(
            self, "Save Report",
            f"EEG_Upload_Report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf",
            "PDF Files (*.pdf)"
        )
        if not save_path:
            return
        try:
            from eeg.readings import get_current_readings
            from eeg.report_generator import generate_report
            readings = get_current_readings(self.engine)
            generate_report(
                save_path=save_path,
                username="User",
                full_name="",
                age=None,
                gender="",
                protocol="Uploaded File Analysis",
                date=datetime.now().strftime("%Y-%m-%d %H:%M"),
                elapsed_secs=0,
                readings=readings,
                calibration_done=False,
            )
            QMessageBox.information(self, "Saved", f"Report saved:\n{save_path}")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    def _rebuild_raw_rows(self, channels):
        while self.raw_scroll_layout.count():
            item = self.raw_scroll_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.raw_curves = []
        self.raw_labels = []
        for ch_name in channels:
            row_w = QWidget()
            row_lay = QHBoxLayout(row_w)
            row_lay.setContentsMargins(0, 0, 0, 0)
            row_lay.setSpacing(4)
            label = QLabel(ch_name)
            label.setFixedWidth(44)
            label.setStyleSheet("color:#94a3b8; font-size:10px;")
            plot = pg.PlotWidget()
            plot.setBackground("#0f172a")
            plot.hideAxis("bottom")
            plot.hideAxis("left")
            plot.setMinimumHeight(34)
            plot.setMaximumHeight(40)
            curve = plot.plot(pen=pg.mkPen("#34d399", width=1))
            row_lay.addWidget(label)
            row_lay.addWidget(plot)
            self.raw_scroll_layout.addWidget(row_w)
            self.raw_curves.append(curve)
            self.raw_labels.append(label)
        self.built_for_channels = list(channels)

    def _refresh_electrode_dropdown(self, channels):
        self.electrode_combo.blockSignals(True)
        self.electrode_combo.clear()
        self.electrode_combo.addItems(channels)
        self.electrode_combo.blockSignals(False)
        self.selected_electrode_idx = 0

    def _on_electrode_change(self, idx):
        if idx >= 0:
            self.selected_electrode_idx = idx

    def export_raw(self, fmt):
        if not self.engine.is_connected() or self.engine.mode != "file":
            QMessageBox.warning(self, "No File Data", "Upload a file first.")
            return
        data, channels, sfreq = self.engine.get_full_data()
        save_path, _ = QFileDialog.getSaveFileName(
            self, f"Save as .{fmt}", f"uploaded_eeg.{fmt}")
        if not save_path:
            return
        try:
            if fmt == "csv":
                export_to_csv(data, channels, save_path)
            elif fmt == "edf":
                export_to_edf(data, channels, sfreq, save_path)
            elif fmt == "set":
                export_to_set(data, channels, sfreq, save_path)
            QMessageBox.information(self, "Saved", f"Exported to:\n{save_path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))

    def choose_file(self):
        filepath, _ = QFileDialog.getOpenFileName(
            self, "Select EEG File", "",
            "EEG Files (*.set *.edf *.csv);;All Files (*)")
        if not filepath:
            return
        try:
            data, channels, sfreq = self.engine.load_file(filepath)
            duration = data.shape[1] / sfreq
            self.info_label.setText(
                f"✓  {filepath.split('/')[-1].split(chr(92))[-1]}  |  "
                f"Channels: {len(channels)}  |  SR: {sfreq} Hz  |  "
                f"Duration: {round(duration, 2)}s")
            self._refresh_electrode_dropdown(channels)
            self.refresh()
            self.on_connected_callback()
        except Exception as e:
            self.info_label.setText(f"❌ Error: {str(e)}")

    def refresh(self):
        if not self.engine.is_connected() or self.engine.mode != "file":
            return

        readings = get_current_readings(self.engine)

        freqs, mean_psd = self.engine.get_mean_psd()
        if freqs is not None:
            self.curve.setData(freqs, mean_psd)

        for band, val in readings["bandpower"].items():
            if band in self.gauges:
                self.gauges[band].set_value(val)
        for name, val in readings["percent_params"].items():
            if name in self.cog_gauges:
                self.cog_gauges[name].set_value(val)
        for name, val in readings["numeric_params"].items():
            if name in self.cog_numeric:
                self.cog_numeric[name].set_value(val, "File", "#60a5fa")

        channels = self.engine.channels
        if self.built_for_channels != list(channels):
            self._rebuild_raw_rows(channels)
        self.raw_info_label.setText(
            f"Channels: {len(channels)} | SR: {self.engine.sfreq} Hz")
        for i, curve in enumerate(self.raw_curves):
            sig = self.engine.get_current_signal(channel_idx=i)
            if sig is not None:
                curve.setData(sig)
                if np.max(np.abs(sig)) > THRESHOLD_UV:
                    curve.setPen(pg.mkPen("#f87171", width=1))
                    self.raw_labels[i].setStyleSheet(
                        "color:#f87171; font-size:10px; font-weight:bold;")
                else:
                    curve.setPen(pg.mkPen("#34d399", width=1))
                    self.raw_labels[i].setStyleSheet(
                        "color:#94a3b8; font-size:10px;")