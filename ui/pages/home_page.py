# ui/pages/home_page.py
"""
Changes in this version
────────────────────────
1. Demo mode now runs THROUGH the engine (engine.connect_demo) instead of
   being simulated only inside HomePage. This means Parameters page and
   Impedance page also see Demo data now (they check engine.is_connected()).
2. Failed live-connect attempts automatically restart demo mode so the app
   never sits in a fully disconnected state.
3. Status label wording is now mode-aware (Demo / Live / File).
"""

import numpy as np
import pyqtgraph as pg

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QComboBox, QMessageBox, QScrollArea,
    QFileDialog, QGridLayout, QMenu
)

from eeg.engine import EEGEngine
from eeg.file_exporter import export_to_csv, export_to_edf, export_to_set
from eeg.readings import get_current_readings

try:
    from ui.pages.widgets import CognitiveCard, ParamIconSwitcher, PSDGauge, BandCard
except ImportError:
    CognitiveCard = ParamIconSwitcher = PSDGauge = BandCard = None

GAUGE_COLORS = {
    "delta": "#60a5fa", "theta": "#22d3ee", "alpha": "#34d399",
    "beta":  "#facc15", "gamma": "#f87171",
}
GAUGE_MAX = {"delta": 60, "theta": 50, "alpha": 60, "beta": 40, "gamma": 20}

DEFAULT_19 = ["Fp1","Fp2","F7","F3","Fz","F4","F8","T3","C3","Cz",
              "C4","T4","T5","P3","Pz","P4","T6","O1","O2"]
DEFAULT_20 = DEFAULT_19 + ["A2"]
DEFAULT_32 = ["Fp1","Fp2","F7","F3","Fz","F4","F8","FC5","FC1","FC2",
              "FC6","T7","C3","Cz","C4","T8","CP5","CP1","CP2","CP6",
              "P7","P3","Pz","P4","P8","O1","O2","F9","F10","AF3","AF4","POz"]

THRESHOLD_UV          = 80
IMPEDANCE_THRESHOLD   = 10

PERCENT_PARAMS = [
    "Attention Index", "Focus Index", "Concentration Index", "Engagement Index",
    "Stress Index", "Relaxation Index", "Meditation Index", "Fatigue Index",
    "Drowsiness Index", "Vigilance Index", "Workload Index",
]
RATIO_PARAMS = [
    "Theta/Beta Ratio", "Alpha/Beta Ratio", "Alpha/Theta Ratio",
    "Delta/Beta Ratio", "Frontal Asymmetry",
]


def _safe_signal(engine: EEGEngine, ch_idx: int, n_samples: int):
    sig = None
    try:
        sig = engine.get_current_signal(channel_idx=ch_idx, n_samples=n_samples)
    except TypeError:
        try:
            sig = engine.get_current_signal(ch_idx, n_samples)
        except TypeError:
            sig = engine.get_current_signal(channel_idx=ch_idx)

    if sig is None:
        return None
    arr = np.asarray(sig, dtype=float)
    return arr if arr.size > 0 else None


def _demo_channels(n: int) -> list:
    if n == 19:
        return DEFAULT_19
    if n == 20:
        return DEFAULT_20
    return DEFAULT_32


class HomePage(QWidget):
    def __init__(self, engine: EEGEngine):
        super().__init__()
        self.engine                 = engine
        self.selected_channels      = 19
        self.selected_electrode_idx = 0
        self.mode_choice            = "Demo"
        self.raw_curves: list       = []
        self.raw_labels: list       = []
        self.built_for_channels     = None
        self._build()
        self._rebuild_raw_rows(DEFAULT_19)
        self._refresh_electrode_dropdown(DEFAULT_19)

        # Start the app in real Demo mode via the engine so every page
        # (Home, Parameters, Impedance) sees consistent simulated data.
        self.engine.connect_demo(n_channels=self.selected_channels, sfreq=250)
        self._refresh_electrode_dropdown(self.engine.channels)

    # ── UI construction ───────────────────────────────────────────────────

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setSpacing(8)
        outer.setContentsMargins(10, 10, 10, 10)

        top_row = QHBoxLayout()
        top_row.addWidget(QLabel("Mode:"))
        self.mode_combo = QComboBox()
        self.mode_combo.addItems(["Demo", "Live"])
        self.mode_combo.currentTextChanged.connect(self._on_mode_change)
        self.mode_combo.setFixedWidth(100)
        top_row.addWidget(self.mode_combo)

        top_row.addSpacing(10)
        top_row.addWidget(QLabel("Channels:"))
        self.ch_combo = QComboBox()
        self.ch_combo.addItems(["19 Channels", "20 Channels", "32 Channels"])
        self.ch_combo.currentTextChanged.connect(self._on_channel_change)
        self.ch_combo.setFixedWidth(140)
        top_row.addWidget(self.ch_combo)

        top_row.addSpacing(10)
        top_row.addWidget(QLabel("Electrode:"))
        self.electrode_combo = QComboBox()
        self.electrode_combo.currentIndexChanged.connect(self._on_electrode_change)
        self.electrode_combo.setFixedWidth(90)
        top_row.addWidget(self.electrode_combo)

        self.connect_btn = QPushButton("🔌 Connect via LSL")
        self.connect_btn.clicked.connect(self.connect_lsl)
        top_row.addSpacing(10)
        top_row.addWidget(self.connect_btn)
        top_row.addStretch()
        outer.addLayout(top_row)

        status_row = QHBoxLayout()
        self.status_label     = QLabel("● Demo Mode")
        self.status_label.setStyleSheet("color:#facc15; font-weight:bold;")
        self.impedance_label  = QLabel("Impedance: Normal")
        self.impedance_label.setStyleSheet("color:#34d399; font-weight:bold;")
        self.ch_count_label   = QLabel("Channels: 19")
        self.ch_count_label.setStyleSheet("color:#94a3b8;")
        self.sr_label         = QLabel("SR: 250 Hz")
        self.sr_label.setStyleSheet("color:#94a3b8;")
        self.debug_label      = QLabel("")
        self.debug_label.setStyleSheet("color:#475569; font-size:10px;")
        status_row.addWidget(self.status_label)
        status_row.addStretch()
        status_row.addWidget(self.debug_label)
        status_row.addSpacing(10)
        status_row.addWidget(self.impedance_label)
        status_row.addSpacing(16)
        status_row.addWidget(self.ch_count_label)
        status_row.addSpacing(10)
        status_row.addWidget(self.sr_label)
        outer.addLayout(status_row)

        psd_label = QLabel("Mean PSD (averaged across all electrodes)")
        psd_label.setStyleSheet("font-size:12px; color:#94a3b8; font-weight:bold;")
        outer.addWidget(psd_label)

        self.plot = pg.PlotWidget()
        self.plot.setBackground("#0f172a")
        self.plot.setLabel("left",   "Power (μV²/Hz)", color="#94a3b8")
        self.plot.setLabel("bottom", "Frequency (Hz)",  color="#94a3b8")
        self.plot.setMinimumHeight(120)
        self.plot.setMaximumHeight(150)
        self.plot.showGrid(x=True, y=True, alpha=0.15)
        self.curve = self.plot.plot(pen=pg.mkPen("#facc15", width=2))
        outer.addWidget(self.plot)

        if ParamIconSwitcher:
            self.switcher = ParamIconSwitcher()
            self.switcher.add_pages(
                self._build_band_page(),
                self._build_cognitive_page(),
                self._build_raw_page(),
            )
            outer.addWidget(self.switcher, stretch=1)
        else:
            outer.addWidget(self._build_raw_page(), stretch=1)

    def _build_band_page(self):
        w   = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 8, 8, 8)
        title = QLabel("Band Power — PSD peak (μV²/Hz)")
        title.setStyleSheet("font-size:14px; font-weight:bold; color:#60a5fa;")
        lay.addWidget(title)
        row = QHBoxLayout()
        row.setSpacing(20)
        self.gauges = {}
        for b in ["delta", "theta", "alpha", "beta", "gamma"]:
            if PSDGauge:
                g = PSDGauge(b.upper(), GAUGE_COLORS[b], max_value=GAUGE_MAX[b])
                g.setFixedSize(100, 120)
                self.gauges[b] = g
                row.addWidget(g)
        row.addStretch()
        lay.addLayout(row)
        lay.addStretch()
        return w

    def _build_cognitive_page(self):
        scroll    = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setStyleSheet("QScrollArea{border:none;}")
        container = QWidget()
        lay       = QVBoxLayout(container)
        lay.setContentsMargins(8, 8, 8, 8)
        lay.setSpacing(8)

        title1 = QLabel("Cognitive Parameters")
        title1.setStyleSheet("font-size:14px; font-weight:bold; color:#34d399;")
        lay.addWidget(title1)

        cog_grid_w = QWidget()
        grid       = QGridLayout(cog_grid_w)
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(8)
        self.cog_gauges = {}
        r = c = 0
        for name in PERCENT_PARAMS:
            if BandCard:
                bar = BandCard(name)
                self.cog_gauges[name] = bar
                grid.addWidget(bar, r, c)
            c += 1
            if c >= 2:
                c = 0
                r += 1
        lay.addWidget(cog_grid_w)

        title2 = QLabel("Ratios")
        title2.setStyleSheet(
            "font-size:13px; font-weight:bold; color:#facc15; margin-top:10px;")
        lay.addWidget(title2)

        ratio_grid_w = QWidget()
        rgrid        = QGridLayout(ratio_grid_w)
        rgrid.setHorizontalSpacing(10)
        rgrid.setVerticalSpacing(8)
        self.cog_numeric = {}
        r2 = c2 = 0
        for name in RATIO_PARAMS:
            if CognitiveCard:
                card = CognitiveCard(name)
                card.setFixedWidth(165)
                self.cog_numeric[name] = card
                rgrid.addWidget(card, r2, c2)
            c2 += 1
            if c2 >= 3:
                c2 = 0
                r2 += 1
        lay.addWidget(ratio_grid_w)
        lay.addStretch()
        scroll.setWidget(container)
        return scroll

    def _build_raw_page(self):
        w   = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(8, 8, 8, 8)

        top = QHBoxLayout()
        title = QLabel("Raw Data — Electrode wise")
        title.setStyleSheet("font-size:14px; font-weight:bold; color:#f87171;")
        self.raw_info_label = QLabel("Demo Mode")
        self.raw_info_label.setStyleSheet("color:#94a3b8; font-size:11px;")
        top.addWidget(title)
        top.addStretch()
        top.addWidget(self.raw_info_label)
        lay.addLayout(top)

        btn_row = QHBoxLayout()
        dl_btn = QPushButton("⬇ Download Raw Data")
        dl_btn.clicked.connect(self.open_download_menu)
        dl_btn.setFixedWidth(180)
        report_btn = QPushButton("📄 Download Parameter Report")
        report_btn.clicked.connect(self._download_report)
        report_btn.setFixedWidth(220)
        btn_row.addWidget(dl_btn)
        btn_row.addWidget(report_btn)
        btn_row.addStretch()
        lay.addLayout(btn_row)

        raw_scroll = QScrollArea()
        raw_scroll.setWidgetResizable(True)
        raw_scroll.setStyleSheet("QScrollArea{border:none;}")
        self.raw_scroll_content = QWidget()
        self.raw_scroll_layout  = QVBoxLayout(self.raw_scroll_content)
        self.raw_scroll_layout.setSpacing(2)
        self.raw_scroll_layout.setContentsMargins(0, 0, 0, 0)
        raw_scroll.setWidget(self.raw_scroll_content)
        lay.addWidget(raw_scroll, stretch=1)
        return w

    # ── channel / electrode helpers ─────────────────────────────────────────

    def _rebuild_raw_rows(self, channels):
        while self.raw_scroll_layout.count():
            item = self.raw_scroll_layout.takeAt(0)
            if item.widget():
                item.widget().deleteLater()
        self.raw_curves = []
        self.raw_labels = []
        for ch_name in channels:
            row_w   = QWidget()
            row_lay = QHBoxLayout(row_w)
            row_lay.setContentsMargins(0, 0, 0, 0)
            row_lay.setSpacing(4)
            label = QLabel(ch_name)
            label.setFixedWidth(44)
            label.setStyleSheet("color:#94a3b8; font-size:10px;")
            pw    = pg.PlotWidget()
            pw.setBackground("#0f172a")
            pw.hideAxis("bottom")
            pw.hideAxis("left")
            pw.setMinimumHeight(34)
            pw.setMaximumHeight(40)
            c = pw.plot(pen=pg.mkPen("#34d399", width=1))
            row_lay.addWidget(label)
            row_lay.addWidget(pw)
            self.raw_scroll_layout.addWidget(row_w)
            self.raw_curves.append(c)
            self.raw_labels.append(label)
        self.built_for_channels = list(channels)

    def _refresh_electrode_dropdown(self, channels):
        self.electrode_combo.blockSignals(True)
        self.electrode_combo.clear()
        self.electrode_combo.addItems(list(channels))
        self.electrode_combo.blockSignals(False)
        self.selected_electrode_idx = 0

    def _on_electrode_change(self, idx):
        if idx >= 0:
            self.selected_electrode_idx = idx

    def _on_mode_change(self, text):
        self.mode_choice = text
        if text == "Demo":
            self.engine.connect_demo(n_channels=self.selected_channels, sfreq=250)
            self._refresh_electrode_dropdown(self.engine.channels)
        elif text == "Live":
            self.connect_lsl()
        self.refresh()

    def _on_channel_change(self, text):
        n = 19 if "19" in text else (20 if "20" in text else 32)
        self.selected_channels = n
        if self.mode_choice == "Demo":
            self.engine.connect_demo(n_channels=n, sfreq=250)
            self._refresh_electrode_dropdown(self.engine.channels)

    # ── LSL connect ─────────────────────────────────────────────────────────

    def connect_lsl(self):
        self.status_label.setText("Searching for LSL stream…")
        self.status_label.setStyleSheet("color:#facc15; font-weight:bold;")
        ok, msg = self.engine.connect_live(timeout=5)

        if not ok:
            self.status_label.setText(f"● {msg}")
            self.status_label.setStyleSheet("color:#f87171; font-weight:bold;")
            self.mode_combo.blockSignals(True)
            self.mode_combo.setCurrentText("Demo")
            self.mode_combo.blockSignals(False)
            self.mode_choice = "Demo"
            # Fall back to demo so the app isn't left fully disconnected
            self.engine.connect_demo(n_channels=self.selected_channels, sfreq=250)
            self._refresh_electrode_dropdown(self.engine.channels)
            return

        self.mode_combo.blockSignals(True)
        self.mode_combo.setCurrentText("Live")
        self.mode_combo.blockSignals(False)
        self.mode_choice = "Live"

        actual = len(self.engine.channels)
        self.selected_channels = actual
        self.ch_combo.blockSignals(True)
        self.ch_combo.setCurrentText(
            "19 Channels" if actual <= 19 else
            "20 Channels" if actual == 20 else
            "32 Channels")
        self.ch_combo.blockSignals(False)

        self._refresh_electrode_dropdown(self.engine.channels)
        self.refresh()

    # ── export helpers ──────────────────────────────────────────────────────

    def open_download_menu(self):
        menu = QMenu(self)
        menu.addAction("CSV", lambda: self.export_raw("csv"))
        menu.addAction("EDF", lambda: self.export_raw("edf"))
        menu.addAction("SET", lambda: self.export_raw("set"))
        btn = self.sender()
        menu.exec(btn.mapToGlobal(btn.rect().bottomLeft()))

    def export_raw(self, fmt):
        if not self.engine.is_connected():
            QMessageBox.warning(self, "No Data",
                                "Connect a headset or upload a file first.")
            return
        data, channels, sfreq = self.engine.get_full_data()
        save_path, _ = QFileDialog.getSaveFileName(
            self, f"Save as .{fmt}", f"eeg_data.{fmt}")
        if not save_path:
            return
        try:
            if fmt == "csv":   export_to_csv(data, channels, save_path)
            elif fmt == "edf": export_to_edf(data, channels, sfreq, save_path)
            elif fmt == "set": export_to_set(data, channels, sfreq, save_path)
            QMessageBox.information(self, "Saved", f"Exported to:\n{save_path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))

    def _download_report(self):
        from datetime import datetime
        save_path, _ = QFileDialog.getSaveFileName(
            self, "Save Report",
            f"EEG_Report_{datetime.now().strftime('%Y%m%d_%H%M')}.pdf",
            "PDF Files (*.pdf)")
        if not save_path:
            return
        try:
            from eeg.report_generator import generate_report
            readings = get_current_readings(self.engine)
            generate_report(
                save_path=save_path, username="User",
                full_name="", age=None, gender="",
                protocol="Real-time snapshot",
                date=datetime.now().strftime("%Y-%m-%d %H:%M"),
                elapsed_secs=0, readings=readings,
                calibration_done=False)
            QMessageBox.information(self, "Saved", f"Report saved:\n{save_path}")
        except Exception as e:
            QMessageBox.critical(self, "Error", str(e))

    # ── MAIN REFRESH (called by timer) ──────────────────────────────────────

    def refresh(self):
        # Safety net — if for any reason engine has no source at all, restart demo
        if not self.engine.is_connected() and self.mode_choice == "Demo":
            self.engine.connect_demo(n_channels=self.selected_channels, sfreq=250)

        readings = get_current_readings(self.engine)
        self._refresh_live(readings)

        for band, val in readings.get("bandpower", {}).items():
            if band in getattr(self, "gauges", {}):
                self.gauges[band].set_value(val)

        for name, val in readings.get("percent_params", {}).items():
            if name in getattr(self, "cog_gauges", {}):
                self.cog_gauges[name].set_value(val)

        is_live = self.engine.mode == "live"
        color = "#34d399" if is_live else "#94a3b8"
        for name, val in readings.get("numeric_params", {}).items():
            if name in getattr(self, "cog_numeric", {}):
                self.cog_numeric[name].set_value(
                    val, readings.get("source", "Demo"), color)

    # ── unified live/demo/file branch ───────────────────────────────────────

    def _refresh_live(self, readings):
        sfreq    = int(getattr(self.engine, "sfreq", 250))
        channels = list(self.engine.channels)
        n_req    = max(256, sfreq * 4)

        mode = self.engine.mode
        if mode == "demo":
            self.status_label.setText("● Demo Mode (simulated data)")
            self.status_label.setStyleSheet("color:#facc15; font-weight:bold;")
        elif mode == "live":
            device = getattr(self.engine, "device_name", None) or "Live headset"
            self.status_label.setText(f"● {device} connected")
            self.status_label.setStyleSheet("color:#34d399; font-weight:bold;")
        elif mode == "file":
            device = getattr(self.engine, "device_name", None) or "File"
            self.status_label.setText(f"● {device} loaded")
            self.status_label.setStyleSheet("color:#34d399; font-weight:bold;")
        else:
            self.status_label.setText("● No data source")
            self.status_label.setStyleSheet("color:#f87171; font-weight:bold;")

        self.ch_count_label.setText(f"Channels: {len(channels)}")
        self.sr_label.setText(f"SR: {sfreq} Hz")

        if self.built_for_channels != channels:
            self._rebuild_raw_rows(channels)
            self._refresh_electrode_dropdown(channels)

        self.raw_info_label.setText(
            f"{mode.title() if mode else '—'} | "
            f"Channels: {len(channels)} | SR: {sfreq} Hz")

        signals = []
        for i in range(len(channels)):
            signals.append(_safe_signal(self.engine, i, n_req))

        first_valid = next((s for s in signals if s is not None), None)
        if first_valid is not None:
            self.debug_label.setText(f"buf: {first_valid.size} smp")
        else:
            self.debug_label.setText("buf: NO DATA ⚠")

        # Impedance heuristic — skip / relabel for Demo mode
        if mode == "demo":
            self.impedance_label.setText("Impedance: — (Demo)")
            self.impedance_label.setStyleSheet("color:#94a3b8; font-weight:bold;")
        else:
            sel_sig = (signals[self.selected_electrode_idx]
                       if self.selected_electrode_idx < len(signals) else None)
            if sel_sig is not None and sel_sig.size > 10:
                if np.std(sel_sig) > IMPEDANCE_THRESHOLD:
                    self.impedance_label.setText("Impedance: High ⚠")
                    self.impedance_label.setStyleSheet("color:#f87171; font-weight:bold;")
                else:
                    self.impedance_label.setText("Impedance: Normal")
                    self.impedance_label.setStyleSheet("color:#34d399; font-weight:bold;")
            else:
                self.impedance_label.setText("Impedance: —")
                self.impedance_label.setStyleSheet("color:#94a3b8; font-weight:bold;")

        try:
            freqs, mean_psd = self.engine.get_mean_psd()
            if freqs is not None and mean_psd is not None:
                self.curve.setData(np.asarray(freqs, float),
                                   np.asarray(mean_psd, float))
        except Exception:
            if first_valid is not None and first_valid.size >= 64:
                from scipy.signal import welch
                f, pxx = welch(first_valid, fs=sfreq, nperseg=min(256, first_valid.size))
                mask = f <= 45
                self.curve.setData(f[mask], pxx[mask])

        for i, curve in enumerate(self.raw_curves):
            sig = signals[i] if i < len(signals) else None

            if sig is None or sig.size == 0:
                curve.setData(np.zeros(100))
                curve.setPen(pg.mkPen("#334155", width=1))
                self.raw_labels[i].setStyleSheet("color:#334155; font-size:10px;")
                continue

            display = sig[-n_req:] if sig.size > n_req else sig

            if np.max(np.abs(display)) > THRESHOLD_UV:
                curve.setPen(pg.mkPen("#f87171", width=1))
                self.raw_labels[i].setStyleSheet(
                    "color:#f87171; font-size:10px; font-weight:bold;")
            else:
                curve.setPen(pg.mkPen("#34d399", width=1))
                self.raw_labels[i].setStyleSheet("color:#94a3b8; font-size:10px;")

            curve.setData(display)