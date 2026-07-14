"""
ui/pages/impedance_page.py

Fixes:
  1. Channel layout auto-switches between 19 / 20 / 32 channel sets
  2. Beep fires ONLY once when page becomes visible (not every refresh tick)
  3. Scroll / zoom so all electrodes are reachable even on small screens
"""

import numpy as np
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QSlider, QFrame, QScrollArea, QSizePolicy
)
from PyQt6.QtCore import Qt, QTimer, QRectF, QPointF
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QFont, QBrush,
    QRadialGradient, QPainterPath, QWheelEvent
)

# ─────────────────────────────────────────────────────────
#  Electrode position tables  (normalised 0-1 coordinates)
# ─────────────────────────────────────────────────────────

POSITIONS_19 = {
    "Fp1": (0.35, 0.08), "Fp2": (0.65, 0.08),
    "F7":  (0.13, 0.28), "F3":  (0.32, 0.25), "Fz":  (0.50, 0.22),
    "F4":  (0.68, 0.25), "F8":  (0.87, 0.28),
    "T3":  (0.07, 0.50), "C3":  (0.29, 0.50), "Cz":  (0.50, 0.50),
    "C4":  (0.71, 0.50), "T4":  (0.93, 0.50),
    "T5":  (0.13, 0.72), "P3":  (0.32, 0.75), "Pz":  (0.50, 0.78),
    "P4":  (0.68, 0.75), "T6":  (0.87, 0.72),
    "O1":  (0.35, 0.92), "O2":  (0.65, 0.92),
}

POSITIONS_20 = {
    **POSITIONS_19,
    "A2":  (0.97, 0.50),
}

POSITIONS_32 = {
    # Standard 10-20 core
    "Fp1": (0.35, 0.08), "Fp2": (0.65, 0.08),
    "AF3": (0.28, 0.14), "AF4": (0.72, 0.14),
    "F7":  (0.13, 0.28), "F3":  (0.32, 0.25), "Fz":  (0.50, 0.22),
    "F4":  (0.68, 0.25), "F8":  (0.87, 0.28),
    "FC5": (0.17, 0.38), "FC1": (0.36, 0.36), "FC2": (0.64, 0.36),
    "FC6": (0.83, 0.38),
    "T3":  (0.07, 0.50), "C3":  (0.29, 0.50), "Cz":  (0.50, 0.50),
    "C4":  (0.71, 0.50), "T4":  (0.93, 0.50),
    "CP5": (0.17, 0.62), "CP1": (0.36, 0.64), "CP2": (0.64, 0.64),
    "CP6": (0.83, 0.62),
    "T5":  (0.13, 0.72), "P3":  (0.32, 0.75), "Pz":  (0.50, 0.78),
    "P4":  (0.68, 0.75), "T6":  (0.87, 0.72),
    "PO3": (0.28, 0.86), "PO4": (0.72, 0.86),
    "O1":  (0.35, 0.92), "O2":  (0.65, 0.92),
    "A2":  (0.97, 0.50),
}

LAYOUT_MAP = {
    19: POSITIONS_19,
    20: POSITIONS_20,
    32: POSITIONS_32,
}

THRESHOLD_WARN = 15   # kOhm — yellow
THRESHOLD_BAD  = 30   # kOhm — red / beep


def _pick_layout(channel_names: list[str]) -> dict:
    """Return the best-matching position dict for the given channel list."""
    n = len(channel_names)
    # Exact count matches
    if n <= 19:
        base = POSITIONS_19
    elif n <= 20:
        base = POSITIONS_20
    else:
        base = POSITIONS_32

    # If channel names are known, use them directly; otherwise fall back to
    # positional mapping so every channel still gets a dot.
    known = {k for k in base}
    matched = {ch: base[ch] for ch in channel_names if ch in known}

    # Channels not in the table get evenly spaced around a small inner ring
    unknown = [ch for ch in channel_names if ch not in known]
    if unknown:
        for idx, ch in enumerate(unknown):
            angle = 2 * np.pi * idx / len(unknown) - np.pi / 2
            r = 0.20
            matched[ch] = (0.50 + r * np.cos(angle),
                           0.50 + r * np.sin(angle))
    return matched


def _impedance_color(val):
    if val is None:
        return QColor("#334155")
    if val < THRESHOLD_WARN:
        return QColor("#34d399")
    if val < THRESHOLD_BAD:
        return QColor("#facc15")
    return QColor("#f87171")


# ─────────────────────────────────────────────────────────
#  Head-map widget  (supports zoom + pan via scroll/drag)
# ─────────────────────────────────────────────────────────

class HeadMap(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumSize(380, 380)
        self.setSizePolicy(QSizePolicy.Policy.Expanding,
                           QSizePolicy.Policy.Expanding)
        self.impedances: dict = {}
        self.positions:  dict = POSITIONS_19   # updated per channel layout
        self._zoom  = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self._drag_start = None
        self.setMouseTracking(True)

    # ── public API ──────────────────────────────────────

    def set_impedances(self, data: dict):
        self.impedances = data
        self.update()

    def set_positions(self, pos: dict):
        self.positions = pos
        self.update()

    def reset_view(self):
        self._zoom  = 1.0
        self._pan_x = 0.0
        self._pan_y = 0.0
        self.update()

    # ── mouse / wheel ────────────────────────────────────

    def wheelEvent(self, event: QWheelEvent):
        delta = event.angleDelta().y()
        factor = 1.10 if delta > 0 else 0.91
        self._zoom = max(0.5, min(3.0, self._zoom * factor))
        self.update()

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_start = event.position()

    def mouseMoveEvent(self, event):
        if self._drag_start is not None:
            dx = event.position().x() - self._drag_start.x()
            dy = event.position().y() - self._drag_start.y()
            self._pan_x += dx
            self._pan_y += dy
            self._drag_start = event.position()
            self.update()

    def mouseReleaseEvent(self, event):
        self._drag_start = None

    # ── painting ─────────────────────────────────────────

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        w, h = self.width(), self.height()

        # Apply pan + zoom around widget centre
        painter.translate(w / 2 + self._pan_x, h / 2 + self._pan_y)
        painter.scale(self._zoom, self._zoom)
        painter.translate(-w / 2, -h / 2)

        margin = 40
        head_r = min(w, h) / 2 - margin
        cx, cy = w / 2, h / 2

        # ── head outline
        painter.setPen(QPen(QColor("#334155"), 3))
        painter.setBrush(QColor("#0f172a"))
        painter.drawEllipse(QPointF(cx, cy), head_r, head_r)

        # ── nose
        nose_w = head_r * 0.12
        nose_h = head_r * 0.10
        painter.setPen(QPen(QColor("#475569"), 2))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        nose = QPainterPath()
        nose.moveTo(cx - nose_w, cy - head_r + 4)
        nose.lineTo(cx,          cy - head_r - nose_h)
        nose.lineTo(cx + nose_w, cy - head_r + 4)
        painter.drawPath(nose)

        # ── ears
        ear_w = head_r * 0.08
        ear_h = head_r * 0.18
        painter.drawEllipse(
            QRectF(cx - head_r - ear_w, cy - ear_h / 2, ear_w * 2, ear_h))
        painter.drawEllipse(
            QRectF(cx + head_r - ear_w, cy - ear_h / 2, ear_w * 2, ear_h))

        # ── electrodes
        n_ch     = max(1, len(self.positions))
        # scale dot radius so 32-ch still looks clean
        radius   = max(12, min(24, head_r * 0.13 * (19 / n_ch) ** 0.35))
        font_sz  = max(6, int(radius * 0.52))
        font     = QFont("Segoe UI", font_sz, QFont.Weight.Bold)
        small    = QFont("Segoe UI", max(5, int(radius * 0.38)))

        for name, (nx, ny) in self.positions.items():
            ex = cx + (nx - 0.5) * 2 * head_r
            ey = cy + (ny - 0.5) * 2 * head_r

            val   = self.impedances.get(name)
            color = _impedance_color(val)

            # glow for bad electrodes
            if val is not None and val >= THRESHOLD_BAD:
                glow = QRadialGradient(ex, ey, radius * 2.2)
                glow.setColorAt(0, QColor(248, 113, 113, 110))
                glow.setColorAt(1, QColor(248, 113, 113, 0))
                painter.setBrush(QBrush(glow))
                painter.setPen(Qt.PenStyle.NoPen)
                painter.drawEllipse(QPointF(ex, ey), radius * 2.2, radius * 2.2)

            painter.setBrush(QBrush(color))
            painter.setPen(QPen(QColor("#1e293b"), 1.5))
            painter.drawEllipse(QPointF(ex, ey), radius, radius)

            # channel name
            painter.setPen(QColor("#0f172a"))
            painter.setFont(font)
            painter.drawText(
                QRectF(ex - radius, ey - radius, radius * 2, radius * 2),
                Qt.AlignmentFlag.AlignCenter, name)

            # impedance value below dot
            if val is not None:
                painter.setFont(small)
                painter.setPen(QColor("#94a3b8"))
                painter.drawText(
                    QRectF(ex - radius * 1.6, ey + radius * 1.05,
                           radius * 3.2, radius * 0.9),
                    Qt.AlignmentFlag.AlignCenter, f"{val:.0f}kΩ")


# ─────────────────────────────────────────────────────────
#  Main page
# ─────────────────────────────────────────────────────────

class ImpedancePage(QWidget):
    def __init__(self, engine):          # engine: EEGEngine
        super().__init__()
        self.engine = engine
        self.demo_ptr = 0

        # Beep state — fires ONCE per 'bad' event when page becomes visible
        self._page_visible     = False   # set by showEvent / hideEvent
        self._beep_fired_this_visit = False   # reset each time page shown
        self._last_bad_set: set = set()       # track changes

        self._build()

        self.refresh_timer = QTimer()
        self.refresh_timer.timeout.connect(self.refresh)
        self.refresh_timer.start(1500)

    # ── lifecycle ────────────────────────────────────────

    def showEvent(self, event):
        """Called by Qt when this page tab becomes visible."""
        super().showEvent(event)
        self._page_visible          = True
        self._beep_fired_this_visit = False   # allow one beep on arrival
        self.refresh()                        # immediate refresh on show

    def hideEvent(self, event):
        super().hideEvent(event)
        self._page_visible = False

    # ── layout ───────────────────────────────────────────

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setSpacing(10)

        # Title
        title = QLabel("Impedance Map")
        title.setObjectName("title")

        subtitle = QLabel(
            "Green < 15 kΩ (good)  |  Yellow 15–30 kΩ (warning)  |  Red > 30 kΩ — reapply gel"
        )
        subtitle.setObjectName("subtitle")

        # Threshold row
        thresh_row = QHBoxLayout()
        thresh_row.addWidget(QLabel("Beep threshold (kΩ):"))
        self.thresh_slider = QSlider(Qt.Orientation.Horizontal)
        self.thresh_slider.setRange(10, 60)
        self.thresh_slider.setValue(30)
        self.thresh_slider.setFixedWidth(160)
        self.thresh_label = QLabel("30 kΩ")
        self.thresh_label.setStyleSheet("color:#f87171; font-weight:bold;")
        self.thresh_slider.valueChanged.connect(
            lambda v: self.thresh_label.setText(f"{v} kΩ"))
        thresh_row.addWidget(self.thresh_slider)
        thresh_row.addWidget(self.thresh_label)
        thresh_row.addStretch()

        # Channel-count selector
        ch_row = QHBoxLayout()
        ch_row.addWidget(QLabel("Channel layout:"))
        for label, n in [("19 ch", 19), ("20 ch", 20), ("32 ch", 32)]:
            btn = QPushButton(label)
            btn.setCheckable(True)
            btn.setChecked(n == 19)
            btn.setFixedWidth(64)
            btn.clicked.connect(lambda checked, count=n: self._set_channel_count(count))
            ch_row.addWidget(btn)
            setattr(self, f"_btn_{n}", btn)
        ch_row.addStretch()

        # Zoom reset
        reset_btn = QPushButton("Reset view")
        reset_btn.setFixedWidth(90)
        reset_btn.clicked.connect(lambda: self.head_map.reset_view())
        ch_row.addWidget(reset_btn)

        # Status row
        status_row = QHBoxLayout()
        self.status_label = QLabel("● Demo Mode")
        self.status_label.setStyleSheet("color:#facc15; font-weight:bold;")
        self.bad_count_label = QLabel("Bad electrodes: 0")
        self.bad_count_label.setStyleSheet("color:#94a3b8;")
        status_row.addWidget(self.status_label)
        status_row.addStretch()
        status_row.addWidget(self.bad_count_label)

        # Legend row
        legend_row = QHBoxLayout()
        for text, color in [
            ("Good (<15 kΩ)", "#34d399"),
            ("Warning (15–30 kΩ)", "#facc15"),
            ("Bad (>30 kΩ)", "#f87171"),
        ]:
            dot = QLabel("●")
            dot.setStyleSheet(f"color:{color}; font-size:16px;")
            lbl = QLabel(text)
            lbl.setStyleSheet("color:#94a3b8; font-size:12px;")
            legend_row.addWidget(dot)
            legend_row.addWidget(lbl)
            legend_row.addSpacing(16)
        legend_row.addStretch()

        # Head map (wrapped in a scroll area so it's always reachable)
        self.head_map = HeadMap()
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(self.head_map)
        scroll.setMinimumHeight(420)
        scroll.setStyleSheet("QScrollArea{border:none;background:transparent;}")

        # Hint label
        hint = QLabel("💡 Scroll to zoom · Drag to pan · Use 'Reset view' to restore")
        hint.setStyleSheet("color:#475569; font-size:11px;")

        # Alert label
        self.alert_label = QLabel("")
        self.alert_label.setStyleSheet(
            "color:#f87171; font-size:12px; font-weight:bold;")
        self.alert_label.setWordWrap(True)

        # Assemble
        outer.addWidget(title)
        outer.addWidget(subtitle)
        outer.addLayout(thresh_row)
        outer.addLayout(ch_row)
        outer.addLayout(status_row)
        outer.addLayout(legend_row)
        outer.addWidget(hint)
        outer.addWidget(scroll, stretch=1)
        outer.addWidget(self.alert_label)

        # Default layout
        self._current_ch_count = 19
        self._active_positions = POSITIONS_19

    # ── channel layout switcher ───────────────────────────

    def _set_channel_count(self, n: int):
        self._current_ch_count = n
        for count in (19, 20, 32):
            btn = getattr(self, f"_btn_{count}", None)
            if btn:
                btn.setChecked(count == n)
        self._active_positions = LAYOUT_MAP.get(n, POSITIONS_19)
        self.head_map.set_positions(self._active_positions)
        self._beep_fired_this_visit = False   # allow re-beep after layout change

    # ── demo data ────────────────────────────────────────

    def _demo_impedances(self, channel_names: list[str]) -> dict:
        self.demo_ptr += 1
        t = self.demo_ptr * 0.05
        result = {}
        for i, name in enumerate(channel_names):
            base  = 5 + i * 1.2
            noise = 12 * abs(np.sin(t + i * 0.7))
            result[name] = round(min(60.0, base + noise), 1)
        return result

    # ── main refresh ─────────────────────────────────────

    def refresh(self):
        threshold = self.thresh_slider.value()

        # Determine which channel names to display
        if self.engine.is_connected() and hasattr(self.engine, "channels"):
            ch_names = list(self.engine.channels)
        else:
            # Demo: use whatever layout the user selected
            ch_names = list(self._active_positions.keys())

        # Keep head-map positions in sync with live channel names
        positions = _pick_layout(ch_names)
        self.head_map.set_positions(positions)

        # Acquire impedances
        if not self.engine.is_connected():
            self.status_label.setText("● Demo Mode")
            self.status_label.setStyleSheet("color:#facc15; font-weight:bold;")
            impedances = self._demo_impedances(ch_names)

        elif self.engine.mode == "live":
            self.status_label.setText("🟢 Live Headset")
            self.status_label.setStyleSheet("color:#34d399; font-weight:bold;")

            raw_noises = {}
            for i, name in enumerate(ch_names):
                sig = self.engine.get_current_signal(channel_idx=i)
                raw_noises[name] = float(np.std(sig)) if (
                    sig is not None and len(sig) > 10) else None

            impedances = {}
            valid = [v for v in raw_noises.values() if v is not None]
            if valid:
                median_noise = float(np.median(valid))
                for name, noise in raw_noises.items():
                    if noise is None:
                        impedances[name] = None
                    else:
                        ratio = noise / (median_noise + 1e-6)
                        impedances[name] = round(
                            max(1.0, min(60.0, ratio * 15)), 1)
            else:
                impedances = {n: None for n in ch_names}

        else:
            # File mode — everything good
            self.status_label.setText("🟢 File Loaded")
            self.status_label.setStyleSheet("color:#34d399; font-weight:bold;")
            impedances = {n: 5.0 for n in ch_names}

        self.head_map.set_impedances(impedances)

        # Classify electrodes
        bad  = [n for n, v in impedances.items()
                if v is not None and v >= threshold]
        warn = [n for n, v in impedances.items()
                if v is not None and THRESHOLD_WARN <= v < threshold]

        self.bad_count_label.setText(f"Bad electrodes: {len(bad)}")

        if bad:
            self.alert_label.setText(
                f"⚠ High impedance — reapply gel on: {', '.join(bad)}")
            self.alert_label.setStyleSheet(
                "color:#f87171; font-size:12px; font-weight:bold;")
        elif warn:
            self.alert_label.setText(
                f"⚡ Warning — check gel on: {', '.join(warn)}")
            self.alert_label.setStyleSheet("color:#facc15; font-size:12px;")
        else:
            self.alert_label.setText("✓ All electrodes within acceptable range.")
            self.alert_label.setStyleSheet("color:#34d399; font-size:12px;")

        # ── Beep logic ──────────────────────────────────
        # Beep fires ONLY:
        #   • when the page is currently visible
        #   • AND we haven't beeped yet this visit
        #   • AND there are actually bad electrodes
        current_bad_set = set(bad)
        new_bad = current_bad_set - self._last_bad_set   # newly-bad electrodes

        if (self._page_visible
                and bad
                and not self._beep_fired_this_visit):
            self._do_beep()
            self._beep_fired_this_visit = True

        elif (self._page_visible
              and new_bad
              and self._beep_fired_this_visit):
            # A NEW electrode just went bad mid-session → beep again once
            self._do_beep()

        self._last_bad_set = current_bad_set

    # ── beep helper ──────────────────────────────────────

    def _do_beep(self):
        try:
            import winsound
            winsound.Beep(880, 300)
        except Exception:
            try:
                import os
                os.system("printf '\\a'")
            except Exception:
                pass