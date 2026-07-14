# ui/pages/widgets.py

from PyQt6.QtWidgets import (
    QFrame, QVBoxLayout, QHBoxLayout, QLabel, QWidget,
    QPushButton, QStackedWidget, QButtonGroup
)
from PyQt6.QtCore import Qt, QRectF
from PyQt6.QtGui import QPainter, QPen, QColor, QFont


class BandCard(QFrame):
    def __init__(self, name, color="#34d399"):  # ← color add karo
        super().__init__()
        self.name = name
        self.bar_color = QColor(color)          # ← color use karo
        self.setObjectName("card")
        self.setFixedHeight(80)
        lay = QVBoxLayout(self)
        lay.setSpacing(2)
        self.val_label = QLabel("--")
        self.val_label.setObjectName("band")
        self.val_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        name_label = QLabel(name.upper())
        name_label.setObjectName("bandname")
        name_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        lay.addWidget(self.val_label)
        lay.addWidget(name_label)

    def set_value(self, v):
        self.val_label.setText(f"{v:.2f} μV²")

    def clear(self):
        self.val_label.setText("--")


class CircularGauge(QWidget):
    def __init__(self, label, color="#34d399"):
        super().__init__()
        self.label = label
        self.color = QColor(color)
        self.value = 0
        self.setFixedSize(110, 130)

    def set_value(self, v):
        self.value = max(0, min(100, v))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(10, 5, 80, 80)
        pen_bg = QPen(QColor("#334155"), 8)
        pen_bg.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen_bg)
        painter.drawArc(rect, 0, 360 * 16)
        pen_fg = QPen(self.color, 8)
        pen_fg.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen_fg)
        span = int(-self.value / 100 * 360 * 16)
        painter.drawArc(rect, 90 * 16, span)
        painter.setPen(QColor("#e2e8f0"))
        painter.setFont(QFont("Segoe UI", 13, QFont.Weight.Bold))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"{int(self.value)}%")
        painter.setFont(QFont("Segoe UI", 9))
        painter.setPen(QColor("#94a3b8"))
        painter.drawText(QRectF(0, 90, 110, 30), Qt.AlignmentFlag.AlignHCenter, self.label)


class CognitiveCard(QFrame):
    def __init__(self, name):
        super().__init__()
        self.setObjectName("card")
        self.setFixedHeight(95)
        self.setFixedWidth(150)
        lay = QVBoxLayout(self)
        lay.setSpacing(4)
        name_label = QLabel(name)
        name_label.setStyleSheet("font-size: 11px; color: #94a3b8;")
        self.val_label = QLabel("--")
        self.val_label.setStyleSheet("font-size: 24px; font-weight: bold; color: #34d399;")
        self.status_label = QLabel("")
        self.status_label.setStyleSheet("font-size: 11px; color: #34d399;")
        lay.addWidget(name_label)
        lay.addWidget(self.val_label)
        lay.addWidget(self.status_label)

    def set_value(self, value, status, color):
        self.val_label.setText(f"{value}")
        self.val_label.setStyleSheet(f"font-size: 24px; font-weight: bold; color: {color};")
        self.status_label.setText(status)
        self.status_label.setStyleSheet(f"font-size: 11px; color: {color};")

    def clear(self):
        self.val_label.setText("--")
        self.status_label.setText("")


class IconTabButton(QPushButton):
    def __init__(self, icon, label):
        super().__init__(f"{icon}\n{label}")
        self.setCheckable(True)
        self.setFixedSize(110, 70)
        self.setStyleSheet("""
            QPushButton {
                background-color: #1e293b; border: 2px solid #334155;
                border-radius: 12px; font-size: 12px; color: #94a3b8; font-weight: 600;
            }
            QPushButton:checked {
                background-color: #2563eb; border: 2px solid #60a5fa; color: white;
            }
            QPushButton:hover { border: 2px solid #60a5fa; }
        """)


class ParamIconSwitcher(QWidget):
    def __init__(self):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setSpacing(14)

        icon_row = QHBoxLayout()
        icon_row.setSpacing(14)
        self.btn_band = IconTabButton("⚡", "Band Power")
        self.btn_cognitive = IconTabButton("🧠", "Cognitive")
        self.btn_raw = IconTabButton("📈", "Raw Data")

        self.group = QButtonGroup(self)
        self.group.addButton(self.btn_band, 0)
        self.group.addButton(self.btn_cognitive, 1)
        self.group.addButton(self.btn_raw, 2)
        self.btn_band.setChecked(True)

        icon_row.addWidget(self.btn_band)
        icon_row.addWidget(self.btn_cognitive)
        icon_row.addWidget(self.btn_raw)
        icon_row.addStretch()

        self.stack = QStackedWidget()
        self.group.idClicked.connect(self.stack.setCurrentIndex)

        outer.addLayout(icon_row)
        outer.addWidget(self.stack, stretch=1)

    def add_pages(self, band_widget, cognitive_widget, raw_widget):
        self.stack.addWidget(band_widget)
        self.stack.addWidget(cognitive_widget)
        self.stack.addWidget(raw_widget)
class PSDGauge(QWidget):
    """Circular gauge showing µV²/Hz value with colored ring scaled to a max range."""
    def __init__(self, label, color="#34d399", max_value=60):
        super().__init__()
        self.label = label
        self.color = QColor(color)
        self.max_value = max_value
        self.value = 0
        self.setFixedSize(110, 130)

    def set_value(self, v):
        self.value = max(0, v)
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(10, 5, 80, 80)

        pen_bg = QPen(QColor("#334155"), 8)
        pen_bg.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen_bg)
        painter.drawArc(rect, 0, 360 * 16)

        pct = min(100, (self.value / self.max_value) * 100) if self.max_value else 0
        pen_fg = QPen(self.color, 8)
        pen_fg.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen_fg)
        span = int(-pct / 100 * 360 * 16)
        painter.drawArc(rect, 90 * 16, span)

        painter.setPen(QColor("#e2e8f0"))
        painter.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, f"{self.value:.1f}")

        painter.setFont(QFont("Segoe UI", 8))
        painter.setPen(QColor("#94a3b8"))
        painter.drawText(QRectF(0, 90, 110, 30), Qt.AlignmentFlag.AlignHCenter, self.label)
class MiniGauge(QWidget):
    def __init__(self, label, color="#34d399", max_value=100, unit=""):
        super().__init__()
        self.label = label
        self.color = QColor(color)
        self.max_value = max_value
        self.unit = unit
        self.value = 0
        self.setFixedSize(105, 110)

    def set_value(self, v):
        self.value = v
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(12, 5, 70, 70)
        pen_bg = QPen(QColor("#334155"), 7)
        pen_bg.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen_bg)
        painter.drawArc(rect, 0, 360 * 16)

        try:
            numeric_val = float(self.value)
            pct = min(100, max(0, (numeric_val / self.max_value) * 100)) if self.max_value else 0
            pen_fg = QPen(self.color, 7)
            pen_fg.setCapStyle(Qt.PenCapStyle.RoundCap)
            painter.setPen(pen_fg)
            span = int(-pct / 100 * 360 * 16)
            painter.drawArc(rect, 90 * 16, span)
            display_val = f"{numeric_val:g}{self.unit}"
        except (TypeError, ValueError):
            display_val = str(self.value)

        painter.setPen(QColor("#e2e8f0"))
        painter.setFont(QFont("Segoe UI", 10, QFont.Weight.Bold))
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, display_val)

        painter.setPen(QColor("#94a3b8"))
        painter.setFont(QFont("Segoe UI", 7))
        painter.drawText(QRectF(0, 78, 105, 30), Qt.AlignmentFlag.AlignHCenter | Qt.AlignmentFlag.AlignTop, self.label)