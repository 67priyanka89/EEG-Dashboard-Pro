# ui/pages/parameters_page.py

from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel, QPushButton,
    QScrollArea, QGridLayout, QTabWidget, QFileDialog, QMessageBox
)
from datetime import datetime

from eeg.engine import EEGEngine
from ui.pages.widgets import MiniGauge

CATEGORY_UNITS = {
    "band_power": "μV²",
    "spectral": "",
    "cognitive": "%",
    "ratios": "",
    "alpha_metrics": "",
    "microstate": "",
    "signal_quality": "",
}

CATEGORY_MAX = {
    "band_power": 60, "spectral": 50, "cognitive": 100,
    "ratios": 5, "alpha_metrics": 60, "microstate": 100, "signal_quality": 100,
}

CATEGORY_COLORS = {
    "band_power": "#60a5fa", "spectral": "#22d3ee", "cognitive": "#34d399",
    "ratios": "#facc15", "alpha_metrics": "#a78bfa", "microstate": "#f87171",
    "signal_quality": "#fb923c",
}

CATEGORY_TITLES = {
    "band_power": "Band Power",
    "spectral": "Spectral",
    "cognitive": "Cognitive",
    "ratios": "Ratios",
    "alpha_metrics": "Alpha Metrics",
    "microstate": "Microstate",
    "signal_quality": "Signal Quality",
}


class ParametersPage(QWidget):
    def __init__(self, engine: EEGEngine, username="", full_name="", age=None, gender=""):
        super().__init__()
        self.engine = engine
        self.username = username
        self.full_name = full_name
        self.age = age
        self.gender = gender
        self.gauges = {}
        self.latest_values = {}
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setSpacing(12)

        top = QHBoxLayout()
        title = QLabel("All Parameters")
        title.setObjectName("title")
        self.status_label = QLabel("● No data source connected")
        self.status_label.setStyleSheet("color: #f87171; font-weight: bold; font-size: 12px;")
        download_btn = QPushButton("⬇ Download Full Report (PDF)")
        download_btn.clicked.connect(self.download_report)
        top.addWidget(title)
        top.addStretch()
        top.addWidget(self.status_label)
        top.addWidget(download_btn)
        outer.addLayout(top)

        self.tabs = QTabWidget()
        self.tabs.setStyleSheet("""
            QTabBar::tab { background:#1e293b; color:#94a3b8; padding:8px 16px; border-radius:6px; margin:2px; }
            QTabBar::tab:selected { background:#2563eb; color:white; }
            QTabWidget::pane { border: none; }
        """)

        for category, title_text in CATEGORY_TITLES.items():
            self.tabs.addTab(self._build_category_tab(category), title_text)

        outer.addWidget(self.tabs, stretch=1)

    def _build_category_tab(self, category):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        grid = QGridLayout(content)
        grid.setSpacing(14)

        color = CATEGORY_COLORS[category]
        unit = CATEGORY_UNITS[category]
        max_val = CATEGORY_MAX[category]

        self.gauges[category] = {}
        row = col = 0
        for name in self._param_names(category):
            g = MiniGauge(name, color, max_value=max_val, unit=unit)
            self.gauges[category][name] = g
            grid.addWidget(g, row, col)
            col += 1
            if col >= 5:
                col = 0
                row += 1

        scroll.setWidget(content)
        return scroll

    def _param_names(self, category):
        names = {
            "band_power": ["Delta Power", "Theta Power", "Alpha Power", "Beta Power", "Gamma Power"],
            "spectral": ["Absolute Power", "Relative Power", "PSD Peak", "Mean PSD", "IAPF", "PAF",
                         "Lower Alpha Power", "Upper Alpha Power", "Alpha Bandwidth", "Mu Rhythm",
                         "Alpha Stability", "Alpha Frequency Shift"],
            "cognitive": ["Fatigue Index", "Engagement Index", "Concentration Index",
                          "Attention Index", "Relaxation Index", "Mental Workload Index"],
            "ratios": ["Alpha/Beta Ratio", "Theta/Beta Ratio", "Beta/Alpha Ratio", "Alpha-Beta Difference"],
            "alpha_metrics": ["Alpha Magnitude", "Alpha Variability", "Alpha Activation"],
            "microstate": ["Microstate A", "Microstate B", "Microstate C", "Microstate D",
                           "Mean Duration", "Occurrence", "Coverage", "GEV", "Transition Probability"],
            "signal_quality": ["Electrode Impedance", "Signal Quality Index", "SNR", "Artifact Detection"],
        }
        return names[category]

    # ── LIVE REFRESH ─────────────────────────────────────────────────────────

    def refresh(self):
        if not self.engine.is_connected():
            self.status_label.setText("● No data source connected")
            self.status_label.setStyleSheet("color: #f87171; font-weight: bold; font-size: 12px;")
            return

        data = self.engine.compute_all_parameters(channel_idx=0)
        if not data:
            # Connected but signal not valid yet (flat / electrode not making contact)
            mode_text = "Live headset" if self.engine.mode == "live" else "File loaded"
            device = getattr(self.engine, "device_name", "") or ""
            label = f"● {mode_text}"
            if device:
                label += f" ({device})"
            label += " — waiting for valid signal..."
            self.status_label.setText(label)
            self.status_label.setStyleSheet("color: #facc15; font-weight: bold; font-size: 12px;")
            return

        self.latest_values = data
        mode_text = "Live headset" if self.engine.mode == "live" else "File loaded"
        device = getattr(self.engine, "device_name", "") or ""
        label = f"● {mode_text}"
        if device:
            label += f" ({device})"
        self.status_label.setText(label)
        self.status_label.setStyleSheet("color: #34d399; font-weight: bold; font-size: 12px;")

        for category, values in data.items():
            for name, val in values.items():
                if category in self.gauges and name in self.gauges[category]:
                    self.gauges[category][name].set_value(val)

    # ── VISUAL PDF REPORT (brain diagram, color bars, plain-language) ────────

    def download_report(self):
        if not self.engine.is_connected():
            QMessageBox.information(self, "No Data", "Connect a headset or upload a file first.")
            return
        if not self.latest_values:
            QMessageBox.information(
                self, "No Data",
                "No valid signal yet. Make sure electrodes are making good contact."
            )
            return

        save_path, _ = QFileDialog.getSaveFileName(
            self, "Save Report",
            f"EEG_Parameters_Report_{datetime.now().strftime('%Y-%m-%d_%H-%M')}.pdf",
            "PDF Files (*.pdf)"
        )
        if not save_path:
            return

        try:
            from eeg.readings import get_current_readings
            from eeg.report_generator import generate_report

            readings = get_current_readings(self.engine)

            generate_report(
                save_path         = save_path,
                username           = self.username,
                full_name          = self.full_name or self.username,
                age                = self.age,
                gender             = self.gender,
                protocol           = "Live Parameters Monitoring",
                date               = datetime.now().strftime("%Y-%m-%d %H:%M"),
                elapsed_secs       = 0,
                readings           = readings,
                calibration_done   = True,
            )
            QMessageBox.information(self, "Report Saved", f"Report saved to:\n{save_path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))
    def download_report(self):
        if not self.engine.is_connected():
            QMessageBox.information(self, "No Data",
                                    "Connect a headset or upload a file first.")
            return
        if not self.latest_values:
            QMessageBox.information(self, "No Data",
                                    "No valid signal yet. Make sure electrodes are making contact.")
            return

        save_path, _ = QFileDialog.getSaveFileName(
            self, "Save Full Parameter Report",
            f"EEG_Full_Parameters_{datetime.now().strftime('%Y-%m-%d_%H-%M')}.pdf",
            "PDF Files (*.pdf)"
        )
        if not save_path:
            return

        try:
            self._generate_full_parameter_report(save_path)
            QMessageBox.information(self, "Report Saved", f"Report saved to:\n{save_path}")
        except Exception as e:
            QMessageBox.critical(self, "Export Error", str(e))

    def _generate_full_parameter_report(self, save_path):
        import os, tempfile
        from reportlab.pdfgen import canvas as rl_canvas
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.colors import HexColor, black, white
        from reportlab.lib.utils import ImageReader

        try:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            import matplotlib.patches as mpatches
            MATPLOTLIB = True
        except ImportError:
            MATPLOTLIB = False

        c = rl_canvas.Canvas(save_path, pagesize=A4)
        W, H = A4
        tmp_files = []

        # ── Colors ──────────────────────────────────────────────
        DARK_BG   = HexColor("#0f172a")
        CARD_BG   = HexColor("#1e293b")
        BORDER    = HexColor("#334155")
        TEXT_MAIN = HexColor("#e2e8f0")
        TEXT_SUB  = HexColor("#94a3b8")
        ACCENT    = HexColor("#2563eb")
        GREEN     = HexColor("#34d399")
        YELLOW    = HexColor("#facc15")
        RED       = HexColor("#f87171")

        CAT_COLORS = {
            "band_power":    "#60a5fa",
            "spectral":      "#22d3ee",
            "cognitive":     "#34d399",
            "ratios":        "#facc15",
            "alpha_metrics": "#a78bfa",
            "microstate":    "#f87171",
            "signal_quality":"#fb923c",
        }

        # Parameter formulas / descriptions for non-tech readers
        PARAM_DESC = {
            "Delta Power":      "Deep sleep & recovery waves (0.5–4 Hz)",
            "Theta Power":      "Drowsiness & creativity waves (4–8 Hz)",
            "Alpha Power":      "Relaxed, calm state (8–13 Hz)",
            "Beta Power":       "Active thinking & focus (13–30 Hz)",
            "Gamma Power":      "High cognition & binding (30–45 Hz)",
            "IAPF":             "Individual Alpha Peak Frequency — your personal alpha speed",
            "PAF":              "Peak Alpha Frequency — strongest alpha point",
            "Alpha Stability":  "How consistent your alpha rhythm is",
            "Theta/Beta Ratio": "High = attention difficulty, Low = focused",
            "Alpha/Beta Ratio": "High = relaxed, Low = stressed/anxious",
            "Fatigue Index":    "Higher = more mental tiredness",
            "Attention Index":  "Higher = better sustained attention",
            "Relaxation Index": "Higher = more calm/relaxed brain state",
            "Engagement Index": "Higher = more mentally engaged",
            "Concentration Index": "Higher = more focused concentration",
            "Signal Quality Index": "Higher = cleaner EEG signal",
            "SNR":              "Signal-to-noise ratio — higher is better",
        }

        def draw_bg(canvas):
            canvas.setFillColor(DARK_BG)
            canvas.rect(0, 0, W, H, fill=1, stroke=0)

        def draw_card(canvas, x, y, w, h, radius=6):
            canvas.setFillColor(CARD_BG)
            canvas.setStrokeColor(BORDER)
            canvas.setLineWidth(0.5)
            canvas.roundRect(x, y, w, h, radius, fill=1, stroke=1)

        def draw_hbar(canvas, x, y, bar_w, bar_h, pct, color_hex, max_val=100):
            canvas.setFillColor(HexColor("#334155"))
            canvas.roundRect(x, y, bar_w, bar_h, 2, fill=1, stroke=0)
            safe_pct = min(float(pct) / max_val, 1.0) if max_val > 0 else 0
            fill_w = max(4, bar_w * safe_pct)
            canvas.setFillColor(HexColor(color_hex))
            canvas.roundRect(x, y, fill_w, bar_h, 2, fill=1, stroke=0)

        def val_to_float(v):
            try:
                return float(str(v).replace("uV2", "").replace("Hz", "")
                             .replace("%", "").replace("kΩ", "").strip())
            except Exception:
                return 0.0

        # ── PAGE 1: Header ──────────────────────────────────────
        draw_bg(c)

        c.setFillColor(ACCENT)
        c.rect(0, H - 90, W, 90, fill=1, stroke=0)
        c.setFillColor(HexColor("#1d4ed8"))
        c.rect(0, H - 90, W / 3, 90, fill=1, stroke=0)

        c.setFillColor(white)
        c.setFont("Helvetica-Bold", 20)
        c.drawString(36, H - 40, "⚡ EEG Full Parameter Report")
        c.setFont("Helvetica", 11)
        c.setFillColor(HexColor("#bfdbfe"))
        c.drawString(36, H - 58, "Complete brainwave analysis — all parameters")
        c.drawString(36, H - 72,
                     f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')}  |  "
                     f"Source: {'Live headset' if self.engine.mode == 'live' else 'File'}")

        y = H - 106

        # ── BAND POWER chart ────────────────────────────────────
        bp = self.latest_values.get("band_power", {})
        if MATPLOTLIB and bp:
            band_order = ["Delta Power", "Theta Power", "Alpha Power",
                          "Beta Power", "Gamma Power"]
            short = ["Delta", "Theta", "Alpha", "Beta", "Gamma"]
            bp_colors = ["#60a5fa", "#22d3ee", "#34d399", "#facc15", "#f87171"]
            vals = [val_to_float(bp.get(b, 0)) for b in band_order]
            total = sum(vals) or 1
            pcts  = [v / total * 100 for v in vals]

            fig, axes = plt.subplots(1, 2, figsize=(7, 2.6), facecolor="#0f172a")

            # Pie
            ax1 = axes[0]
            ax1.set_facecolor("#0f172a")
            wedges, texts, autos = ax1.pie(
                pcts, labels=short, colors=bp_colors, autopct="%1.1f%%",
                startangle=90, pctdistance=0.75,
                textprops={"color": "#e2e8f0", "fontsize": 8}
            )
            for at in autos:
                at.set_color("#0f172a")
                at.set_fontsize(7)
            ax1.set_title("Band Distribution (%)", color="#94a3b8", fontsize=9, pad=4)

            # Absolute bar
            ax2 = axes[1]
            ax2.set_facecolor("#0f172a")
            ax2.tick_params(colors="#94a3b8", labelsize=7)
            for sp in ax2.spines.values():
                sp.set_edgecolor("#334155")
            ax2.barh(list(reversed(short)), list(reversed(vals)),
                     color=list(reversed(bp_colors)), height=0.55)
            for i, v in enumerate(reversed(vals)):
                ax2.text(v + 0.3, i, f"{v:.1f} µV²",
                         va="center", color="#e2e8f0", fontsize=7)
            ax2.set_title("Absolute Power (µV²)", color="#94a3b8", fontsize=9, pad=4)
            plt.tight_layout(pad=0.6)

            tmp1 = os.path.join(tempfile.gettempdir(), f"bp_{os.getpid()}.png")
            fig.savefig(tmp1, dpi=140, bbox_inches="tight", facecolor="#0f172a")
            plt.close(fig)
            tmp_files.append(tmp1)

            img_h = 150
            c.setFillColor(HexColor(CAT_COLORS["band_power"]))
            c.setFont("Helvetica-Bold", 13)
            c.drawString(36, y, "Band Power")
            c.rect(36, y - 4, 100, 2, fill=1, stroke=0)
            y -= 18
            c.drawImage(ImageReader(tmp1), 36, y - img_h,
                        width=W - 72, height=img_h, preserveAspectRatio=True)
            y -= img_h + 10

        # ── Each category as a section ──────────────────────────
        for category, cat_title in CATEGORY_TITLES.items():
            if category == "band_power":
                continue  # already shown above

            values = self.latest_values.get(category, {})
            if not values:
                continue

            color_hex = CAT_COLORS.get(category, "#60a5fa")
            max_val   = CATEGORY_MAX.get(category, 100)

            # Section header
            if y < 160:
                c.showPage()
                draw_bg(c)
                y = H - 40

            c.setFillColor(HexColor(color_hex))
            c.setFont("Helvetica-Bold", 13)
            c.drawString(36, y, cat_title)
            c.rect(36, y - 4, len(cat_title) * 7 + 10, 2, fill=1, stroke=0)
            y -= 22

            # matplotlib bar chart for cognitive / alpha_metrics
            if MATPLOTLIB and category in ("cognitive", "alpha_metrics") and values:
                numeric_vals = {k: val_to_float(v) for k, v in values.items()
                                if isinstance(v, (int, float)) or
                                str(v).replace('.', '', 1).lstrip('-').isdigit()}
                if numeric_vals:
                    fig3, ax3 = plt.subplots(figsize=(6.5, max(2, len(numeric_vals) * 0.42)),
                                              facecolor="#0f172a")
                    ax3.set_facecolor("#0f172a")
                    ax3.tick_params(colors="#94a3b8", labelsize=7)
                    for sp in ax3.spines.values():
                        sp.set_edgecolor("#334155")

                    names_c = list(numeric_vals.keys())
                    vals_c  = list(numeric_vals.values())
                    bar_colors = [color_hex] * len(names_c)

                    # Color code cognitive — red for stress/fatigue if high
                    if category == "cognitive":
                        bad_high = {"Fatigue Index", "Mental Workload Index"}
                        bar_colors = [
                            "#f87171" if (n in bad_high and v > 60)
                            else "#34d399" if v > 50 else "#facc15"
                            for n, v in zip(names_c, vals_c)
                        ]

                    ax3.barh(list(reversed(names_c)), list(reversed(vals_c)),
                             color=list(reversed(bar_colors)), height=0.6)
                    if category == "cognitive":
                        ax3.set_xlim(0, 110)
                        ax3.axvline(50, color="#334155", linewidth=0.8, linestyle="--")
                    for i, v in enumerate(reversed(vals_c)):
                        unit = "%" if category == "cognitive" else ""
                        ax3.text(v + 0.5, i, f"{v:.1f}{unit}",
                                 va="center", color="#e2e8f0", fontsize=7)

                    plt.tight_layout(pad=0.5)
                    tmp3 = os.path.join(tempfile.gettempdir(),
                                        f"{category}_{os.getpid()}.png")
                    fig3.savefig(tmp3, dpi=130, bbox_inches="tight",
                                 facecolor="#0f172a")
                    plt.close(fig3)
                    tmp_files.append(tmp3)

                    img_hc = max(100, len(numeric_vals) * 28)
                    if y - img_hc < 60:
                        c.showPage()
                        draw_bg(c)
                        y = H - 40
                    c.drawImage(ImageReader(tmp3), 36, y - img_hc,
                                width=W - 72, height=img_hc,
                                preserveAspectRatio=True)
                    y -= img_hc + 12

            # Parameter cards (2-column grid)
            col_w = (W - 72) / 2 - 6
            lx, rx = 36, 36 + col_w + 12
            ly = ry = y

            for i, (name, raw_val) in enumerate(values.items()):
                cx_ = lx if i % 2 == 0 else rx
                cy_ = ly if i % 2 == 0 else ry

                if cy_ < 80:
                    c.showPage()
                    draw_bg(c)
                    ly = ry = H - 40
                    cy_ = ly

                row_h = 44
                draw_card(c, cx_, cy_ - row_h, col_w, row_h, radius=5)

                # Color accent strip
                c.setFillColor(HexColor(color_hex))
                c.roundRect(cx_, cy_ - row_h, 3, row_h, 2, fill=1, stroke=0)

                # Param name
                c.setFillColor(TEXT_SUB)
                c.setFont("Helvetica", 8)
                c.drawString(cx_ + 10, cy_ - 14, name)

                # Description
                desc = PARAM_DESC.get(name, "")
                if desc:
                    c.setFont("Helvetica-Oblique", 6.5)
                    c.setFillColor(HexColor("#475569"))
                    c.drawString(cx_ + 10, cy_ - 24, desc[:55])

                # Value
                try:
                    fval = val_to_float(raw_val)
                    unit = CATEGORY_UNITS.get(category, "")
                    val_str = f"{fval:.2f} {unit}".strip()

                    # Mini bar (only for numeric bounded values)
                    if category in ("cognitive", "band_power", "alpha_metrics",
                                    "microstate", "signal_quality"):
                        draw_hbar(c, cx_ + 10, cy_ - 34,
                                  col_w - 80, 5, fval, color_hex, max_val)

                    c.setFillColor(HexColor(color_hex))
                    c.setFont("Helvetica-Bold", 10)
                    c.drawString(cx_ + col_w - 72, cy_ - 20, val_str)

                except Exception:
                    # String values like "Normal", "Clean"
                    val_color = (GREEN if str(raw_val) in ("Normal", "Clean", "Good")
                                 else RED if str(raw_val) in ("High", "Detected", "Bad")
                                 else TEXT_MAIN)
                    c.setFillColor(val_color)
                    c.setFont("Helvetica-Bold", 10)
                    c.drawString(cx_ + col_w - 72, cy_ - 20, str(raw_val))

                if i % 2 == 0:
                    ly -= row_h + 6
                else:
                    ry -= row_h + 6

            y = min(ly, ry) - 10

        # ── Footer on last page ──────────────────────────────────
        c.setFillColor(BORDER)
        c.rect(0, 0, W, 28, fill=1, stroke=0)
        c.setFillColor(TEXT_SUB)
        c.setFont("Helvetica", 7)
        c.drawString(36, 10,
                     f"EEG Dashboard Pro  |  Full Parameter Report  |  "
                     f"{datetime.now().strftime('%Y-%m-%d %H:%M')}  |  For research use only")

        c.save()

        for tmp in tmp_files:
            try:
                os.remove(tmp)
            except Exception:
                pass