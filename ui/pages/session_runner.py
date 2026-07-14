# ui/pages/session_runner.py

import math
import numpy as np
import os
import json
from database.database import (
    add_session, get_user_sessions,
    update_user_baseline_iapf, get_user_baseline_iapf,
)
import queue
import threading as _threading

_speech_queue = queue.Queue()

_speech_available = False

def _speech_worker():
    global _speech_available
    try:
        import pyttsx3
        _speech_available = True
    except ImportError:
        return
    engine = pyttsx3.init()
    while True:
        text = _speech_queue.get()
        if text is None:
            break
        try:
            engine.say(text)
            engine.runAndWait()
        except Exception:
            pass

_speech_thread = _threading.Thread(target=_speech_worker, daemon=True)
_speech_thread.start()

SESSION_DATA_DIR = "session_data"
os.makedirs(SESSION_DATA_DIR, exist_ok=True)
from PyQt6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QLabel,
    QPushButton, QProgressBar, QFileDialog, QMessageBox
)
from PyQt6.QtCore import QTimer, Qt, QRectF, QPointF
from PyQt6.QtGui import (
    QPainter, QColor, QPen, QBrush, QFont,
    QRadialGradient, QLinearGradient, QPainterPath
)


# ── Protocol visuals ──────────────────────────────────────────────────────────

class TratakaVisual(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(300)
        self.frame = 0
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._timer.start(50)

    def _tick(self):
        self.frame += 1
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#0f172a"))
        cx = w // 2
        cw, ch = 40, 120
        cy_base = h - 80
        p.setBrush(QBrush(QColor("#f1e6c8")))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawRoundedRect(cx - cw//2, cy_base - ch, cw, ch, 6, 6)
        p.setPen(QPen(QColor("#3d2c1e"), 2))
        wick_top = cy_base - ch - 14
        p.drawLine(cx, cy_base - ch, cx, wick_top)

        t = self.frame * 0.12
        flicker = 1 + 0.18 * math.sin(t * 2.3) + 0.08 * math.sin(t * 5.1)
        fh = int(70 * flicker)
        fw = int(28 * flicker)

        glow = QRadialGradient(QPointF(cx, wick_top - fh * 0.3), fh * 2.5)
        glow.setColorAt(0, QColor(255, 180, 50, 50))
        glow.setColorAt(1, QColor(255, 180, 50, 0))
        p.setBrush(QBrush(glow))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, wick_top - fh * 0.3), fh * 2.5, fh * 2.5)

        grad = QRadialGradient(QPointF(cx, wick_top - fh * 0.3), fh * 0.9)
        grad.setColorAt(0, QColor(255, 220, 80, 240))
        grad.setColorAt(0.5, QColor(255, 140, 0, 200))
        grad.setColorAt(1, QColor(255, 60, 0, 0))
        p.setBrush(QBrush(grad))
        flame = QPainterPath()
        flame.moveTo(cx, wick_top - fh)
        flame.cubicTo(cx + fw, wick_top - fh * 0.6, cx + fw * 0.6, wick_top, cx, wick_top + 2)
        flame.cubicTo(cx - fw * 0.6, wick_top, cx - fw, wick_top - fh * 0.6, cx, wick_top - fh)
        p.drawPath(flame)

        inner_h, inner_w = int(fh * 0.45), int(fw * 0.35)
        grad2 = QRadialGradient(QPointF(cx, wick_top - inner_h * 0.4), inner_h)
        grad2.setColorAt(0, QColor(255, 255, 200, 255))
        grad2.setColorAt(1, QColor(255, 200, 50, 0))
        p.setBrush(QBrush(grad2))
        inner = QPainterPath()
        inner.moveTo(cx, wick_top - inner_h)
        inner.cubicTo(cx + inner_w, wick_top - inner_h * 0.5, cx + inner_w * 0.5, wick_top, cx, wick_top + 1)
        inner.cubicTo(cx - inner_w * 0.5, wick_top, cx - inner_w, wick_top - inner_h * 0.5, cx, wick_top - inner_h)
        p.drawPath(inner)

        p.setFont(QFont("Segoe UI", 13))
        p.setPen(QColor("#f1e6c8"))
        p.drawText(QRectF(0, h - 55, w, 40), Qt.AlignmentFlag.AlignCenter,
                   "Gaze steadily at the flame — do not blink")

        # Stars in background
        for i in range(20):
            sx = (cx + (i * 137) % w) % w
            sy = int(h * 0.1 + (i * 83) % int(h * 0.6))
            alpha = int(100 + 80 * math.sin(self.frame * 0.05 + i))
            p.setPen(QPen(QColor(255, 255, 200, alpha), 1))
            p.drawPoint(sx, sy)


class BreathingVisual(QWidget):
    def __init__(self, mode="inhale_exhale"):
        super().__init__()
        self.mode = mode
        self.setMinimumHeight(300)
        self.frame = 0
        self.phase_idx = 0
        self.phase_elapsed = 0
        self.phase_progress = 0.0
        self.phases = ([("Inhale", 100), ("Hold", 50), ("Exhale", 100), ("Hold", 50)]
                       if mode == "box" else [("Inhale", 100), ("Exhale", 100)])
        self.phase_text = "Inhale"
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._timer.start(40)

    def _tick(self):
        self.frame += 1
        name, duration = self.phases[self.phase_idx]
        self.phase_elapsed += 1
        self.phase_progress = self.phase_elapsed / duration
        self.phase_text = name
        if self.phase_elapsed >= duration:
            self.phase_elapsed = 0
            self.phase_idx = (self.phase_idx + 1) % len(self.phases)
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#0f172a"))
        cx, cy = w / 2, h / 2 - 20

        name, _ = self.phases[self.phase_idx]
        t = self.phase_progress
        if name == "Inhale":
            r = 60 + 80 * t
        elif name == "Exhale":
            r = 140 - 80 * t
        else:
            r = 140 if self.phase_idx == 1 else 60

        glow = QRadialGradient(QPointF(cx, cy), r + 50)
        glow.setColorAt(0, QColor(52, 211, 153, 50))
        glow.setColorAt(1, QColor(52, 211, 153, 0))
        p.setBrush(QBrush(glow))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), r + 50, r + 50)

        grad = QRadialGradient(QPointF(cx, cy), r)
        grad.setColorAt(0, QColor(52, 211, 153, 180))
        grad.setColorAt(0.7, QColor(34, 211, 238, 120))
        grad.setColorAt(1, QColor(96, 165, 250, 60))
        p.setBrush(QBrush(grad))
        p.setPen(QPen(QColor("#34d399"), 2))
        p.drawEllipse(QPointF(cx, cy), r, r)

        p.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
        p.setPen(QColor("#e2e8f0"))
        p.drawText(QRectF(cx - 120, cy - 22, 240, 44), Qt.AlignmentFlag.AlignCenter, self.phase_text)

        p.setPen(QPen(QColor("#60a5fa"), 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawArc(QRectF(cx - r - 15, cy - r - 15, (r + 15) * 2, (r + 15) * 2),
                  90 * 16, int(-360 * 16 * self.phase_progress))

        guide = "4 sec inhale · 4 sec exhale" if self.mode == "inhale_exhale" else "4 · hold 4 · 4 · hold 4"
        p.setFont(QFont("Segoe UI", 12))
        p.setPen(QColor("#94a3b8"))
        p.drawText(QRectF(0, h - 50, w, 35), Qt.AlignmentFlag.AlignCenter, guide)


class MeditationVisual(QWidget):
    """Pulsing Om with optional sound."""
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(300)
        self.frame = 0
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._timer.start(50)
        self._play_om()

    def _play_om(self):
        """Queue Om chant through the shared speech worker (avoids
        pyttsx3 'run loop already started' when overlapping with cues)."""
        try:
            _speech_queue.put("Ohhhhmmm")
        except Exception:
            pass

    def _tick(self):
        self.frame += 1
        # Replay Om sound every ~10 seconds (200 frames at 50ms)
        if self.frame % 200 == 0:
            self._play_om()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#0b0f1a"))
        cx, cy = w / 2, h / 2

        t = self.frame * 0.03
        pulse = 1 + 0.12 * math.sin(t)

        # Stars
        for i in range(30):
            sx = (int(cx) + (i * 137) % w) % w
            sy = int(h * 0.05 + (i * 79) % int(h * 0.85))
            alpha = int(80 + 60 * math.sin(self.frame * 0.03 + i * 0.5))
            p.setPen(QPen(QColor(200, 200, 255, alpha), 1))
            p.drawPoint(sx, sy)

        # Concentric rings
        for i in range(6, 0, -1):
            r = i * 38 * pulse
            alpha = int(70 - i * 9)
            p.setPen(QPen(QColor(167, 139, 250, alpha), 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QPointF(cx, cy), r, r)

        # Om symbol
        p.setFont(QFont("Segoe UI", int(90 * pulse), QFont.Weight.Bold))
        p.setPen(QColor("#a78bfa"))
        p.drawText(QRectF(cx - 90, cy - 70, 180, 140), Qt.AlignmentFlag.AlignCenter, "ॐ")

        p.setFont(QFont("Segoe UI", 12))
        p.setPen(QColor("#64748b"))
        p.drawText(QRectF(0, h - 50, w, 35), Qt.AlignmentFlag.AlignCenter,
                   "Focus on your breath · Let thoughts pass")


class ArithmeticVisual(QWidget):
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(300)
        self.problem = ""
        self.score = 0
        self.total = 0
        self._gen_problem()
        self._problem_timer = QTimer()
        self._problem_timer.timeout.connect(self._next)
        self._problem_timer.start(10000)
        self._paint_timer = QTimer()
        self._paint_timer.timeout.connect(self.update)
        self._paint_timer.start(200)

    def _gen_problem(self):
        import random
        ops = ["+", "-", "×"]
        op = random.choice(ops)
        a, b = random.randint(10, 99), random.randint(2, 20)
        if op == "+":
            self.problem = f"{a} + {b} = ?"
        elif op == "-":
            self.problem = f"{a} - {b} = ?"
        else:
            self.problem = f"{a} × {b} = ?"
        self.total += 1

    def _next(self):
        self._gen_problem()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#0f172a"))
        cx, cy = w / 2, h / 2

        card_w, card_h = 380, 160
        p.setBrush(QBrush(QColor("#1e293b")))
        p.setPen(QPen(QColor("#334155"), 2))
        p.drawRoundedRect(QRectF(cx - card_w/2, cy - card_h/2, card_w, card_h), 16, 16)

        p.setFont(QFont("Segoe UI", 44, QFont.Weight.Bold))
        p.setPen(QColor("#facc15"))
        p.drawText(QRectF(cx - card_w/2, cy - card_h/2, card_w, card_h),
                   Qt.AlignmentFlag.AlignCenter, self.problem)

        p.setFont(QFont("Segoe UI", 11))
        p.setPen(QColor("#64748b"))
        p.drawText(QRectF(0, cy + card_h/2 + 12, w, 28),
                   Qt.AlignmentFlag.AlignCenter,
                   "Calculate mentally — new problem every 10 seconds")

        p.setFont(QFont("Segoe UI", 11, QFont.Weight.Bold))
        p.setPen(QColor("#34d399"))
        p.drawText(QRectF(0, cy - card_h/2 - 36, w, 28),
                   Qt.AlignmentFlag.AlignCenter,
                   f"Problem #{self.total}")


class EyesVisual(QWidget):
    def __init__(self, open_eyes=True):
        super().__init__()
        self.open_eyes = open_eyes
        self.setMinimumHeight(300)
        self.frame = 0
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._timer.start(50)

    def _tick(self):
        self.frame += 1
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#0f172a"))
        cx, cy = w / 2, h / 2 - 40

        for eye_x in [cx - 80, cx + 80]:
            if self.open_eyes:
                # Subtle iris pulse
                pulse = 1 + 0.04 * math.sin(self.frame * 0.06)

                # White sclera
                p.setBrush(QBrush(QColor("#e2e8f0")))
                p.setPen(QPen(QColor("#60a5fa"), 2))
                p.drawEllipse(QPointF(eye_x, cy), 52 * pulse, 35 * pulse)

                # Iris gradient
                iris_r = 22 * pulse
                iris_grad = QRadialGradient(QPointF(eye_x, cy), iris_r)
                iris_grad.setColorAt(0, QColor("#1e40af"))
                iris_grad.setColorAt(0.6, QColor("#2563eb"))
                iris_grad.setColorAt(1, QColor("#1e3a8a"))
                p.setBrush(QBrush(iris_grad))
                p.setPen(Qt.PenStyle.NoPen)
                p.drawEllipse(QPointF(eye_x, cy), iris_r, iris_r)

                # Pupil
                p.setBrush(QBrush(QColor("#050a14")))
                p.drawEllipse(QPointF(eye_x, cy), 11 * pulse, 11 * pulse)

                # Gleam
                p.setBrush(QBrush(QColor(255, 255, 255, 200)))
                p.drawEllipse(QPointF(eye_x + 8, cy - 8), 5, 5)
                p.setBrush(QBrush(QColor(255, 255, 255, 100)))
                p.drawEllipse(QPointF(eye_x - 6, cy + 6), 3, 3)

                # Eyelashes top
                p.setPen(QPen(QColor("#334155"), 2))
                for i, lx in enumerate([-35, -20, 0, 20, 35]):
                    base_y = cy - 34 * pulse
                    p.drawLine(int(eye_x + lx), int(base_y),
                               int(eye_x + lx * 1.1), int(base_y - 10 - (3 if i == 2 else 0)))
            else:
                t = self.frame * 0.04
                sway = 2 * math.sin(t)
                # Closed lid shape
                p.setPen(QPen(QColor("#60a5fa"), 4))
                path = QPainterPath()
                path.moveTo(eye_x - 50, cy + sway)
                path.cubicTo(eye_x - 20, cy + 22 + sway,
                             eye_x + 20, cy + 22 + sway,
                             eye_x + 50, cy + sway)
                p.drawPath(path)
                # Lashes
                p.setPen(QPen(QColor("#94a3b8"), 2))
                for lx in [-35, -20, 0, 20, 35]:
                    p.drawLine(int(eye_x + lx), int(cy + sway + 6),
                               int(eye_x + lx), int(cy + sway + 16))

        # State-specific additional elements
        if self.open_eyes:
            # Fixed gaze target dot
            p.setBrush(QBrush(QColor("#f87171")))
            p.setPen(Qt.PenStyle.NoPen)
            p.drawEllipse(QPointF(cx, cy + 90), 6, 6)
            p.setFont(QFont("Segoe UI", 10))
            p.setPen(QColor("#64748b"))
            p.drawText(QRectF(cx - 100, cy + 102, 200, 24),
                       Qt.AlignmentFlag.AlignCenter, "↑ Gaze at this point")

            label = "Eyes open · Relax · Look at the red dot"
        else:
            label = "Eyes closed · Breathe naturally · Stay still"

        p.setFont(QFont("Segoe UI", 13))
        p.setPen(QColor("#94a3b8"))
        p.drawText(QRectF(0, h - 55, w, 40), Qt.AlignmentFlag.AlignCenter, label)


class VideoVisual(QWidget):
    """Placeholder for video session — shows a screen icon with instructions."""
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(300)
        self.frame = 0
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._timer.start(80)

    def _tick(self):
        self.frame += 1
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#0f172a"))
        cx, cy = w / 2, h / 2 - 20

        # Screen outline
        sw, sh = 280, 180
        p.setBrush(QBrush(QColor("#1e293b")))
        p.setPen(QPen(QColor("#334155"), 3))
        p.drawRoundedRect(QRectF(cx - sw/2, cy - sh/2, sw, sh), 12, 12)

        # Animated play icon pulsing
        pulse = 1 + 0.08 * math.sin(self.frame * 0.08)
        p.setBrush(QBrush(QColor(37, 99, 235, int(200 * pulse))))
        p.setPen(Qt.PenStyle.NoPen)
        play = QPainterPath()
        ps = 30 * pulse
        play.moveTo(cx - ps * 0.5, cy - ps)
        play.lineTo(cx - ps * 0.5, cy + ps)
        play.lineTo(cx + ps, cy)
        play.closeSubpath()
        p.drawPath(play)

        # Stand
        p.setPen(QPen(QColor("#334155"), 4))
        p.drawLine(int(cx), int(cy + sh/2), int(cx), int(cy + sh/2 + 24))
        p.drawLine(int(cx - 40), int(cy + sh/2 + 24), int(cx + 40), int(cy + sh/2 + 24))

        p.setFont(QFont("Segoe UI", 13))
        p.setPen(QColor("#94a3b8"))
        p.drawText(QRectF(0, h - 55, w, 40), Qt.AlignmentFlag.AlignCenter,
                   "Watch the video on screen naturally · Do not force attention")


class CalibrationVisual(QWidget):
    """Minimal resting visual for calibration — moving horizon line."""
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(300)
        self.frame = 0
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._timer.start(50)

    def _tick(self):
        self.frame += 1
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#0f172a"))
        cx, cy = w / 2, h / 2

        # Slow sine wave line
        p.setPen(QPen(QColor(52, 211, 153, 160), 2))
        pts = []
        for x in range(0, w, 4):
            y = cy + 20 * math.sin((x + self.frame * 2) * 0.025)
            pts.append(QPointF(x, y))
        for i in range(len(pts) - 1):
            p.drawLine(pts[i], pts[i + 1])

        # Fixation cross
        p.setPen(QPen(QColor("#60a5fa"), 3))
        p.drawLine(int(cx) - 20, int(cy) - 60, int(cx) + 20, int(cy) - 60)
        p.drawLine(int(cx), int(cy) - 80, int(cx), int(cy) - 40)

        p.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        p.setPen(QColor("#e2e8f0"))
        p.drawText(QRectF(0, cy - 30, w, 40), Qt.AlignmentFlag.AlignCenter,
                   "Eyes open · Look at the cross · Stay relaxed")

        p.setFont(QFont("Segoe UI", 11))
        p.setPen(QColor("#64748b"))
        p.drawText(QRectF(0, h - 50, w, 36), Qt.AlignmentFlag.AlignCenter,
                   "30 second baseline recording — please do not move")


class GenericVisual(QWidget):
    def __init__(self, label="Stay focused", color="#60a5fa"):
        super().__init__()
        self.label = label
        self.color = QColor(color)
        self.setMinimumHeight(300)
        self.frame = 0
        self._timer = QTimer()
        self._timer.timeout.connect(self._tick)
        self._timer.start(50)

    def _tick(self):
        self.frame += 1
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#0f172a"))
        cx, cy = w / 2, h / 2 - 20
        t = self.frame * 0.04
        r = 80 + 20 * math.sin(t)
        grad = QRadialGradient(QPointF(cx, cy), r)
        grad.setColorAt(0, QColor(self.color.red(), self.color.green(), self.color.blue(), 180))
        grad.setColorAt(1, QColor(self.color.red(), self.color.green(), self.color.blue(), 0))
        p.setBrush(QBrush(grad))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), r, r)
        p.setFont(QFont("Segoe UI", 14, QFont.Weight.Bold))
        p.setPen(QColor("#e2e8f0"))
        p.drawText(QRectF(0, h - 55, w, 40), Qt.AlignmentFlag.AlignCenter, self.label)

class SARTVisual(QWidget):
    """Sustained Attention to Response Task — digits 1-9 flash, respond to all except 3."""
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(300)
        self.current_digit = 1
        self.is_target = False
        self._gen_digit()
        self._digit_timer = QTimer()
        self._digit_timer.timeout.connect(self._next_digit)
        self._digit_timer.start(1500)
        self._paint_timer = QTimer()
        self._paint_timer.timeout.connect(self.update)
        self._paint_timer.start(200)

    def _gen_digit(self):
        import random
        self.current_digit = random.randint(1, 9)
        self.is_target = (self.current_digit == 3)

    def _next_digit(self):
        self._gen_digit()
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#0f172a"))
        cx, cy = w / 2, h / 2 - 10

        color = QColor("#f87171") if self.is_target else QColor("#e2e8f0")
        p.setFont(QFont("Segoe UI", 80, QFont.Weight.Bold))
        p.setPen(color)
        p.drawText(QRectF(cx - 100, cy - 90, 200, 180),
                   Qt.AlignmentFlag.AlignCenter, str(self.current_digit))

        p.setFont(QFont("Segoe UI", 12))
        p.setPen(QColor("#94a3b8"))
        p.drawText(QRectF(0, h - 55, w, 40), Qt.AlignmentFlag.AlignCenter,
                   "Press SPACE for every number — EXCEPT when you see 3")


class EyeBlinkVisual(QWidget):
    """Guided eye-blink artifact capture — prompts user to blink on cue."""
    def __init__(self):
        super().__init__()
        self.setMinimumHeight(300)
        self.frame = 0
        self.blink_prompt = False
        self._prompt_timer = QTimer()
        self._prompt_timer.timeout.connect(self._toggle_prompt)
        self._prompt_timer.start(3000)
        self._paint_timer = QTimer()
        self._paint_timer.timeout.connect(self._tick)
        self._paint_timer.start(50)

    def _tick(self):
        self.frame += 1
        self.update()

    def _toggle_prompt(self):
        self.blink_prompt = not self.blink_prompt
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        w, h = self.width(), self.height()
        p.fillRect(0, 0, w, h, QColor("#0f172a"))
        cx, cy = w / 2, h / 2 - 20

        if self.blink_prompt:
            text = "BLINK NOW"
            color = QColor("#facc15")
            r = 90
        else:
            text = "Hold still — eyes open"
            color = QColor("#60a5fa")
            r = 70

        glow = QRadialGradient(QPointF(cx, cy), r + 40)
        glow.setColorAt(0, QColor(color.red(), color.green(), color.blue(), 60))
        glow.setColorAt(1, QColor(color.red(), color.green(), color.blue(), 0))
        p.setBrush(QBrush(glow))
        p.setPen(Qt.PenStyle.NoPen)
        p.drawEllipse(QPointF(cx, cy), r + 40, r + 40)

        p.setFont(QFont("Segoe UI", 22, QFont.Weight.Bold))
        p.setPen(color)
        p.drawText(QRectF(cx - 130, cy - 25, 260, 50),
                   Qt.AlignmentFlag.AlignCenter, text)

        p.setFont(QFont("Segoe UI", 12))
        p.setPen(QColor("#94a3b8"))
        p.drawText(QRectF(0, h - 55, w, 40), Qt.AlignmentFlag.AlignCenter,
                   "Used to record blink artifact pattern for cleaning EEG data")
def make_visual(protocol_name):
    n = protocol_name.lower()
    if "calibrat" in n:
        return CalibrationVisual()
    if "sart" in n:
        return SARTVisual()
    if "blink" in n:
        return EyeBlinkVisual()
    if "trataka" in n:
        return TratakaVisual()
    if "inhale" in n or "exhale" in n:
        return BreathingVisual("inhale_exhale")
    if "box" in n:
        return BreathingVisual("box")
    if "medit" in n:
        return MeditationVisual()
    if "arithm" in n or "math" in n:
        return ArithmeticVisual()
    if "eyes open" in n:
        return EyesVisual(open_eyes=True)
    if "eyes closed" in n:
        return EyesVisual(open_eyes=False)
    if "video" in n:
        return VideoVisual()
    return GenericVisual("Stay focused and relaxed", "#60a5fa")

def _readings_from_full_parameters(full_parameters):
    """Converts the saved session parameter snapshot into the same shape
    generate_report expects, so the PDF reflects THIS session's actual
    recorded data — not whatever the live engine shows at click time."""
    if not full_parameters:
        return None

    band_map = {
        "Delta Power": "delta", "Theta Power": "theta", "Alpha Power": "alpha",
        "Beta Power": "beta", "Gamma Power": "gamma",
    }
    bp_raw = full_parameters.get("band_power", {})
    bp = {band_map[k]: v for k, v in bp_raw.items() if k in band_map}
    if not bp:
        return None
    total = sum(bp.values()) or 1
    bandpower_pct = {k: round((v / total) * 100, 1) for k, v in bp.items()}

    percent_params = dict(full_parameters.get("cognitive", {}))
    numeric_params = {k: f"{v}" for k, v in full_parameters.get("ratios", {}).items()}

    return {
        "source": "This Session (Recorded)",
        "bandpower": bandpower_pct,
        "raw_bandpower": {k: round(v, 2) for k, v in bp.items()},
        "percent_params": percent_params,
        "numeric_params": numeric_params,
        "channel_used": 0,
    }
# ── Session Runner ────────────────────────────────────────────────────────────

class SessionRunner(QWidget):
    def __init__(self, engine, username, on_back_callback):
        super().__init__()
        self.engine = engine
        self.username = username
        self.on_back = on_back_callback

        self.protocol_name = ""
        self.protocol_duration = 300
        self.protocol_cue = ""

        self.calibration_done = False
        self.calibration_iapf = None
        self.last_raw_csv_path = ""
        self.last_raw_edf_path = ""
        self.active = False
        self.elapsed = 0
        self.start_time = None
        self.sessions_data = []
        self.last_session_id = None
        self.visual_widget = None
        self.cal_elapsed = 0
        self.cal_active = False
        self.is_calibration_run = False

        self._tick_timer = QTimer()
        self._tick_timer.timeout.connect(self._tick)
        self._build()

    def _build(self):
        outer = QVBoxLayout(self)
        outer.setSpacing(10)
        outer.setContentsMargins(16, 10, 16, 10)

        top = QHBoxLayout()
        self.back_btn = QPushButton("← Back")
        self.back_btn.setFixedWidth(90)
        self.back_btn.clicked.connect(self._go_back)
        self.proto_title = QLabel("")
        self.proto_title.setObjectName("title")
        top.addWidget(self.back_btn)
        top.addWidget(self.proto_title)
        top.addStretch()
        outer.addLayout(top)

        self.headset_label = QLabel("● Demo Mode")
        self.headset_label.setStyleSheet("color:#facc15; font-size:12px; font-weight:bold;")
        outer.addWidget(self.headset_label)

        self.visual_container = QVBoxLayout()
        outer.addLayout(self.visual_container, stretch=1)

        # Calibration strip
        from PyQt6.QtWidgets import QFrame
        cal_frame = QFrame()
        cal_frame.setStyleSheet("background:#1e293b; border-radius:8px;")
        cal_lay = QHBoxLayout(cal_frame)
        cal_lay.setContentsMargins(10, 6, 10, 6)
        self.cal_btn = QPushButton("🧪 Calibrate (30s baseline)")
        self.cal_btn.setFixedWidth(210)
        self.cal_btn.clicked.connect(self.start_calibration)
        self.cal_bar = QProgressBar()
        self.cal_bar.setRange(0, 30)
        self.cal_bar.setValue(0)
        self.cal_bar.setFixedWidth(140)
        self.cal_bar.setStyleSheet("""
            QProgressBar{background:#0f172a;border-radius:5px;color:#e2e8f0;}
            QProgressBar::chunk{background:#34d399;border-radius:5px;}
        """)
        self.cal_status = QLabel("Run calibration before session")
        self.cal_status.setStyleSheet("color:#f87171; font-size:12px;")
        cal_lay.addWidget(self.cal_btn)
        cal_lay.addWidget(self.cal_bar)
        cal_lay.addWidget(self.cal_status)
        cal_lay.addStretch()
        outer.addWidget(cal_frame)

        # Controls
        ctrl = QHBoxLayout()
        self.start_btn = QPushButton("▶ Start Session")
        self.start_btn.clicked.connect(self.start_session)
        self.stop_btn = QPushButton("■ Stop")
        self.stop_btn.setObjectName("stop")
        self.stop_btn.clicked.connect(self.stop_session)
        self.stop_btn.setEnabled(False)
        self.timer_label = QLabel("00:00")
        self.timer_label.setStyleSheet(
            "font-size:22px; font-weight:bold; color:#34d399;")
        self.prog_bar = QProgressBar()
        self.prog_bar.setRange(0, 100)
        self.prog_bar.setValue(0)
        self.prog_bar.setStyleSheet("""
            QProgressBar{background:#0f172a;border-radius:6px;color:#e2e8f0;}
            QProgressBar::chunk{background:#2563eb;border-radius:6px;}
        """)
        ctrl.addWidget(self.start_btn)
        ctrl.addWidget(self.stop_btn)
        ctrl.addWidget(self.timer_label)
        ctrl.addWidget(self.prog_bar, stretch=1)
        outer.addLayout(ctrl)

        self.status_label = QLabel("Press ▶ Start when ready.")
        self.status_label.setStyleSheet("color:#94a3b8; font-size:12px;")
        outer.addWidget(self.status_label)

        # ── Download buttons — ALL created first, then hidden ──
        self.download_btn = QPushButton("⬇ Download Session Report")
        self.download_btn.clicked.connect(self.download_report)
        self.download_btn.hide()                          # ← hide AFTER creation
        outer.addWidget(self.download_btn)

        self.download_csv_btn = QPushButton("⬇ Download Raw EEG CSV (this session)")
        self.download_csv_btn.clicked.connect(self.download_raw_csv)
        self.download_csv_btn.hide()                      # ← hide AFTER creation
        outer.addWidget(self.download_csv_btn)

        self.download_edf_btn = QPushButton("⬇ Download Raw EEG EDF (this session)")
        self.download_edf_btn.clicked.connect(self.download_raw_edf)
        self.download_edf_btn.hide()                      # ← hide AFTER creation
        outer.addWidget(self.download_edf_btn)

    def load_protocol(self, name, duration, cue):
        self.protocol_name = name
        self.protocol_duration = duration
        self.protocol_cue = cue
        self.proto_title.setText(name)
        self.elapsed = 0
        self.active = False
        self.cal_elapsed = 0
        self.cal_active = False
        self.is_calibration_run = False
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        self.download_btn.hide()
        self.timer_label.setText("00:00")
        self.prog_bar.setValue(0)
        self.cal_bar.setValue(0)

        # Restore calibration status correctly
        if self.calibration_done:
            self.cal_status.setText("✓ Calibration done — baseline recorded")
            self.cal_status.setStyleSheet("color:#34d399; font-size:12px;")
        else:
            self.cal_status.setText("Run calibration before session")
            self.cal_status.setStyleSheet("color:#f87171; font-size:12px;")

        self.status_label.setText("Press ▶ Start when ready.")

        if self.visual_widget:
            self.visual_container.removeWidget(self.visual_widget)
            if hasattr(self.visual_widget, '_timer'):
                self.visual_widget._timer.stop()
            if hasattr(self.visual_widget, '_problem_timer'):
                self.visual_widget._problem_timer.stop()
            self.visual_widget.deleteLater()

        self.visual_widget = make_visual(name)
        self.visual_container.addWidget(self.visual_widget)

        live = self.engine.is_connected() and self.engine.mode == "live"
        if live:
            self.headset_label.setText("✓ Headset connected — live recording")
            self.headset_label.setStyleSheet("color:#34d399; font-size:12px; font-weight:bold;")
        else:
            self.headset_label.setText("● Demo Mode — connect headset on Home")
            self.headset_label.setStyleSheet("color:#facc15; font-size:12px; font-weight:bold;")

    def start_calibration(self):
        if self.active:
            return
        self.engine.start_recording()
        self.cal_active = True
        self.cal_elapsed = 0
        self.cal_bar.setValue(0)
        self.cal_btn.setEnabled(False)
        self.cal_status.setText("🔴 Calibrating — Eyes open, stay relaxed...")
        self.cal_status.setStyleSheet("color:#facc15; font-size:12px;")
        self._say("Calibration starting. Open your eyes and stay relaxed.")
        if not self._tick_timer.isActive():
            self._tick_timer.start(1000)

    def start_session(self):
        # KEY FIX: only warn, never block — calibration_done flag respected
        if not self.calibration_done:
            reply = QMessageBox.question(
                self, "Calibration Recommended",
                "Calibration not done yet. It's recommended before recording.\n\n"
                "Start session anyway?",
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
            )
            if reply == QMessageBox.StandardButton.No:
                return

        from datetime import datetime
        self.engine.start_recording()
        self.active = True
        self.is_calibration_run = False
        self.elapsed = 0
        self.start_time = datetime.now()
        self.start_btn.setEnabled(False)
        self.stop_btn.setEnabled(True)
        self.download_btn.hide()
        self.prog_bar.setRange(0, self.protocol_duration)
        self.prog_bar.setValue(0)
        self._update_timer(0)
        self.status_label.setText(f"🔴 Recording: {self.protocol_name}")
        self._say(self.protocol_cue)
        if not self._tick_timer.isActive():
            self._tick_timer.start(1000)

    def stop_session(self):
        if not self.active:
            return
        self.active = False
        self.start_btn.setEnabled(True)
        self.stop_btn.setEnabled(False)
        if not self.cal_active:
            self._tick_timer.stop()

        raw_data = self.engine.stop_recording()
        csv_path = ""
        params_snapshot = {}

        if raw_data is not None and raw_data.shape[1] > int(self.engine.sfreq * 2):
            filtered = self.engine.preprocess_for_export(raw_data, self.engine.sfreq)
            safe_proto = self.protocol_name.replace(" ", "_")
            fname_stamp = self.start_time.strftime("%Y-%m-%d_%H-%M-%S")
            csv_path = os.path.join(
                SESSION_DATA_DIR, f"{self.username}_{safe_proto}_{fname_stamp}_raw.csv"
            )
            edf_path = os.path.join(
                SESSION_DATA_DIR, f"{self.username}_{safe_proto}_{fname_stamp}_raw.edf"
            )
            try:
                self.engine.export_raw_csv(csv_path, filtered, self.engine.channels, self.engine.sfreq)
                params_snapshot = self.engine.compute_parameters_from_data(filtered, self.engine.sfreq) or {}
            except Exception as e:
                print(f"[CSV EXPORT ERROR]: {e}")
                csv_path = ""
                params_snapshot = {}

            try:
                self.engine.export_raw_edf(edf_path, filtered, self.engine.channels, self.engine.sfreq)
            except Exception as e:
                print(f"[EDF EXPORT ERROR]: {e}")
                edf_path = ""
        else:
            edf_path = ""

        self.last_raw_csv_path = csv_path
        self.last_raw_edf_path = edf_path

        date_str = self.start_time.strftime("%Y-%m-%d %H:%M")
        add_session(
            self.username, self.protocol_name, date_str, "", "",
            iapf=self.calibration_iapf,
            raw_csv_path=csv_path,
            duration_secs=self.elapsed,
            params_json=json.dumps(params_snapshot),
        )
        self.status_label.setText(f"✓ Complete: {self.protocol_name} at {date_str}")
        self._say("Session complete.")

        sessions = get_user_sessions(self.username)
        self.sessions_data = sessions
        if sessions:
            self.last_session_id = sessions[0][0]
        self.download_btn.show()
        if self.last_raw_csv_path:
            self.download_csv_btn.show()
        else:
            self.download_csv_btn.hide()
        if self.last_raw_edf_path:
            self.download_edf_btn.show()
        else:
            self.download_edf_btn.hide()

    def _tick(self):
        if self.cal_active:
            self.cal_elapsed += 1
            self.cal_bar.setValue(self.cal_elapsed)
            remaining = 30 - self.cal_elapsed
            self.cal_status.setText(f"🔴 Calibrating — {remaining}s remaining")
            if self.cal_elapsed >= 30:
                self.cal_active = False
                self.calibration_done = True

                cal_data = self.engine.stop_recording()
                if cal_data is not None:
                    params = self.engine.compute_parameters_from_data(cal_data, self.engine.sfreq)
                    iapf = params["spectral"]["IAPF"] if params else None
                    self.calibration_iapf = iapf
                    if iapf:
                        try:
                            update_user_baseline_iapf(self.username, iapf)
                        except Exception:
                            pass
                        self.cal_status.setText(f"✓ Calibration done — IAPF {iapf} Hz (your baseline saved)")
                    else:
                        self.cal_status.setText("✓ Calibration done — baseline recorded")
                else:
                    self.cal_status.setText("✓ Calibration done — baseline recorded")

                self.cal_btn.setEnabled(True)
                self.cal_bar.setValue(30)
                self.cal_status.setStyleSheet("color:#34d399; font-size:12px;")
                self._say("Calibration complete. You may now start the session.")
                if not self.active:
                    self._tick_timer.stop()

        if self.active:
            self.elapsed += 1
            self.prog_bar.setValue(self.elapsed)
            self._update_timer(self.elapsed)
            half = self.protocol_duration // 2
            if self.elapsed == half:
                self._say("Halfway through. Keep going.")
            if self.elapsed == self.protocol_duration - 10:
                self._say("Ten seconds remaining.")
            if self.elapsed >= self.protocol_duration:
                self.stop_session()

    def _update_timer(self, secs):
        m, s = divmod(secs, 60)
        self.timer_label.setText(f"{m:02d}:{s:02d}")

    def _say(self, text):
        try:
            _speech_queue.put(text)
        except Exception:
            pass

    def _go_back(self):
        if self.active:
            self.stop_session()
        if self._tick_timer.isActive():
            self._tick_timer.stop()
        if self.visual_widget and hasattr(self.visual_widget, '_timer'):
            self.visual_widget._timer.stop()
        self.on_back()
    def download_report(self):
        if not self.last_session_id or not self.sessions_data:
            QMessageBox.information(self, "No Session", "No session to report.")
            return

        session = next((s for s in self.sessions_data
                        if s[0] == self.last_session_id), None)
        if not session:
            return
        _, protocol, date, _, _, iapf, raw_csv_path, duration_secs, params_json = session

        save_path, _ = QFileDialog.getSaveFileName(
            self, "Save Report",
            f"EEG_Report_{protocol.replace(' ', '_')}_{date.replace(':', '-').replace(' ', '_')}.pdf",
            "PDF Files (*.pdf)"
        )
        if not save_path:
            return

        try:
            from eeg.readings import get_current_readings
            from eeg.report_generator import generate_report
            from database.database import get_user_baseline_iapf

            try:
                full_parameters = json.loads(params_json) if params_json else None
            except Exception:
                full_parameters = None

            # KEY FIX: build readings from the SAVED session data, not live engine
            readings = _readings_from_full_parameters(full_parameters)
            if readings is None:
                readings = get_current_readings(self.engine)  # fallback only if nothing saved

            baseline_iapf = get_user_baseline_iapf(self.username)

            generate_report(
                save_path=save_path,
                username=self.username,
                full_name=getattr(self, "full_name", self.username),
                age=getattr(self, "age", None),
                gender=getattr(self, "gender", ""),
                protocol=protocol,
                date=date,
                elapsed_secs=self.elapsed,
                readings=readings,
                calibration_done=self.calibration_done,
                baseline_iapf=baseline_iapf,
                full_parameters=full_parameters,
            )
            QMessageBox.information(self, "Report Saved", f"Report saved to:\n{save_path}")
        except Exception as e:
            QMessageBox.critical(self, "Report Error", str(e))
    def download_raw_csv(self):
        if not self.last_raw_csv_path or not os.path.exists(self.last_raw_csv_path):
            QMessageBox.information(self, "Not Available",
                                    "Raw CSV not found — session may have been too short "
                                    "or was run in File mode (recording only works in Live/Demo).")
            return
        dest, _ = QFileDialog.getSaveFileName(
            self, "Save Raw EEG CSV",
            os.path.basename(self.last_raw_csv_path), "CSV Files (*.csv)"
        )
        if dest:
            import shutil
            shutil.copy(self.last_raw_csv_path, dest)
            QMessageBox.information(self, "Saved", f"Raw CSV saved to:\n{dest}")
    def download_raw_edf(self):
        if not self.last_raw_edf_path or not os.path.exists(self.last_raw_edf_path):
            QMessageBox.information(self, "Not Available",
                                    "Raw EDF not found. Make sure pyedflib is installed:\n"
                                    "pip install pyedflib")
            return
        dest, _ = QFileDialog.getSaveFileName(
            self, "Save Raw EEG EDF",
            os.path.basename(self.last_raw_edf_path), "EDF Files (*.edf)"
        )
        if dest:
            import shutil
            shutil.copy(self.last_raw_edf_path, dest)
            QMessageBox.information(self, "Saved", f"Raw EDF saved to:\n{dest}")         