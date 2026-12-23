try:  # Load API keys from a local .env file when python-dotenv is installed
    from dotenv import load_dotenv

    load_dotenv()
except ImportError:
    pass

import os
import sys
import time
import datetime
import math
import random
import requests
import json
import queue
import psutil
import numpy as np
import sounddevice as sd
import speech_recognition as sr
from PyQt5 import QtWidgets, QtCore, QtGui
from PyQt5.QtMultimedia import QMediaPlayer, QMediaContent
from PyQt5.QtCore import QUrl
from gtts import gTTS
import urllib.parse
from PyQt5.QtWidgets import (
    QMainWindow, QLabel, QApplication, QTextEdit, QPushButton,
    QWidget, QHBoxLayout, QVBoxLayout, QLineEdit, QGraphicsDropShadowEffect,
    QFrame, QSizePolicy, QSpacerItem
)
from PyQt5.QtCore import (
    QThread, pyqtSignal, QByteArray, Qt, QTimer, QPropertyAnimation,
    QRect, QEasingCurve, QPoint, pyqtProperty, QSize, QRectF, QPointF
)
from PyQt5.QtGui import (
    QMovie, QPixmap, QFont, QPainter, QPen, QColor, QConicalGradient,
    QRadialGradient, QLinearGradient, QBrush, QPainterPath, QCursor
)

# Import core infrastructure
from core.event_bus import global_event_bus
from core.orchestrator import Orchestrator
from core.memory_agent import MemoryAgent
from core.routine_manager import RoutineManager
from core.security import SecurityEngine

# Import specific agent implementations
from agents.system_agent import SystemAgent
from agents.automation_agent import AutomationAgent
from agents.security_agent import SecurityAgent
from agents.file_agent import FileAgent
from agents.performance_agent import PerformanceAgent
from agents.vision_agent import VisionAgent
from agents.recovery_agent import RecoveryAgent
from agents.personal_agent import PersonalAgent
from agents.project_agent import ProjectAgent
from agents.emotional_agent import EmotionalAgent
from agents.architect_agent import ArchitectAgent
from agents.operator_agent import OperatorAgent

# Import Autonomy & Voice Connectors
from autonomy.core import AutonomyEngine
from voice.advanced_voice import AdvancedVoiceSystem

# Import Personality Engine
from personality.core import PersonalityEngine

# Import resources compiled via pyrcc5 (rec_rc.py)
import rec_rc


# ─────────────────────────────────────────────────────────────────────────────
# Design System Constants
# ─────────────────────────────────────────────────────────────────────────────
COLORS = {
    "bg_primary":       "#0a0e1a",
    "bg_secondary":     "#101828",
    "panel_bg":         "rgba(15, 23, 42, 0.88)",
    "panel_border":     "rgba(0, 229, 255, 0.35)",
    "accent_cyan":      "#00E5FF",
    "accent_purple":    "#7C3AED",
    "accent_green":     "#10B981",
    "accent_amber":     "#F59E0B",
    "accent_red":       "#EF4444",
    "text_primary":     "#F1F5F9",
    "text_secondary":   "#94A3B8",
    "text_dim":         "#475569",
    "input_bg":         "rgba(15, 23, 42, 0.92)",
    "input_border":     "rgba(0, 229, 255, 0.25)",
    "input_focus":      "rgba(0, 229, 255, 0.6)",
    "button_bg":        "rgba(0, 229, 255, 0.15)",
    "button_hover":     "rgba(0, 229, 255, 0.3)",
    "button_border":    "#00E5FF",
}

FONT_FAMILY = "'Segoe UI', 'Inter', 'Roboto', sans-serif"
FONT_MONO   = "'Cascadia Code', 'Consolas', 'Courier New', monospace"


# ─────────────────────────────────────────────────────────────────────────────
# Custom Widget: AI Face
# ─────────────────────────────────────────────────────────────────────────────
class AIFaceWidget(QWidget):
    """
    Fully custom-painted AI avatar face with:
    - Mouse-tracking pupils (follow the cursor)
    - Blinking animation (random idle blinks)
    - Eyes close / half-open when LISTENING
    - Mouth animation when SPEAKING (opens & closes like talking)
    - Pulsing outer ring (breathes cyan; white when speaking)
    """

    STATE_IDLE      = "idle"
    STATE_LISTENING = "listening"
    STATE_SPEAKING  = "speaking"

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedSize(380, 380)
        self.setAttribute(Qt.WA_TranslucentBackground, True)
        self.setMouseTracking(True)

        # ── State ──
        self._state         = self.STATE_IDLE
        self._blink_phase   = 0.0   # 0 = fully open, 1 = fully closed
        self._mouth_phase   = 0.0   # 0 = closed, 1 = fully open
        self._pulse_phase   = 0.0   # outer ring pulse [0..1]
        self._cursor_pos    = QPointF(190, 190)  # global cursor mapped to widget

        # ── Blink timer (random idle blinks) ──
        self._blink_timer = QTimer(self)
        self._blink_timer.timeout.connect(self._do_blink)
        self._schedule_next_blink()

        # ── Mouth animation timer ──
        self._mouth_timer = QTimer(self)
        self._mouth_timer.setInterval(80)
        self._mouth_timer.timeout.connect(self._animate_mouth)
        self._mouth_opening = True

        # ── Master redraw timer (30 fps) ──
        self._draw_timer = QTimer(self)
        self._draw_timer.setInterval(33)
        self._draw_timer.timeout.connect(self._tick)
        self._draw_timer.start()

        # ── Blink animation state ──
        self._blink_closing   = False
        self._blink_opening   = False
        self._blink_anim_step = 0

    # ── Public API ──
    def set_state(self, state: str):
        if state == self._state:
            return
        self._state = state
        if state == self.STATE_SPEAKING:
            self._mouth_timer.start()
        else:
            self._mouth_timer.stop()
            # Smoothly close mouth
            self._mouth_phase = 0.0
        self.update()

    # ── Internal timers ──
    def _schedule_next_blink(self):
        interval = random.randint(2500, 6000)
        QTimer.singleShot(interval, self._start_blink)

    def _start_blink(self):
        if self._state != self.STATE_IDLE:
            self._schedule_next_blink()
            return
        self._blink_closing   = True
        self._blink_opening   = False
        self._blink_anim_step = 0
        self._do_blink()

    def _do_blink(self):
        if self._blink_closing:
            self._blink_anim_step += 1
            self._blink_phase = min(1.0, self._blink_anim_step / 5.0)
            if self._blink_anim_step >= 5:
                self._blink_closing = False
                self._blink_opening = True
                self._blink_anim_step = 0
            QTimer.singleShot(30, self._do_blink)
        elif self._blink_opening:
            self._blink_anim_step += 1
            self._blink_phase = max(0.0, 1.0 - self._blink_anim_step / 5.0)
            if self._blink_anim_step >= 5:
                self._blink_opening = False
                self._blink_phase   = 0.0
                self._schedule_next_blink()
            else:
                QTimer.singleShot(30, self._do_blink)
        self.update()

    def _animate_mouth(self):
        speed = 0.18
        if self._mouth_opening:
            self._mouth_phase += speed
            if self._mouth_phase >= 1.0:
                self._mouth_phase   = 1.0
                self._mouth_opening = False
        else:
            self._mouth_phase -= speed
            if self._mouth_phase <= 0.0:
                self._mouth_phase   = 0.0
                self._mouth_opening = True
        self.update()

    def _tick(self):
        # Pulse ring
        self._pulse_phase = (self._pulse_phase + 0.04) % (2 * math.pi)
        # Track global cursor
        gpos = QCursor.pos()
        lpos = self.mapFromGlobal(gpos)
        self._cursor_pos = QPointF(lpos.x(), lpos.y())
        self.update()

    # ── Paint ──
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing, True)
        p.setRenderHint(QPainter.SmoothPixmapTransform, True)

        w, h = self.width(), self.height()
        cx, cy = w / 2, h / 2
        face_r = w * 0.40          # face circle radius
        pulse  = math.sin(self._pulse_phase)

        # ── Outer pulsing ring ──
        ring_alpha = int(60 + 40 * pulse)
        ring_width = 3 + pulse * 1.5
        if self._state == self.STATE_SPEAKING:
            ring_col = QColor(255, 255, 255, ring_alpha + 60)
        elif self._state == self.STATE_LISTENING:
            ring_col = QColor(124, 58, 237, ring_alpha + 40)
        else:
            ring_col = QColor(0, 229, 255, ring_alpha)

        ring_pen = QPen(ring_col, ring_width)
        p.setPen(ring_pen)
        p.setBrush(Qt.NoBrush)
        offset = 14 + 4 * pulse
        p.drawEllipse(QRectF(cx - face_r - offset, cy - face_r - offset,
                             (face_r + offset) * 2, (face_r + offset) * 2))

        # Second decorative ring (thinner)
        p.setPen(QPen(QColor(0, 229, 255, 30), 1))
        p.drawEllipse(QRectF(cx - face_r - 6, cy - face_r - 6,
                             (face_r + 6) * 2, (face_r + 6) * 2))

        # ── Face background ──
        face_grad = QRadialGradient(cx, cy - face_r * 0.2, face_r)
        face_grad.setColorAt(0.0, QColor(22, 36, 71))
        face_grad.setColorAt(0.6, QColor(12, 20, 44))
        face_grad.setColorAt(1.0, QColor(6, 12, 28))
        p.setPen(Qt.NoPen)
        p.setBrush(QBrush(face_grad))
        p.drawEllipse(QRectF(cx - face_r, cy - face_r, face_r * 2, face_r * 2))

        # ── Face inner glow ──
        inner_glow = QRadialGradient(cx, cy + face_r * 0.3, face_r * 0.7)
        inner_glow.setColorAt(0.0, QColor(0, 229, 255, 0))
        inner_glow.setColorAt(1.0, QColor(0, 229, 255, 20 + int(15 * pulse)))
        p.setBrush(QBrush(inner_glow))
        p.drawEllipse(QRectF(cx - face_r, cy - face_r, face_r * 2, face_r * 2))

        # ── Clip everything to the face circle ──
        face_path = QPainterPath()
        face_path.addEllipse(QRectF(cx - face_r, cy - face_r, face_r * 2, face_r * 2))
        p.setClipPath(face_path)

        # ── Pupil tracking setup ──
        # Vector from face center to cursor, clamped within face
        dx = self._cursor_pos.x() - cx
        dy = self._cursor_pos.y() - cy
        dist = math.hypot(dx, dy)
        max_pupil_travel = face_r * 0.22
        if dist > 1:
            nx = dx / dist
            ny = dy / dist
        else:
            nx, ny = 0.0, 0.0
        travel = min(dist * 0.12, max_pupil_travel)
        pupil_offset_x = nx * travel
        pupil_offset_y = ny * travel

        # ── Eyes ──
        eye_y      = cy - face_r * 0.15
        eye_sep    = face_r * 0.38
        eye_rx     = face_r * 0.19   # eye half-width
        eye_ry     = face_r * 0.22   # eye half-height (open)

        # Blink / listen eye-open ratio
        if self._state == self.STATE_LISTENING:
            open_ratio = 0.35
        else:
            open_ratio = max(0.05, 1.0 - self._blink_phase)

        for side in (-1, 1):
            ex = cx + side * eye_sep

            # ── Eye white (sclera) ──
            sclera_path = QPainterPath()
            ery_open = eye_ry * open_ratio
            sclera_path.addEllipse(QRectF(ex - eye_rx, eye_y - ery_open, eye_rx * 2, ery_open * 2))
            p.setClipPath(face_path)
            sclera_path2 = QPainterPath()
            sclera_path2.addEllipse(QRectF(cx - face_r, cy - face_r, face_r * 2, face_r * 2))
            p.setClipPath(sclera_path2)

            # Sclera gradient
            sclera_grad = QRadialGradient(ex, eye_y, eye_rx)
            sclera_grad.setColorAt(0.0, QColor(220, 240, 255))
            sclera_grad.setColorAt(1.0, QColor(160, 200, 240))
            p.setPen(Qt.NoPen)
            p.setBrush(QBrush(sclera_grad))

            # Draw eye white clipped to open ratio
            eye_clip = QPainterPath()
            eye_clip.addEllipse(QRectF(ex - eye_rx, eye_y - ery_open,
                                       eye_rx * 2, ery_open * 2))
            total_clip = QPainterPath()
            total_clip.addEllipse(QRectF(cx - face_r, cy - face_r, face_r * 2, face_r * 2))
            p.setClipPath(eye_clip.intersected(total_clip))
            p.drawEllipse(QRectF(ex - eye_rx, eye_y - ery_open, eye_rx * 2, ery_open * 2))

            # ── Iris ──
            iris_r = eye_rx * 0.70 * open_ratio
            iris_cx = ex + pupil_offset_x * 0.6
            iris_cy = eye_y + pupil_offset_y * 0.4

            iris_grad = QRadialGradient(iris_cx - iris_r * 0.2, iris_cy - iris_r * 0.2, iris_r)
            iris_grad.setColorAt(0.0, QColor(0, 200, 255))
            iris_grad.setColorAt(0.5, QColor(0, 120, 200))
            iris_grad.setColorAt(1.0, QColor(0, 60, 120))
            p.setBrush(QBrush(iris_grad))

            iris_clip = QPainterPath()
            iris_clip.addEllipse(QRectF(iris_cx - iris_r, iris_cy - iris_r, iris_r * 2, iris_r * 2))
            p.setClipPath(iris_clip.intersected(eye_clip).intersected(total_clip))
            p.drawEllipse(QRectF(iris_cx - iris_r, iris_cy - iris_r, iris_r * 2, iris_r * 2))

            # ── Pupil ──
            pupil_r  = iris_r * 0.52
            pupil_cx = iris_cx + pupil_offset_x * 0.3
            pupil_cy = iris_cy + pupil_offset_y * 0.3

            pupil_clip = QPainterPath()
            pupil_clip.addEllipse(QRectF(pupil_cx - pupil_r, pupil_cy - pupil_r,
                                         pupil_r * 2, pupil_r * 2))
            p.setClipPath(pupil_clip.intersected(iris_clip).intersected(eye_clip).intersected(total_clip))
            p.setBrush(QColor(5, 8, 20))
            p.drawEllipse(QRectF(pupil_cx - pupil_r, pupil_cy - pupil_r,
                                 pupil_r * 2, pupil_r * 2))

            # ── Catchlight (specular) ──
            spec_r = pupil_r * 0.35
            p.setBrush(QColor(255, 255, 255, 200))
            spec_clip = QPainterPath()
            spec_clip.addEllipse(QRectF(pupil_cx - spec_r * 1.5,
                                        pupil_cy - spec_r * 1.5,
                                        spec_r * 2, spec_r * 2))
            p.setClipPath(spec_clip.intersected(total_clip))
            p.drawEllipse(QRectF(pupil_cx - spec_r * 1.5,
                                 pupil_cy - spec_r * 1.5,
                                 spec_r * 2, spec_r * 2))

            # ── Eyelid (upper lid closing over eye) ──
            if open_ratio < 0.98:
                lid_close = 1.0 - open_ratio
                lid_h     = ery_open * 2 * lid_close + eye_rx * 0.1
                p.setClipPath(total_clip)
                lid_grad = QLinearGradient(ex, eye_y - ery_open,
                                           ex, eye_y - ery_open + lid_h)
                lid_grad.setColorAt(0.0, QColor(14, 22, 50))
                lid_grad.setColorAt(1.0, QColor(8, 14, 34, 180))
                p.setBrush(QBrush(lid_grad))
                p.setPen(Qt.NoPen)
                p.drawRect(QRectF(ex - eye_rx * 1.1, eye_y - ery_open,
                                  eye_rx * 2.2, lid_h))

        # ── Reset clip to face ──
        p.setClipPath(face_path)

        # ── Nose (subtle triangle / ridge) ──
        nose_cx  = cx
        nose_top = cy + face_r * 0.10
        nose_bot = cy + face_r * 0.30
        nose_w   = face_r * 0.07
        p.setPen(QPen(QColor(0, 200, 255, 50), 1.5))
        p.setBrush(Qt.NoBrush)
        p.drawLine(QPointF(nose_cx, nose_top),
                   QPointF(nose_cx - nose_w, nose_bot))
        p.drawLine(QPointF(nose_cx, nose_top),
                   QPointF(nose_cx + nose_w, nose_bot))
        p.drawArc(QRectF(nose_cx - nose_w, nose_bot - nose_w * 0.5,
                         nose_w * 2, nose_w), 0, -180 * 16)

        # ── Mouth ──
        mouth_cx   = cx
        mouth_cy   = cy + face_r * 0.52
        mouth_w    = face_r * 0.40
        # Height grows with mouth_phase (speaking)
        mouth_h_base = face_r * 0.04
        mouth_h_open = face_r * 0.16
        mouth_h      = mouth_h_base + (mouth_h_open - mouth_h_base) * self._mouth_phase

        mouth_col = QColor(0, 229, 255, 180) if self._state == self.STATE_SPEAKING else QColor(0, 200, 255, 100)

        if self._mouth_phase < 0.05:
            # Simple line (closed mouth)
            p.setPen(QPen(mouth_col, 2, Qt.SolidLine, Qt.RoundCap))
            p.setBrush(Qt.NoBrush)
            p.drawLine(QPointF(mouth_cx - mouth_w, mouth_cy),
                       QPointF(mouth_cx + mouth_w, mouth_cy))
        else:
            # Open mouth oval
            mouth_rect = QRectF(mouth_cx - mouth_w, mouth_cy - mouth_h * 0.5,
                                mouth_w * 2, mouth_h)
            # Dark inside
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(4, 8, 20))
            p.drawEllipse(mouth_rect)
            # Glowing lip outline
            p.setPen(QPen(mouth_col, 2))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(mouth_rect)
            # Teeth line
            if self._mouth_phase > 0.3:
                p.setPen(QPen(QColor(200, 230, 255, 120), 1))
                teeth_y = mouth_cy - mouth_h * 0.1
                p.drawLine(QPointF(mouth_cx - mouth_w * 0.6, teeth_y),
                           QPointF(mouth_cx + mouth_w * 0.6, teeth_y))

        # ── Cheek glow (decorative) ──
        for side in (-1, 1):
            cheek_x = cx + side * face_r * 0.52
            cheek_y = cy + face_r * 0.18
            cheek_r = face_r * 0.18
            cheek_g = QRadialGradient(cheek_x, cheek_y, cheek_r)
            cheek_g.setColorAt(0.0, QColor(0, 200, 255, 25))
            cheek_g.setColorAt(1.0, QColor(0, 200, 255, 0))
            p.setBrush(QBrush(cheek_g))
            p.setPen(Qt.NoPen)
            p.drawEllipse(QRectF(cheek_x - cheek_r, cheek_y - cheek_r,
                                 cheek_r * 2, cheek_r * 2))

        # ── Circuit / tech line overlays ──
        p.setClipPath(face_path)
        p.setPen(QPen(QColor(0, 229, 255, 18), 1))
        for i in range(6):
            angle = math.radians(i * 60 + 30)
            x1 = cx + math.cos(angle) * face_r * 0.55
            y1 = cy + math.sin(angle) * face_r * 0.55
            x2 = cx + math.cos(angle) * face_r * 0.95
            y2 = cy + math.sin(angle) * face_r * 0.95
            p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

        p.end()


# ─────────────────────────────────────────────────────────────────────────────
# Custom Widget: Circular Gauge
# ─────────────────────────────────────────────────────────────────────────────
class CircularGauge(QWidget):
    """
    Custom-painted circular arc gauge for system metrics.
    Draws a background arc track and a filled arc whose color shifts
    green → amber → red based on value.
    """
    def __init__(self, label: str = "CPU", parent=None):
        super().__init__(parent)
        self._value = 0.0
        self._label = label
        self.setMinimumSize(130, 150)
        self.setMaximumSize(160, 175)

    def set_value(self, val: float):
        self._value = max(0.0, min(100.0, val))
        self.update()

    def paintEvent(self, event):
        painter = QPainter(self)
        painter.setRenderHint(QPainter.Antialiasing, True)

        w = self.width()
        h = self.height()
        side = min(w, h - 25)
        radius = side * 0.42
        cx = w / 2
        cy = (h - 25) / 2 + 5
        pen_width = 10

        rect = QRectF(cx - radius, cy - radius, radius * 2, radius * 2)

        # Background track arc
        start_angle = -225 * 16
        span_angle  = 270 * 16
        track_pen = QPen(QColor(30, 41, 59), pen_width, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(track_pen)
        painter.drawArc(rect, start_angle, span_angle)

        # Value arc color: gradient green → amber → red
        pct = self._value / 100.0
        if pct < 0.5:
            r = int(16  + (245 - 16)  * (pct / 0.5))
            g = int(185 + (158 - 185) * (pct / 0.5))
            b = int(129 + (11  - 129) * (pct / 0.5))
        else:
            r = int(245 + (239 - 245) * ((pct - 0.5) / 0.5))
            g = int(158 + (68  - 158) * ((pct - 0.5) / 0.5))
            b = int(11  + (68  - 11)  * ((pct - 0.5) / 0.5))

        arc_color   = QColor(r, g, b)
        value_span  = int(270 * pct) * 16
        value_pen   = QPen(arc_color, pen_width, Qt.SolidLine, Qt.RoundCap)
        painter.setPen(value_pen)
        painter.drawArc(rect, start_angle, value_span)

        # Center percentage text
        painter.setPen(QColor(COLORS["text_primary"]))
        painter.setFont(QFont("Segoe UI", 18, QFont.Bold))
        painter.drawText(rect, Qt.AlignCenter, f"{self._value:.0f}%")

        # Label below
        painter.setPen(QColor(COLORS["text_secondary"]))
        painter.setFont(QFont("Segoe UI", 9, QFont.Normal))
        painter.drawText(QRectF(0, h - 22, w, 20), Qt.AlignCenter, self._label.upper())

        painter.end()


# ─────────────────────────────────────────────────────────────────────────────
# Custom Widget: Glow Push Button
# ─────────────────────────────────────────────────────────────────────────────
class GlowButton(QPushButton):
    """Capsule-shaped button with glow hover effect."""
    def __init__(self, text: str = "Submit", parent=None):
        super().__init__(text, parent)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(48)
        self.setMinimumWidth(140)
        self.setFont(QFont("Segoe UI", 12, QFont.Bold))
        self.setStyleSheet(f"""
            QPushButton {{
                background-color: {COLORS['button_bg']};
                color: {COLORS['accent_cyan']};
                border: 2px solid {COLORS['button_border']};
                border-radius: 24px;
                padding: 8px 28px;
                font-weight: bold;
                letter-spacing: 1px;
            }}
            QPushButton:hover {{
                background-color: {COLORS['button_hover']};
                color: #FFFFFF;
                border-color: #FFFFFF;
            }}
            QPushButton:pressed {{
                background-color: rgba(0, 229, 255, 0.5);
                border-color: {COLORS['accent_cyan']};
            }}
        """)
        glow = QGraphicsDropShadowEffect(self)
        glow.setBlurRadius(25)
        glow.setColor(QColor(0, 229, 255, 80))
        glow.setOffset(0, 0)
        self.setGraphicsEffect(glow)


# ─────────────────────────────────────────────────────────────────────────────
# Toast Popup with Slide-In Animation
# ─────────────────────────────────────────────────────────────────────────────
class ToastPopup(QLabel):
    """Futuristic self-dismissing notification popup with slide-in animation."""
    def __init__(self, parent, message: str, bg_color: str = "rgba(6, 17, 33, 0.92)"):
        super().__init__(parent)
        self.setText(f"  ⬡  {message}")
        self.setFixedHeight(52)
        self.setMinimumWidth(380)
        self.adjustSize()
        final_width = max(420, self.sizeHint().width() + 40)
        self.setFixedWidth(final_width)

        self.setStyleSheet(f"""
            QLabel {{
                background-color: {bg_color};
                color: #FFFFFF;
                border: 1px solid rgba(0, 229, 255, 0.5);
                border-left: 4px solid {COLORS['accent_cyan']};
                border-radius: 8px;
                font-family: {FONT_FAMILY};
                font-size: 11pt;
                font-weight: 600;
                padding: 10px 18px;
            }}
        """)
        self.setAlignment(Qt.AlignVCenter | Qt.AlignLeft)

        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(30)
        shadow.setColor(QColor(0, 0, 0, 120))
        shadow.setOffset(0, 4)
        self.setGraphicsEffect(shadow)

        parent_w = parent.width() if parent else 1920
        target_x = parent_w - final_width - 30
        start_x  = parent_w + 20
        y_pos    = 30

        self.setGeometry(start_x, y_pos, final_width, 52)
        self.show()

        self._anim = QPropertyAnimation(self, b"pos")
        self._anim.setDuration(400)
        self._anim.setStartValue(QPoint(start_x, y_pos))
        self._anim.setEndValue(QPoint(target_x, y_pos))
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.start()

        QTimer.singleShot(4000, self._dismiss)

    def _dismiss(self):
        try:
            parent_w = self.parent().width() if self.parent() else 1920
            anim = QPropertyAnimation(self, b"pos")
            anim.setDuration(350)
            anim.setStartValue(self.pos())
            anim.setEndValue(QPoint(parent_w + 20, self.pos().y()))
            anim.setEasingCurve(QEasingCurve.InCubic)
            anim.finished.connect(self.close)
            anim.start()
            self._dismiss_anim = anim
        except RuntimeError:
            pass


_local_whisper_model = None

def transcribe_audio_with_local_whisper(raw_bytes: bytes, sample_rate: int) -> str:
    """Transcribes raw PCM audio bytes 100% locally using faster-whisper (no internet required)."""
    return ""
    global _local_whisper_model
    import numpy as np
    import os
    
    # Disable Hugging Face hub warning about symlinks on Windows
    os.environ["HF_HUB_DISABLE_SYMLINKS_WARNING"] = "1"
    
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        print("[Local STT] faster-whisper is not installed.")
        return ""
        
    try:
        if _local_whisper_model is None:
            print("[Local STT] Initializing local Whisper model ('tiny')...")
            # Using tiny model (70MB) for ultra-fast, low-resource CPU execution
            _local_whisper_model = WhisperModel("tiny", device="cpu", compute_type="int8")
            print("[Local STT] Local Whisper model loaded successfully.")
    except Exception as e:
        print(f"[Local STT] Failed to load local Whisper model: {e}")
        return ""
        
    try:
        # Convert PCM 16-bit to float32 normalized numpy array
        audio_array = np.frombuffer(raw_bytes, dtype=np.int16).astype(np.float32) / 32768.0
        
        # Transcribe audio array in French
        segments, info = _local_whisper_model.transcribe(audio_array, language="fr", beam_size=5)
        text = "".join(seg.text for seg in segments).strip()
        if text:
            print(f"[Local STT] Transcribed locally: '{text}' (Probability: {info.language_probability:.2f})")
            return text
    except Exception as e:
        print(f"[Local STT] Local transcription failed: {e}")
        
    return ""


def transcribe_audio_with_huggingface(raw_bytes: bytes, sample_rate: int) -> str:
    """
    Transcribes raw PCM audio bytes using fine-tuned Moroccan Darija ASR models 
    via Hugging Face's Inference API. Falls back to other models on rate limit or load error.
    """
    import io
    import wave
    import requests
    import os
    
    # List of fine-tuned Moroccan Darija speech models on Hugging Face
    models = [
        "anaszil/whisper-large-v3-turbo-darija",
        "ychafiqui/whisper-medium-darija",
        "TaloCreations/whisper-darija-finetuned",
        "ychafiqui/whisper-small-darija",
        "speechbrain/asr-wav2vec2-dvoice-darija",
        "atlasia/moulsot.v0.3"
    ]
    
    try:
        # Convert raw PCM bytes to WAV format in memory
        wav_io = io.BytesIO()
        with wave.open(wav_io, 'wb') as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)  # 16-bit PCM
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(raw_bytes)
        wav_bytes = wav_io.getvalue()
    except Exception as e:
        print(f"[HF-Inference] WAV conversion error: {e}")
        return ""

    # Optional HF token to bypass public rate limits
    hf_token = os.getenv("HF_TOKEN") or os.getenv("HUGGINGFACE_CO_API_KEY")
    headers = {}
    if hf_token:
        headers["Authorization"] = f"Bearer {hf_token}"
        
    for model_id in models:
        url = f"https://api-inference.huggingface.co/models/{model_id}"
        try:
            print(f"[HF-Inference] Querying Moroccan Darija model: {model_id}...")
            response = requests.post(url, headers=headers, data=wav_bytes, timeout=4)
            
            if response.status_code == 200:
                result = response.json()
                if isinstance(result, dict) and "text" in result:
                    text = result["text"].strip()
                    if text:
                        print(f"[HF-Inference] Transcribed via {model_id}: '{text}'")
                        return text
                elif isinstance(result, list) and len(result) > 0 and isinstance(result[0], dict):
                    text = result[0].get("text", "").strip()
                    if text:
                        print(f"[HF-Inference] Transcribed via {model_id}: '{text}'")
                        return text
            elif response.status_code == 503:
                # Model is loading on Hugging Face servers
                print(f"[HF-Inference] Model {model_id} is currently loading on HF. Trying next...")
                continue
            else:
                print(f"[HF-Inference] Model {model_id} failed (Status {response.status_code}): {response.text}")
        except requests.exceptions.ConnectionError as ce:
            print(f"[HF-Inference] Host resolution/connection failed: {ce}. Hugging Face is unreachable. Aborting HF queries.")
            break
        except Exception as e:
            print(f"[HF-Inference] Exception querying {model_id}: {e}")
            
    return ""


def transcribe_audio_with_whisper(raw_bytes: bytes, sample_rate: int) -> str:
    """Transcribes raw PCM audio bytes using Whisper API (Groq or OpenAI) if keys are present."""
    groq_key = os.getenv("GROQ_API_KEY") or ""
    openai_key = os.getenv("OPENAI_API_KEY")
    
    if not groq_key and not openai_key:
        return ""
        
    try:
        # Convert raw PCM bytes to standard WAV bytes in memory
        import io
        import wave
        wav_io = io.BytesIO()
        with wave.open(wav_io, 'wb') as wav_file:
            wav_file.setnchannels(1)
            wav_file.setsampwidth(2)  # 16-bit PCM
            wav_file.setframerate(sample_rate)
            wav_file.writeframes(raw_bytes)
        wav_bytes = wav_io.getvalue()
        
        # Try Groq first (extremely fast and has a free tier)
        if groq_key:
            url = "https://api.groq.com/openai/v1/audio/transcriptions"
            headers = {"Authorization": f"Bearer {groq_key}"}
            files = {"file": ("audio.wav", wav_bytes, "audio/wav")}
            data = {"model": "whisper-large-v3", "language": "fr"}
            response = requests.post(url, headers=headers, files=files, data=data, timeout=10)
            if response.status_code == 200:
                text = response.json().get("text", "")
                if text:
                    print(f"[Whisper-Groq] Transcription: '{text}'")
                    return text
            else:
                print(f"[Whisper-Groq] API Error: {response.text}")
                
        # Fallback to OpenAI if Groq key isn't set or failed
        if openai_key:
            url = "https://api.openai.com/v1/audio/transcriptions"
            headers = {"Authorization": f"Bearer {openai_key}"}
            files = {"file": ("audio.wav", wav_bytes, "audio/wav")}
            data = {"model": "whisper-1", "language": "fr"}
            response = requests.post(url, headers=headers, files=files, data=data, timeout=10)
            if response.status_code == 200:
                text = response.json().get("text", "")
                if text:
                    print(f"[Whisper-OpenAI] Transcription: '{text}'")
                    return text
            else:
                print(f"[Whisper-OpenAI] API Error: {response.text}")
    except Exception as e:
        print(f"[Whisper] Failed to transcribe: {e}")
        
    return ""


# ─────────────────────────────────────────────────────────────────────────────
# Speech Listener Thread
# ─────────────────────────────────────────────────────────────────────────────
class SpeechListenerThread(QThread):
    """
    Background thread that continuously listens to the microphone.
    Uses sounddevice (no PyAudio / no Visual C++ required).
    Records audio via VAD (voice activity detection), sends chunks
    to Google STT, then checks for hotword trigger.
    Supports French and English commands.
    """
    sig_command_heard = pyqtSignal(str)
    sig_status        = pyqtSignal(str)
    sig_listening     = pyqtSignal(bool)

    SAMPLE_RATE      = 16000   # Hz — Google STT optimal rate
    CHUNK_SECS       = 0.05    # 50ms per read chunk
    MAX_RECORD_SECS  = 9       # Max phrase length
    SILENCE_THRESH   = 0.018   # RMS silence threshold (raised to 0.018 to filter background hum and fan noise)
    SILENCE_CHUNKS   = 18      # ~0.9 s of silence → end of phrase
    WAIT_TIMEOUT     = 5.0     # Seconds to wait for speech start
    LANGUAGES        = ["fr-FR"]  # Focus strictly on French (fr-FR)

    def __init__(self, orchestrator=None):
        super().__init__()
        self.running     = True
        self.is_paused   = False
        self.continuous_mode = False
        self.last_command_time = 0
        self.voice_sys   = AdvancedVoiceSystem()
        self.orchestrator = orchestrator
        self._device_idx = self._find_best_mic()

    @staticmethod
    def _find_best_mic() -> int | None:
        """
        Probe each input device with a quick 0.3s recording to find
        the one with highest RMS (i.e. the active microphone).
        Skips devices that raise errors (WDM-KS, exclusive-mode, etc.).
        Falls back to system default (None) if none respond.
        """
        best_idx = None
        best_rms = -1.0
        for idx, dev in enumerate(sd.query_devices()):
            if dev['max_input_channels'] < 1:
                continue
            try:
                # Quick open test first (catches WDM-KS / exclusive-mode failures)
                with sd.InputStream(samplerate=16000, channels=1,
                                    dtype='int16',
                                    blocksize=int(16000 * 0.05),
                                    device=idx) as stream:
                    data, _ = stream.read(int(16000 * 0.3))
                rms = float(np.sqrt(np.mean(data.astype(np.float32) ** 2)))
                if rms > best_rms:
                    best_rms = rms
                    best_idx = idx
            except Exception:
                continue
        name = sd.query_devices(best_idx)['name'] if best_idx is not None else 'default'
        print(f"[Voice] Best mic: [{best_idx}] {name} (RMS={best_rms:.1f})")
        return best_idx

    @staticmethod
    def _rms(chunk: np.ndarray) -> float:
        """Root-mean-square energy of a chunk (normalised to 0..1)."""
        return float(np.sqrt(np.mean(chunk.astype(np.float32) ** 2))) / 32768.0

    def _record_phrase(self) -> bytes | None:
        """
        Blocks until a phrase is detected, records it, and returns
        raw 16-bit PCM bytes, or None on timeout/error.
        """
        chunk_size  = int(self.SAMPLE_RATE * self.CHUNK_SECS)
        max_chunks  = int(self.MAX_RECORD_SECS / self.CHUNK_SECS)
        wait_chunks = int(self.WAIT_TIMEOUT / self.CHUNK_SECS)

        frames        = []
        speech_found  = False
        silence_count = 0

        with sd.InputStream(samplerate=self.SAMPLE_RATE,
                            channels=1, dtype='int16',
                            blocksize=chunk_size,
                            device=self._device_idx) as stream:
            # ── Phase 1: wait for speech onset ──
            for _ in range(wait_chunks):
                if not self.running:
                    return None
                chunk, _ = stream.read(chunk_size)
                if self._rms(chunk) > self.SILENCE_THRESH:
                    speech_found = True
                    frames.append(chunk.copy())
                    break

            if not speech_found:
                return None   # timeout — nothing heard

            # ── Phase 2: record until silence ──
            for _ in range(max_chunks):
                if not self.running:
                    break
                chunk, _ = stream.read(chunk_size)
                frames.append(chunk.copy())
                if self._rms(chunk) < self.SILENCE_THRESH:
                    silence_count += 1
                    if silence_count >= self.SILENCE_CHUNKS:
                        break
                else:
                    silence_count = 0

        if not frames:
            return None
        return np.concatenate(frames, axis=0).tobytes()

    def run(self):
        recognizer = sr.Recognizer()
        
        # Ambient noise calibration at startup
        print("[Voice] Calibrating microphone for ambient noise...")
        self.sig_status.emit("Calibrage du micro... (merci de rester silencieux)")
        rms_values = []
        try:
            calibration_secs = 1.2
            chunk_size = int(self.SAMPLE_RATE * self.CHUNK_SECS)
            calib_chunks = int(calibration_secs / self.CHUNK_SECS)
            # Use sounddevice stream to calibrate threshold
            with sd.InputStream(samplerate=self.SAMPLE_RATE, channels=1, dtype='int16',
                                blocksize=chunk_size, device=self._device_idx) as stream:
                for _ in range(calib_chunks):
                    chunk, _ = stream.read(chunk_size)
                    rms_values.append(self._rms(chunk))
            
            avg_rms = sum(rms_values) / len(rms_values) if rms_values else 0.005
            max_rms = max(rms_values) if rms_values else 0.010
            # Set the threshold slightly above the maximum seen noise, with a safe floor of 0.028
            self.SILENCE_THRESH = max(max_rms * 1.5, 0.028)
            print(f"[Voice] Calibration complete. Ambient Avg RMS={avg_rms:.5f}, Max RMS={max_rms:.5f}. Silence Threshold set to: {self.SILENCE_THRESH:.5f}")
        except Exception as e:
            self.SILENCE_THRESH = 0.030
            print(f"[Voice] Calibration failed: {e}. Using default threshold: {self.SILENCE_THRESH}")

        self.sig_status.emit("Sentinel Voice Engine active (sounddevice).")

        while self.running:
            try:
                status_text = "Guardian actif..." if self.continuous_mode else "Je vous écoute... (Hey Guardian)"
                self.sig_status.emit(status_text)
                self.sig_listening.emit(True)

                raw_bytes = self._record_phrase()
                self.sig_listening.emit(False)

                if not raw_bytes:
                    if self.continuous_mode:
                        if time.time() - self.last_command_time > 900.0:
                            self.continuous_mode = False
                            self.sig_command_heard.emit("__speak__:Mode Guardian désactivé pour inactivité.")
                    continue   # nothing heard — loop back

                # Try Google free STT first (no keys, no model downloads, instant and accurate)
                phrase = ""
                is_offline = False
                google_heard_silence = False
                audio_data = sr.AudioData(raw_bytes, self.SAMPLE_RATE, 2)
                for lang_code in self.LANGUAGES:
                    try:
                        phrase = recognizer.recognize_google(audio_data, language=lang_code)
                        if phrase:
                            lang = f"Google-{lang_code}"
                            break
                    except sr.UnknownValueError:
                        google_heard_silence = True
                        continue
                    except Exception as e:
                        err_str = str(e).lower()
                        # Detect network resolution errors (errno 11001 / getaddrinfo / connection)
                        if "getaddrinfo" in err_str or "connection" in err_str or "timeout" in err_str:
                            is_offline = True
                            print("[Voice Engine] Statut : Hors-ligne (Serveurs STT injoignables). Saisie écrite disponible.")
                        else:
                            print(f"[Google STT] Error: {e}")
                        break

                # Try local Whisper second if Google STT fails (Currently bypassed to avoid Py3.14 crashes)
                if not phrase and not is_offline and not google_heard_silence:
                    phrase = transcribe_audio_with_local_whisper(raw_bytes, self.SAMPLE_RATE)
                    lang = "Local-Whisper"

                # Try fine-tuned Moroccan Darija models on Hugging Face Inference API third
                if not phrase and not is_offline and not google_heard_silence:
                    phrase = transcribe_audio_with_huggingface(raw_bytes, self.SAMPLE_RATE)
                    lang = "HF-Darija"

                # Try Whisper fourth if API keys are configured and online
                if not phrase and not is_offline and not google_heard_silence:
                    phrase = transcribe_audio_with_whisper(raw_bytes, self.SAMPLE_RATE)
                    lang = "Whisper"

                if phrase and len(phrase.strip()) > 0:
                    clean_phrase = phrase.lower().strip().rstrip(".").rstrip("?").rstrip("!").strip()
                    
                    # 1. Filter out Whisper silence hallucinations to prevent unprompted "Merci" replies
                    hallucinations = {"merci", "merci beaucoup", "sous-titrage", "sous-titrage société radio-canada", "société radio-canada", "subtitles", "thank you", "silence", "[silence]", "..."}
                    if clean_phrase in hallucinations or "société radio-canada" in clean_phrase or "sous-titrage" in clean_phrase:
                        phrase = ""
                        clean_phrase = ""
                        
                    if phrase:
                        print(f"[Voice] Recognized ({lang}): {phrase}")
                        
                        # 2. Pause/Resume control check
                        if clean_phrase in ["arrête", "arrete", "stop", "pause", "arrête d'écouter", "arrete d'ecouter"]:
                            self.is_paused = True
                            self.sig_command_heard.emit("__speak__:D'accord boss, je me mets en pause. Dites 'continuer' ou 'reprends' pour que je vous écoute à nouveau.")
                            continue
                            
                        if self.is_paused:
                            if clean_phrase in ["continuer", "recommence", "continue", "reprends", "activer", "reprendre"]:
                                self.is_paused = False
                                self.sig_command_heard.emit("__speak__:Je suis de retour boss, je vous écoute !")
                            continue

                        # Default processing with continuous Guardian mode
                        has_hotword = self.voice_sys.check_for_hotword(phrase)
                        
                        # Also allow starting the conversation with greetings
                        greetings = ["bonjour", "hello", "salut", "coucou", "hi", "hey"]
                        starts_with_greeting = any(clean_phrase.startswith(g) for g in greetings)
                        
                        if has_hotword or starts_with_greeting:
                            self.continuous_mode = True
                            self.last_command_time = time.time()
                            if has_hotword:
                                command = self.voice_sys.extract_command(phrase)
                            else:
                                command = phrase.strip()
                            
                            if not command.strip():
                                self.sig_command_heard.emit("__speak__:Oui boss ? Je vous écoute.")
                                continue
                        elif self.continuous_mode:
                            self.last_command_time = time.time()
                            command = phrase.strip()
                        else:
                            command = ""

                        # Exit continuous mode on stop word
                        if self.continuous_mode and clean_phrase in ["stop", "pause", "merci", "au revoir", "quitter", "bye", "thank you", "fin"]:
                            self.continuous_mode = False
                            self.sig_command_heard.emit("__speak__:D'accord boss, je retourne en veille.")
                            continue

                        should_process = bool(command.strip())
                        if should_process and command:
                            self.sig_command_heard.emit(command)

            except sr.RequestError as e:
                self.sig_listening.emit(False)
                self.sig_status.emit(f"STT réseau error: {e}")
                time.sleep(2)
            except Exception as e:
                self.sig_listening.emit(False)
                print(f"[SpeechListener] Exception: {e}")
                time.sleep(1)


def translate_text(text: str, target_lang: str) -> str:
    """Translates response text to the target language (ar, fr, or en) with Darija mapping support."""
    if not text or not text.strip():
        return ""
    if target_lang not in ["ar", "fr", "en"]:
        return text

    # Local offline French-to-English normalizer to ensure commands are understood even without internet
    if target_lang == "en":
        normalized = text.lower().strip()
        replacements = {
            "ouvrir ": "open ",
            "ouvre ": "open ",
            "lance ": "launch ",
            "lancer ": "launch ",
            "fermer ": "close ",
            "ferme ": "close ",
            "quitter ": "close ",
            "quitte ": "close ",
            "termine ": "close ",
            "terminer ": "close ",
            "éteindre ": "shutdown ",
            "éteins ": "shutdown ",
            "arrêter ": "shutdown ",
            "arrête ": "shutdown ",
            "redémarrer ": "restart ",
            "redémarre ": "restart ",
            "météo": "weather",
            "actualités": "news",
            "actualité": "news",
            "écrire une note": "note",
            "écris une note": "note",
            "noter ": "note ",
            "note ": "note ",
            "écrire ": "write ",
            "écris ": "write ",
            "tâche": "todo",
            "traduire ": "translate ",
            "traduis ": "translate ",
            "capture d'écran": "screenshot",
            "capture d'ecran": "screenshot",
            "enregistrer l'écran": "record screen",
            "enregistrer l'ecran": "record screen",
            "enregistre l'écran": "record screen",
            "enregistre l'ecran": "record screen",
            "rechercher ": "search ",
            "recherche ": "search ",
            "comment ": "how to ",
            "jouer ": "play ",
            "joue ": "play ",
            "musique": "music",
            "chanson": "song",
            "volume haut": "volume up",
            "monte le volume": "volume up",
            "augmenter le volume": "volume up",
            "volume bas": "volume down",
            "baisse le volume": "volume down",
            "diminuer le volume": "volume down",
            "coupe le son": "mute",
            "couper le son": "mute",
            "veille": "sleep",
        }
        for fr_pattern, en_pattern in replacements.items():
            if fr_pattern in normalized:
                normalized = normalized.replace(fr_pattern, en_pattern)
        text = normalized

    # Conversational and system confirmation mappings to authentic Moroccan Darija
    DARIJA_MAP = {
        "volume increased": "الصوت تزاد",
        "volume decreased": "الصوت تنقص",
        "scrolled down": "هبطت الصفحة",
        "command prompt opened": "تحل الكوموند برومبت",
        "take a breath, boss. i'm on it": "ارتاح يا شاف، أنا مكلف",
        "initializing warp drive... just kidding": "كنوجد الطيارة... غير كنضحك معاك",
        "all systems nominal. standing by, commander": "كلشي خدام مزيان. أنا واجد أ القائد",
        "defragmentation complete. ready to serve": "كلشي تقاد وواجد. مستعد نعاونك",
        "i'm locked and loaded for this workspace session": "أنا واجد ومستعد لهاد حصة الخدمة",
        "pc status: healthy. conscience level: awakened": "البيسي مزيان وخدام طوب. وأنا فايق معاك"
    }

    # Split text into sentences to translate parts independently
    # Handles composite responses like: "Take a breath, boss. I'm on it. Volume increased."
    import re
    sentences = [s.strip() for s in re.split(r'[.!?]', text) if s.strip()]
    translated_sentences = []
    
    online_failed = False

    for sentence in sentences:
        clean_sentence = sentence.lower().strip()
        
        # Check Darija map if targeting Arabic
        if target_lang == "ar" and clean_sentence in DARIJA_MAP:
            translated_sentences.append(DARIJA_MAP[clean_sentence])
            continue

        # If already in the target language (rough check)
        if target_lang == "ar" and any('\u0600' <= char <= '\u06ff' for char in sentence):
            translated_sentences.append(sentence)
            continue
        if target_lang == "en" and not any('\u0600' <= char <= '\u06ff' for char in sentence):
            # Check to make sure it is not French
            french_words = {"le", "la", "les", "un", "une", "des", "est", "sont"}
            words = set(sentence.lower().split())
            if not words.intersection(french_words):
                translated_sentences.append(sentence)
                continue

        if online_failed:
            translated_sentences.append(sentence)
            continue

        # Otherwise translate using Google API
        try:
            encoded_text = urllib.parse.quote(sentence)
            url = f"https://translate.googleapis.com/translate_a/single?client=gtx&sl=auto&tl={target_lang}&dt=t&q={encoded_text}"
            response = requests.get(url, timeout=5)
            if response.status_code == 200:
                data = response.json()
                parts = []
                if data and len(data) > 0 and data[0]:
                    for item in data[0]:
                        if item and len(item) > 0 and item[0]:
                            parts.append(item[0])
                translated_sentences.append("".join(parts))
            else:
                translated_sentences.append(sentence)
        except Exception as e:
            print(f"[Translation] Error: {e}")
            online_failed = True
            translated_sentences.append(sentence)

    return " ".join(translated_sentences)


def detect_query_language(text: str) -> str:
    """Detects if the user query is in Arabic, French, or English to match the voice response language."""
    if not text:
        return "en"
    # 1. Arabic check (Unicode range for Arabic characters)
    if any('\u0600' <= char <= '\u06ff' for char in text):
        return "ar"
    # 2. French check (common keyword matching)
    french_words = {
        "le", "la", "les", "un", "une", "des", "est", "sont", "pour", "dans", "avec",
        "par", "sur", "mais", "et", "ou", "qui", "que", "quoi", "dont", "où", "ce",
        "cette", "ces", "je", "tu", "il", "elle", "nous", "vous", "ils", "elles",
        "mon", "ton", "son", "ma", "ta", "sa", "mes", "tes", "ses", "votre", "notre",
        "leur", "leurs", "de", "du", "au", "aux", "y", "en", "ne", "pas", "plus",
        "tout", "tous", "toute", "toutes", "faire", "dire", "pouvoir", "vouloir",
        "salut", "bonjour", "ça", "va", "comment", "merci"
    }
    words = set(text.lower().split())
    if words.intersection(french_words):
        return "fr"
    return "en"


# ─────────────────────────────────────────────────────────────────────────────
# Dedicated TTS Speaker Thread (gTTS Dynamic Multilingual Voice via winmm.dll)
# ─────────────────────────────────────────────────────────────────────────────
class TTSSpeaker(QThread):
    """
    Background thread that translates response text dynamically and generates an MP3 file
    using gTTS with the appropriate female voice (English, French, or Arabic).
    Plays it natively on Windows using ctypes and winmm.dll (MCI) to avoid threading issues.
    """
    sig_speaking = pyqtSignal(bool) # True while speaking

    def __init__(self, parent=None):
        super().__init__(parent)
        self._queue  = queue.Queue()
        self.running = True

    def say(self, text: str, lang: str = "en"):
        """Queue a text string and target language to be spoken. Safe from any thread."""
        if text and text.strip():
            self._queue.put((text.strip(), lang))

    def stop_speaker(self):
        self.running = False
        self._queue.put(("__STOP__", "en"))

    def run(self):
        import subprocess
        import sys

        while self.running:
            try:
                queue_item = self._queue.get(timeout=0.4)
                text, lang = queue_item
                if text == "__STOP__":
                    break

                # 1. Translate the response text to the target language
                translated_text = translate_text(text, lang)
                print(f"[TTS] Speech request ({lang}): '{text}' -> '{translated_text}'")

                try:
                    # Notify GUI that speaking has started
                    self.sig_speaking.emit(True)
                    
                    # Call speak_offline.py synchronously (blocks this thread until finished)
                    script_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "speak_offline.py")
                    subprocess.run([sys.executable, script_path, translated_text], check=True)
                    
                    # Notify GUI that speaking has stopped
                    self.sig_speaking.emit(False)
                    
                except Exception as e:
                    self.sig_speaking.emit(False)
                    print(f"[TTS] Local offline playback error: {e}")
            except queue.Empty:
                continue


# ─────────────────────────────────────────────────────────────────────────────
# Command Executor Thread
# ─────────────────────────────────────────────────────────────────────────────
class CommandExecutor(QThread):
    """
    Thread-safe executor. Delegates all TTS to TTSSpeaker.
    Emits sig_speaking(True/False) so the face widget can animate.
    """
    sig_log      = pyqtSignal(str)
    sig_status   = pyqtSignal(str)
    sig_speak    = pyqtSignal(str)
    sig_toast    = pyqtSignal(str, str)
    sig_speaking = pyqtSignal(bool)   # True = TTS active

    def __init__(self, orchestrator: Orchestrator, tts_speaker: 'TTSSpeaker'):
        super().__init__()
        self.orchestrator = orchestrator
        self.tts_speaker  = tts_speaker   # dedicated TTS thread
        self.cmd_queue    = queue.Queue()
        self.running      = True
        self.personality  = PersonalityEngine()
        self.voice_sys    = AdvancedVoiceSystem()

        # Forward TTSSpeaker speaking signal to our own signal
        self.tts_speaker.sig_speaking.connect(self.sig_speaking)

        global_event_bus.subscribe("*", self.on_event_bus_event)

    def run(self):
        # Send greeting via the TTS speaker thread in French
        self.tts_speaker.say("Bonjour boss ! Guardian AI est opérationnel et à votre écoute.", "fr")

        while self.running:
            try:
                command = self.cmd_queue.get(timeout=0.5)
                self.process_command(command)
                self.cmd_queue.task_done()
            except queue.Empty:
                continue

    def speak(self, text: str, lang: str = "fr"):
        """Delegate TTS to the dedicated TTSSpeaker thread, always using French (fr)."""
        if text and text.strip():
            self.tts_speaker.say(text, "fr")

    def process_command(self, command: str):
        # Handle synthetic speak-only instructions from the main thread
        if command.startswith("__speak__:"):
            text_to_speak = command[len("__speak__:"):]
            self.speak(text_to_speak, "fr")
            return

        # Voice exit command intercept
        clean_cmd = command.lower().strip().rstrip(".").rstrip("?").rstrip("!").strip()
        if clean_cmd in ["close assistant", "exit", "quit", "shutdown assistant", "fermer l'assistant", "quitter"]:
            self.speak("Au revoir boss ! Fermeture de l'assistant.", "fr")
            time.sleep(2.5)
            if self.parent():
                QtCore.QMetaObject.invokeMethod(self.parent(), "close", QtCore.Qt.QueuedConnection)
            return

        self.sig_status.emit("Executing task...")
        self.sig_log.emit(f"<br><font color='#E0E0E0'><b>[User Input]:</b> '{command}'</font>")

        # --- 100% Offline Hardcoded Dialogue Intercept ---
        clean_cmd = command.lower().strip().rstrip(".").rstrip("?").rstrip("!").strip()
        
        # Check for time queries
        if any(kw in clean_cmd for kw in ["heure", "quelle heure est-il", "quelle heure il est", "time"]):
            from datetime import datetime
            now = datetime.now()
            reply = f"Il est actuellement {now.hour} heures et {now.minute:02d} minutes, boss."
            self.speak(reply, "fr")
            self.sig_log.emit(f"<br><font color='#00E676'><b>[Guardian]:</b> {reply}</font>")
            self.sig_status.emit("Standing by...")
            return

        # Check for date queries
        if any(kw in clean_cmd for kw in ["date", "quel jour", "quel jour sommes-nous", "quelle est la date", "day", "today"]):
            from datetime import datetime
            days = ["Lundi", "Mardi", "Mercredi", "Jeudi", "Vendredi", "Samedi", "Dimanche"]
            months = ["Janvier", "Février", "Mars", "Avril", "Mai", "Juin", "Juillet", "Août", "Septembre", "Octobre", "Novembre", "Décembre"]
            now = datetime.now()
            reply = f"Nous sommes le {days[now.weekday()]} {now.day} {months[now.month-1]} {now.year}, boss."
            self.speak(reply, "fr")
            self.sig_log.emit(f"<br><font color='#00E676'><b>[Guardian]:</b> {reply}</font>")
            self.sig_status.emit("Standing by...")
            return

        # Hardcoded responses dictionary
        hardcoded_responses = {
            "bonjour": "Bonjour boss ! Tous mes systèmes locaux sont opérationnels. Comment puis-je vous aider ?",
            "salut": "Salut boss ! Ravi de vous retrouver. Que fait-on aujourd'hui ?",
            "coucou": "Coucou boss ! Je suis à votre écoute.",
            "hello": "Hello boss ! Prêt pour une nouvelle session de travail ?",
            "comment ça va": "Je fonctionne à plein régime, boss ! Tous mes voyants de diagnostic locaux sont au vert. Et vous, comment allez-vous ?",
            "comment ca va": "Je fonctionne à plein régime, boss ! Tous mes voyants de diagnostic locaux sont au vert. Et vous, comment allez-vous ?",
            "ça va": "Ça va super bien de mon côté, boss ! Mes processeurs tournent au frais.",
            "ca va": "Ça va super bien de mon côté, boss ! Mes processeurs tournent au frais.",
            "tu vas bien": "Tout va pour le mieux boss ! Merci de demander.",
            "qui es-tu": "Je suis Guardian AI, votre assistant de bureau intelligent local. Je fonctionne à 100% hors-ligne pour protéger votre vie privée.",
            "qui es tu": "Je suis Guardian AI, votre assistant de bureau intelligent local. Je fonctionne à 100% hors-ligne pour protéger votre vie privée.",
            "tu es qui": "Je suis Guardian AI, votre assistant virtuel local.",
            "ton nom": "Mon nom est Guardian AI, à votre service.",
            "merci": "Je vous en prie boss, c'est un plaisir de vous aider !",
            "merci beaucoup": "Avec grand plaisir, boss ! C'est ma mission.",
            "thank you": "Je vous en prie boss !",
            "tu fais quoi": "Je surveille vos capteurs système, je garde l'œil sur vos fichiers et j'attends vos commandes locales, boss.",
            "que fais-tu": "Rien de spécial, je trie mes variables en attendant que vous me donniez du travail !",
            "que fais tu": "Je reste en veille active pour réagir instantanément à vos instructions.",
            "que peux-tu faire": "Je peux lancer vos applications (Bloc-notes, Calculatrice, Chrome), contrôler le volume de votre système, et discuter avec vous via mes règles locales.",
            "aide": "Je suis là pour vous aider boss. Dites-moi ce que vous voulez ouvrir ou demandez-moi l'heure !",
            "help": "Je suis à votre service. Vous pouvez me demander d'ouvrir des applications ou de parler avec moi."
        }

        # Substring search to make it flexible
        matched_reply = None
        for key, reply in hardcoded_responses.items():
            if key in clean_cmd:
                matched_reply = reply
                break
                
        if matched_reply:
            self.speak(matched_reply, "fr")
            self.sig_log.emit(f"<br><font color='#00E676'><b>[Guardian]:</b> {matched_reply}</font>")
            self.sig_status.emit("Standing by...")
            return
        # -------------------------------------------------

        # 1. Set target language strictly to French (fr)
        target_lang = "fr"

        # 2. Always translate query to English for routing so agents can match it
        routing_command = translate_text(command, "en")
        print(f"[Orchestrator] Translated query to English for routing: '{command}' -> '{routing_command}'")

        emotional_agent = self.orchestrator.agents.get("EmotionalAgent")
        active_emotion  = "Normal"
        if emotional_agent:
            emotional_agent.detect_mood_from_text(routing_command)
            active_emotion = emotional_agent.current_mood

        # Emotion-based TTS param adaptation is handled inside TTSSpeaker

        sec_engine = SecurityEngine()
        if not sec_engine.is_safe_command(routing_command):
            self.sig_log.emit("<br><font color='#FF1744'><b>[VETO] Command execution blocked by Security Engine.</b></font>")
            self.sig_status.emit("Standing by...")
            return

        # 3. Route the command in English
        result = self.orchestrator.route_and_execute(routing_command)

        response = result.get("response", "")
        if response and response.strip():
            active_mode = "Normal"
            if self.parent() and hasattr(self.parent(), "routine_manager"):
                active_mode = self.parent().routine_manager.active_mode
            adapted = self.personality.adapt_response(response, active_mode, active_emotion)
            # 4. Speak back in the detected query language
            self.speak(adapted, target_lang)
            self.sig_log.emit(f"<br><font color='#00E676'><b>[Guardian]:</b> {adapted}</font>")
        else:
            reason = "routing failed" if not result.get("success", True) else "agent returned no text"
            self.sig_log.emit(f"<br><font color='#FF9100'><b>[Guardian]:</b> (no vocal response — {reason})</font>")
            print(f"[CommandExecutor] Empty response for command '{command}'. Result: {result}")

        self.sig_status.emit("Standing by...")

    def queue_command(self, command: str):
        self.cmd_queue.put(command)

    def speak_from_main_thread(self, text: str):
        """Thread-safe: Queues to TTSSpeaker forcing Arabic (ar)."""
        self.tts_speaker.say(text, "ar")

    def on_event_bus_event(self, event_type: str, data: dict):
        log_message = ""

        if event_type == "orchestrator.routing_start":
            log_message = f"<font color='#00E5FF'><b>&gt;&gt;&gt; Orchestrator routing query:</b> '{data.get('command')}'</font>"
        elif event_type == "orchestrator.agent_selected":
            log_message = f"  |-- <font color='#00E5FF'>routing decision: {data.get('agent_name')} selected. ({data.get('reasoning')})</font>"
        elif event_type == "orchestrator.routing_failed":
            log_message = f"  |-- <font color='#FF3D00'><b>[FAIL]</b> routing aborted: {data.get('reason')}</font>"
        elif event_type == "security.cleared":
            log_message = f"  |-- <font color='#00E676'><b>[Security Clear]</b> {data.get('agent_name')} check: PASSED ({data.get('details')})</font>"
        elif event_type == "security.blocked":
            log_message = f"  |-- <font color='#FF1744'><b>[Security VETO]</b> blocked {data.get('agent_name')}! Reason: {data.get('reason')}</font>"
            self.sig_toast.emit(f"SECURITY VETO: Blocked {data.get('agent_name')}", "rgba(255, 23, 68, 0.95)")
        elif event_type == "agent.execution_start":
            log_message = f"  |-- <font color='#00B0FF'><b>[Execute]</b> invoking {data.get('agent_name')}...</font>"
        elif event_type == "agent.execution_completed":
            success_str = "SUCCESS" if data.get("success") else "FAILED"
            color       = "#00E676" if data.get("success") else "#FF1744"
            log_message = f"  |-- <font color='{color}'><b>[Done]</b> {data.get('agent_name')} finished: {success_str}.</font>"
        elif event_type == "agent.execution_failed":
            log_message = f"  |-- <font color='#FF1744'><b>[CRASH]</b> {data.get('agent_name')} error: {data.get('error')}</font>"
        elif event_type == "security.trust_changed":
            log_message = f"<font color='#FFC400'><b>&gt;&gt;&gt; [Policy Change]</b> trust levels adjusted to '{data.get('new_level')}'</font>"
            self.sig_toast.emit(f"Trust Adjusted: {data.get('new_level')}", "rgba(255, 196, 0, 0.95)")
        elif event_type == "memory.anomaly_recorded":
            log_message = f"<font color='#FF3D00'><b>&gt;&gt;&gt; [Memory Audit]</b> recorded threat signature: '{data.get('reason')}'</font>"
        elif event_type == "performance.warning":
            log_message = f"<font color='#FF9100'><b>&gt;&gt;&gt; [PROACTIVE ALERT]</b> Resource anomaly: {data.get('reason')} ({data.get('value')}%)</font>"
            self.sig_toast.emit(f"ALERT: Hardware utilization exceeded boundary ({data.get('value')}%)", "rgba(255, 145, 0, 0.95)")
        elif event_type == "performance.optimization_applied":
            log_message = f"<font color='#00E676'><b>&gt;&gt;&gt; [Optimization]</b> Reclaimed {data.get('amount_mb')} MB temporary cache space.</font>"
            self.sig_toast.emit(f"Auto-Heal: Reclaimed {data.get('amount_mb')} MB", "rgba(0, 230, 118, 0.95)")
        elif event_type == "routine.trigger_start":
            log_message = f"<font color='#D500F9'><b>&gt;&gt;&gt; [Routine]</b> Executing scheduled sequence '{data.get('routine_name')}'</font>"
        elif event_type == "routine.trigger_completed":
            log_message = f"<font color='#D500F9'><b>&gt;&gt;&gt; [Routine]</b> Sequence '{data.get('routine_name')}' finished.</font>"
        elif event_type == "routine.mode_changed":
            log_message = f"<font color='#D500F9'><b>&gt;&gt;&gt; [Routine]</b> Workstation mode shifted to '{data.get('mode')}'</font>"
            self.sig_toast.emit(f"Mode Activated: {data.get('mode')}", "rgba(213, 0, 249, 0.95)")
        elif event_type == "memory.workspace_suggested":
            log_message = f"<font color='#2979FF'><b>&gt;&gt;&gt; [Digital Twin]</b> Recommendation: {', '.join(data.get('suggestions', []))}</font>"
        elif event_type == "vision.element_clicked":
            log_message = f"<font color='#2979FF'><b>&gt;&gt;&gt; [Vision]</b> Click on '{data.get('target')}' at ({data.get('x')}, {data.get('y')}).</font>"
        elif event_type == "recovery.checkpoint_created":
            log_message = f"<font color='#2979FF'><b>&gt;&gt;&gt; [Recovery]</b> Checkpoint created for '{data.get('target')}'</font>"
            self.sig_toast.emit("Safety Checkpoint Created", "rgba(41, 121, 255, 0.95)")
        elif event_type == "recovery.restoration_completed":
            log_message = f"<font color='#00E676'><b>&gt;&gt;&gt; [Recovery]</b> Rollback completed. '{data.get('target')}' restored.</font>"
            self.sig_toast.emit("Rollback Restored Successfully", "rgba(0, 230, 118, 0.95)")
        elif event_type == "project.focus_changed":
            log_message = f"<font color='#2979FF'><b>&gt;&gt;&gt; [Project Context]</b> Active project: '{data.get('project_name')}'</font>"
            self.sig_toast.emit(f"Project Focus: {data.get('project_name')}", "rgba(41, 121, 255, 0.95)")
        elif event_type == "emotional.mood_changed":
            log_message = f"<font color='#00E5FF'><b>&gt;&gt;&gt; [Emotional Engine]</b> Mood: '{data.get('old_mood')}' → '{data.get('new_mood')}'</font>"
            color = "rgba(0, 150, 136, 0.95)" if data.get("new_mood") == "Stressed" else "rgba(0, 229, 255, 0.9)"
            self.sig_toast.emit(f"Mood Detected: {data.get('new_mood')}", color)
        elif event_type == "self_improvement.reflection_completed":
            log_message = f"<font color='#00E676'><b>&gt;&gt;&gt; [Self-Improvement]</b> Reflection parsed {data.get('total_commands')} commands. Accuracy: {data.get('success_ratio'):.1f}%</font>"
            self.sig_toast.emit("Self-Reflection Loop Completed", "rgba(0, 230, 118, 0.95)")

        if log_message:
            self.sig_log.emit(log_message)


# ─────────────────────────────────────────────────────────────────────────────
# Glassmorphism Panel Helper
# ─────────────────────────────────────────────────────────────────────────────
def make_glass_panel_style(border_color=COLORS["panel_border"], extra=""):
    return f"""
        background-color: {COLORS['panel_bg']};
        border: 1px solid {border_color};
        border-radius: 16px;
        {extra}
    """


# ─────────────────────────────────────────────────────────────────────────────
# Main Application Window
# ─────────────────────────────────────────────────────────────────────────────
class MainApp(QMainWindow):
    """
    Guardian AI — Premium Dark Sci-Fi Command Center.
    Center column features the animated AIFaceWidget instead of a GIF.
    """
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Guardian AI — Command Center")
        self.setFixedSize(1920, 1080)
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground, False)

        central = QWidget(self)
        self.setCentralWidget(central)

        master_layout = QVBoxLayout(central)
        master_layout.setContentsMargins(30, 20, 30, 20)
        master_layout.setSpacing(0)

        # ═══ TOP BAR ═════════════════════════════════════════════════════════
        top_bar = QHBoxLayout()
        top_bar.setContentsMargins(10, 0, 10, 0)

        self.date_label = QLabel()
        self.date_label.setStyleSheet(f"""
            QLabel {{
                color: {COLORS['text_secondary']};
                font-family: {FONT_FAMILY};
                font-size: 13pt;
                font-weight: 500;
                padding: 8px 16px;
                background-color: rgba(15, 23, 42, 0.6);
                border: 1px solid rgba(0, 229, 255, 0.15);
                border-radius: 12px;
            }}
        """)
        top_bar.addWidget(self.date_label)

        title_label = QLabel("⬡  GUARDIAN AI  ⬡")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet(f"""
            QLabel {{
                color: {COLORS['accent_cyan']};
                font-family: {FONT_FAMILY};
                font-size: 16pt;
                font-weight: bold;
                letter-spacing: 6px;
            }}
        """)
        title_glow = QGraphicsDropShadowEffect(title_label)
        title_glow.setBlurRadius(40)
        title_glow.setColor(QColor(0, 229, 255, 100))
        title_glow.setOffset(0, 0)
        title_label.setGraphicsEffect(title_glow)
        top_bar.addWidget(title_label, 1)

        self.exitB = QPushButton("✕")
        self.exitB.setFixedSize(44, 44)
        self.exitB.setCursor(Qt.PointingHandCursor)
        self.exitB.setStyleSheet(f"""
            QPushButton {{
                background-color: rgba(239, 68, 68, 0.15);
                color: {COLORS['accent_red']};
                border: 1px solid rgba(239, 68, 68, 0.4);
                border-radius: 22px;
                font-size: 16pt;
                font-weight: bold;
            }}
            QPushButton:hover {{
                background-color: rgba(239, 68, 68, 0.5);
                color: #FFFFFF;
                border-color: {COLORS['accent_red']};
            }}
        """)
        self.exitB.clicked.connect(self.close)
        top_bar.addWidget(self.exitB)

        master_layout.addLayout(top_bar)
        master_layout.addSpacing(15)

        # ═══ MAIN CONTENT ═══════════════════════════════════════════════════
        content_layout = QHBoxLayout()
        content_layout.setSpacing(20)

        # ─── LEFT: HUD Terminal ───
        left_panel = QFrame()
        left_panel.setStyleSheet(make_glass_panel_style())
        left_layout = QVBoxLayout(left_panel)
        left_layout.setContentsMargins(2, 2, 2, 2)

        terminal_header = QLabel("  ◉  SYSTEM TERMINAL")
        terminal_header.setFixedHeight(36)
        terminal_header.setStyleSheet(f"""
            QLabel {{
                color: {COLORS['accent_cyan']};
                font-family: {FONT_MONO};
                font-size: 10pt;
                font-weight: bold;
                letter-spacing: 2px;
                padding-left: 12px;
                border: none;
                background: transparent;
                border-bottom: 1px solid rgba(0, 229, 255, 0.15);
                border-radius: 0px;
            }}
        """)
        left_layout.addWidget(terminal_header)

        self.hud_terminal = QTextEdit()
        self.hud_terminal.setReadOnly(True)
        self.hud_terminal.setStyleSheet(f"""
            QTextEdit {{
                background-color: transparent;
                border: none;
                font-family: {FONT_MONO};
                font-size: 10pt;
                color: {COLORS['text_primary']};
                padding: 14px;
                selection-background-color: rgba(0, 229, 255, 0.3);
            }}
            QScrollBar:vertical {{
                border: none;
                background: transparent;
                width: 6px;
                margin: 4px 2px;
            }}
            QScrollBar::handle:vertical {{
                background: rgba(0, 229, 255, 0.5);
                min-height: 30px;
                border-radius: 3px;
            }}
            QScrollBar::handle:vertical:hover {{
                background: {COLORS['accent_cyan']};
            }}
            QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{
                height: 0px;
            }}
        """)
        left_layout.addWidget(self.hud_terminal)

        left_glow = QGraphicsDropShadowEffect(left_panel)
        left_glow.setBlurRadius(30)
        left_glow.setColor(QColor(0, 229, 255, 35))
        left_glow.setOffset(0, 0)
        left_panel.setGraphicsEffect(left_glow)

        content_layout.addWidget(left_panel, 5)

        # ─── CENTER: AI Face + Status ───
        center_panel = QVBoxLayout()
        center_panel.setAlignment(Qt.AlignCenter)
        center_panel.setSpacing(12)
        center_panel.addStretch(1)

        # AI Face widget (replaces GIF)
        self.ai_face = AIFaceWidget(self)
        center_panel.addWidget(self.ai_face, 0, Qt.AlignCenter)

        # Status label below face
        self.status_label = QLabel("INITIALIZING...")
        self.status_label.setAlignment(Qt.AlignCenter)
        self.status_label.setStyleSheet(f"""
            QLabel {{
                color: {COLORS['accent_cyan']};
                font-family: {FONT_MONO};
                font-size: 10pt;
                font-weight: 600;
                letter-spacing: 2px;
                padding: 6px;
                background: transparent;
                border: none;
            }}
        """)
        center_panel.addWidget(self.status_label)
        center_panel.addStretch(1)

        content_layout.addLayout(center_panel, 4)

        # ─── RIGHT: Gauges + Stats ───
        right_panel = QFrame()
        right_panel.setStyleSheet(make_glass_panel_style())
        right_layout = QVBoxLayout(right_panel)
        right_layout.setContentsMargins(16, 16, 16, 16)
        right_layout.setSpacing(8)

        stats_header = QLabel("  ◉  SYSTEM MONITOR")
        stats_header.setFixedHeight(32)
        stats_header.setStyleSheet(f"""
            QLabel {{
                color: {COLORS['accent_cyan']};
                font-family: {FONT_MONO};
                font-size: 10pt;
                font-weight: bold;
                letter-spacing: 2px;
                border: none;
                background: transparent;
                border-bottom: 1px solid rgba(0, 229, 255, 0.15);
                border-radius: 0px;
            }}
        """)
        right_layout.addWidget(stats_header)
        right_layout.addSpacing(8)

        gauges_layout = QHBoxLayout()
        gauges_layout.setSpacing(6)
        gauges_layout.setAlignment(Qt.AlignCenter)
        self.cpu_gauge  = CircularGauge("CPU",  self)
        self.ram_gauge  = CircularGauge("RAM",  self)
        self.disk_gauge = CircularGauge("DISK", self)
        gauges_layout.addWidget(self.cpu_gauge)
        gauges_layout.addWidget(self.ram_gauge)
        gauges_layout.addWidget(self.disk_gauge)
        right_layout.addLayout(gauges_layout)
        right_layout.addSpacing(12)

        sep1 = QFrame(); sep1.setFixedHeight(1)
        sep1.setStyleSheet("background-color: rgba(0, 229, 255, 0.15);")
        right_layout.addWidget(sep1)
        right_layout.addSpacing(8)

        sentinel_header = QLabel("◈  SENTINEL STATUS")
        sentinel_header.setStyleSheet(f"""
            QLabel {{
                color: {COLORS['accent_purple']};
                font-family: {FONT_MONO};
                font-size: 9pt;
                font-weight: bold;
                letter-spacing: 1px;
                border: none;
                background: transparent;
            }}
        """)
        right_layout.addWidget(sentinel_header)

        self.sentinel_info = QLabel()
        self.sentinel_info.setWordWrap(True)
        self.sentinel_info.setStyleSheet(f"""
            QLabel {{
                color: {COLORS['text_secondary']};
                font-family: {FONT_MONO};
                font-size: 9pt;
                line-height: 1.6;
                padding: 6px 4px;
                border: none;
                background: transparent;
            }}
        """)
        right_layout.addWidget(self.sentinel_info)
        right_layout.addSpacing(8)

        sep2 = QFrame(); sep2.setFixedHeight(1)
        sep2.setStyleSheet("background-color: rgba(0, 229, 255, 0.15);")
        right_layout.addWidget(sep2)
        right_layout.addSpacing(8)

        lifeos_header = QLabel("◈  LIFE OS & MOOD")
        lifeos_header.setStyleSheet(f"""
            QLabel {{
                color: {COLORS['accent_amber']};
                font-family: {FONT_MONO};
                font-size: 9pt;
                font-weight: bold;
                letter-spacing: 1px;
                border: none;
                background: transparent;
            }}
        """)
        right_layout.addWidget(lifeos_header)

        self.lifeos_info = QLabel()
        self.lifeos_info.setWordWrap(True)
        self.lifeos_info.setStyleSheet(f"""
            QLabel {{
                color: {COLORS['text_secondary']};
                font-family: {FONT_MONO};
                font-size: 9pt;
                line-height: 1.6;
                padding: 6px 4px;
                border: none;
                background: transparent;
            }}
        """)
        right_layout.addWidget(self.lifeos_info)
        right_layout.addStretch(1)

        right_glow = QGraphicsDropShadowEffect(right_panel)
        right_glow.setBlurRadius(30)
        right_glow.setColor(QColor(0, 229, 255, 35))
        right_glow.setOffset(0, 0)
        right_panel.setGraphicsEffect(right_glow)

        content_layout.addWidget(right_panel, 3)

        master_layout.addLayout(content_layout, 1)
        master_layout.addSpacing(15)

        # ═══ BOTTOM BAR ══════════════════════════════════════════════════════
        bottom_bar = QHBoxLayout()
        bottom_bar.setSpacing(14)

        self.mic_dot = QLabel("●")
        self.mic_dot.setFixedSize(36, 48)
        self.mic_dot.setAlignment(Qt.AlignCenter)
        self.mic_dot.setStyleSheet(f"""
            QLabel {{
                color: {COLORS['accent_green']};
                font-size: 20pt;
                background: transparent;
                border: none;
            }}
        """)
        bottom_bar.addWidget(self.mic_dot)

        self.inputMessage = QLineEdit()
        self.inputMessage.setFixedHeight(48)
        self.inputMessage.setPlaceholderText("Type a command or say 'Hey Guardian'...")
        self.inputMessage.setStyleSheet(f"""
            QLineEdit {{
                background-color: {COLORS['input_bg']};
                color: {COLORS['text_primary']};
                border: 1px solid {COLORS['input_border']};
                border-radius: 24px;
                padding: 10px 24px;
                font-family: {FONT_FAMILY};
                font-size: 12pt;
                selection-background-color: rgba(0, 229, 255, 0.3);
            }}
            QLineEdit:focus {{
                border-color: {COLORS['input_focus']};
            }}
        """)
        input_shadow = QGraphicsDropShadowEffect(self.inputMessage)
        input_shadow.setBlurRadius(20)
        input_shadow.setColor(QColor(0, 229, 255, 25))
        input_shadow.setOffset(0, 2)
        self.inputMessage.setGraphicsEffect(input_shadow)
        bottom_bar.addWidget(self.inputMessage, 1)

        self.Delete_btn = GlowButton("Submit  ➜")
        self.Delete_btn.clicked.connect(self.submit_manual_command)
        self.inputMessage.returnPressed.connect(self.submit_manual_command)
        bottom_bar.addWidget(self.Delete_btn)

        master_layout.addLayout(bottom_bar)

        # ═══ BACKEND INIT ════════════════════════════════════════════════════
        self.update_date_label()

        self.hud_terminal.append(f"<font color='{COLORS['accent_cyan']}'>&gt;&gt;&gt; SYSTEM BOOT SEQUENCE COMPLETED.</font>")
        self.hud_terminal.append(f"<font color='{COLORS['accent_cyan']}'>&gt;&gt;&gt; GUARDIAN AI CORE ONLINE (PHASE 10 SENTINEL).</font>")

        self.orchestrator = Orchestrator()
        self.orchestrator.register_agent(SystemAgent())
        self.orchestrator.register_agent(AutomationAgent())
        self.orchestrator.register_agent(FileAgent())
        self.orchestrator.register_agent(MemoryAgent())
        self.orchestrator.register_agent(PerformanceAgent())
        self.orchestrator.register_agent(VisionAgent())
        self.orchestrator.register_agent(RecoveryAgent())
        self.orchestrator.register_agent(PersonalAgent())
        self.orchestrator.register_agent(ProjectAgent())
        self.orchestrator.register_agent(EmotionalAgent())
        self.orchestrator.register_agent(ArchitectAgent())
        self.orchestrator.register_agent(OperatorAgent())
        self.orchestrator.register_security_agent(SecurityAgent())

        self.routine_manager = RoutineManager(self.orchestrator)
        self.security        = SecurityEngine()

        # TTS Speaker — dedicated background thread that generates and plays audio natively via winmm.dll
        self.tts_speaker = TTSSpeaker()
        self.tts_speaker.start()

        # Thread 1: Command Executor (receives tts_speaker reference)
        self.executor_thread = CommandExecutor(self.orchestrator, self.tts_speaker)
        self.executor_thread.setParent(self)
        self.executor_thread.sig_log.connect(self.append_hud_log)
        self.executor_thread.sig_status.connect(self.update_status_bar)
        self.executor_thread.sig_toast.connect(self.show_toast_notification)
        self.executor_thread.sig_speaking.connect(self._on_speaking)  # ← face mouth
        self.executor_thread.start()


        # Thread 2: Voice Listener
        self.listener_thread = SpeechListenerThread(self.orchestrator)
        self.listener_thread.sig_command_heard.connect(self.executor_thread.queue_command)
        self.listener_thread.sig_status.connect(self.update_status_bar)
        self.listener_thread.sig_listening.connect(self._on_listening)  # ← face eyes
        self.listener_thread.start()

        # Thread 3: Autonomy Engine
        self.autonomy_thread = AutonomyEngine(self.orchestrator)
        self.autonomy_thread.sig_action_suggested.connect(self.handle_autonomy_suggestion)
        self.autonomy_thread.start()

        # Background polling
        self.monitoring_timer = QTimer(self)
        self.monitoring_timer.timeout.connect(self.poll_background_tasks)
        self.monitoring_timer.start(5000)

        # Morning hook
        now_hour = datetime.datetime.now().hour
        if 8 <= now_hour <= 11:
            personal_agent = self.orchestrator.agents.get("PersonalAgent")
            if personal_agent:
                rej = personal_agent.profile.data.get("rejected_suggestions", {}).get("morning_dev", 0)
                if rej < 3:
                    personal_agent.last_suggestion_type = "morning_dev"
                    self.append_hud_log(f"<br><font color='#D500F9'><b>&gt;&gt;&gt; [Autonomous Boot]</b> Morning window detected. Suggesting workspace set up.</font>")
                    QTimer.singleShot(4000, lambda: self.executor_thread.speak_from_main_thread(
                        "Good morning boss. Ready to prepare your daily workspace? Say yes or no."))

        self.update_hud_sidebar()

    # ── Face state slots ──────────────────────────────────────────────────────
    def _on_listening(self, active: bool):
        """Called from SpeechListenerThread — closes eyes slightly while listening."""
        if active:
            self.ai_face.set_state(AIFaceWidget.STATE_LISTENING)
            self.mic_dot.setStyleSheet(f"""
                QLabel {{ color: #7C3AED; font-size: 20pt;
                          background: transparent; border: none; }}
            """)
        else:
            self.ai_face.set_state(AIFaceWidget.STATE_IDLE)
            self.mic_dot.setStyleSheet(f"""
                QLabel {{ color: {COLORS['accent_green']}; font-size: 20pt;
                          background: transparent; border: none; }}
            """)

    def _on_speaking(self, active: bool):
        """Called from CommandExecutor — opens/closes mouth when TTS is active."""
        if active:
            self.ai_face.set_state(AIFaceWidget.STATE_SPEAKING)
        else:
            self.ai_face.set_state(AIFaceWidget.STATE_IDLE)

    # ── Background Painting ───────────────────────────────────────────────────
    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)

        gradient = QLinearGradient(0, 0, self.width(), self.height())
        gradient.setColorAt(0.0, QColor(10, 14, 26))
        gradient.setColorAt(0.4, QColor(12, 17, 32))
        gradient.setColorAt(1.0, QColor(16, 24, 40))
        p.fillRect(self.rect(), gradient)

        p.setPen(QPen(QColor(30, 41, 59, 40), 1))
        for x in range(0, self.width(), 60):
            p.drawLine(x, 0, x, self.height())
        for y in range(0, self.height(), 60):
            p.drawLine(0, y, self.width(), y)

        glow = QRadialGradient(self.width() / 2, self.height() * 0.42, 350)
        glow.setColorAt(0.0, QColor(0, 229, 255, 12))
        glow.setColorAt(1.0, QColor(0, 229, 255, 0))
        p.setBrush(glow)
        p.setPen(Qt.NoPen)
        p.drawEllipse(int(self.width() / 2 - 350),
                      int(self.height() * 0.42 - 350), 700, 700)
        p.end()

    # ── UI Methods ────────────────────────────────────────────────────────────
    def append_hud_log(self, html_text: str):
        self.hud_terminal.append(html_text)
        sb = self.hud_terminal.verticalScrollBar()
        sb.setValue(sb.maximum())

    def update_status_bar(self, text: str):
        self.status_label.setText(text.upper())
        if not self.inputMessage.text():
            self.inputMessage.setPlaceholderText(text)

    def submit_manual_command(self):
        command = self.inputMessage.text().strip()
        if command:
            command_lower = command.lower()
            if command_lower in ["fullscreen", "command center", "toggle fullscreen"]:
                if self.isFullScreen():
                    self.showNormal()
                    self.append_hud_log("<br><font color='#00E5FF'><b>[Command Center]:</b> Exited fullscreen.</font>")
                    self.show_toast_notification("Command Center: Normal View", "rgba(0, 229, 255, 0.9)")
                else:
                    self.showFullScreen()
                    self.append_hud_log("<br><font color='#00E5FF'><b>[Command Center]:</b> Fullscreen HUD activated.</font>")
                    self.show_toast_notification("Command Center: Fullscreen Immersive Mode", "rgba(0, 229, 255, 0.9)")
            elif command_lower.startswith("mode "):
                target_mode = command[5:]
                resp = self.routine_manager.set_active_mode(target_mode)
                self.append_hud_log(f"<br><font color='#D500F9'><b>[Mode Trigger]:</b> Mode switched to '{target_mode}'</font>")
                self.append_hud_log(f"  |-- <font color='#D500F9'>{resp}</font>")
                self.executor_thread.speak(resp)
            else:
                self.executor_thread.queue_command(command)
            self.inputMessage.clear()

    def poll_background_tasks(self):
        self.update_date_label()
        self.routine_manager.check_schedules()
        perf_agent = self.orchestrator.agents.get("PerformanceAgent")
        if perf_agent:
            perf_agent.check_metrics()
            
        # Check active reminders database
        reminders_file = "reminders.json"
        if os.path.exists(reminders_file):
            try:
                with open(reminders_file, "r") as f:
                    reminders = json.load(f)
                now = time.time()
                modified = False
                for r in reminders:
                    if not r.get("notified", False) and now >= r.get("trigger_time", 0):
                        r["notified"] = True
                        modified = True
                        task_text = r.get("task", "Rappel")
                        # Alert user via UI and Voice
                        self.show_toast_notification(f"RAPPEL: {task_text}", "rgba(245, 158, 11, 0.95)")
                        self.executor_thread.speak(f"Rappel, boss : {task_text}", "fr")
                
                # Keep only pending reminders
                pending_reminders = [r for r in reminders if not r.get("notified", False)]
                if modified or len(pending_reminders) != len(reminders):
                    with open(reminders_file, "w") as f:
                        json.dump(pending_reminders, f, indent=2)
            except Exception as e:
                print(f"[Reminders Poll] Error: {e}")
                
        self.update_hud_sidebar()

    def update_hud_sidebar(self):
        try:
            cpu_pct = psutil.cpu_percent()
            ram     = psutil.virtual_memory()
            disk    = psutil.disk_usage('C:\\' if os.name == 'nt' else '/')

            self.cpu_gauge.set_value(cpu_pct)
            self.ram_gauge.set_value(ram.percent)
            self.disk_gauge.set_value(disk.percent)

            active_mode = self.routine_manager.active_mode
            trust_level = self.security.trust_level

            project_agent  = self.orchestrator.agents.get("ProjectAgent")
            proj_name      = "None"
            tech_stack_str = "None"
            if project_agent:
                status         = project_agent.proj_mgr.get_status()
                proj_name      = status.get("active_project_name", "None")
                tech_stack_str = ", ".join(status.get("tech_stack", [])) if status.get("tech_stack") else "None"

            self.sentinel_info.setText(
                f"Mode:    <font color='{COLORS['accent_purple']}'><b>{active_mode}</b></font><br>"
                f"Trust:   <font color='{COLORS['accent_amber']}'><b>{trust_level}</b></font><br>"
                f"Project: <font color='{COLORS['text_primary']}'>{proj_name}</font><br>"
                f"Stack:   <font color='{COLORS['text_dim']}'>{tech_stack_str}</font>"
            )

            personal_agent = self.orchestrator.agents.get("PersonalAgent")
            goals_str      = "None"
            if personal_agent and hasattr(personal_agent, "life_os"):
                goals = personal_agent.life_os.data.get("quarterly_objectives", [])
                if goals:
                    goals_str = "<br>".join([f"  › {g}" for g in goals[:3]])

            emotional_agent = self.orchestrator.agents.get("EmotionalAgent")
            mood_str        = "Normal"
            mood_color      = COLORS['accent_green']
            if emotional_agent:
                mood_str = emotional_agent.current_mood
                if mood_str == "Stressed":
                    mood_color = COLORS['accent_red']
                elif mood_str == "Focused":
                    mood_color = COLORS['accent_cyan']

            self.lifeos_info.setText(
                f"Mood:  <font color='{mood_color}'><b>{mood_str}</b></font><br>"
                f"Goals:<br><font color='{COLORS['text_dim']}'>{goals_str}</font>"
            )
        except Exception:
            pass

    def show_toast_notification(self, message: str, bg_color: str):
        emotional_agent = self.orchestrator.agents.get("EmotionalAgent")
        if emotional_agent and emotional_agent.current_mood == "Stressed":
            bg_color = "rgba(0, 150, 136, 0.95)"
        ToastPopup(self, message, bg_color)

    def handle_autonomy_suggestion(self, title: str, recommendation: str):
        self.append_hud_log(f"<br><font color='#D500F9'><b>&gt;&gt;&gt; [Autonomous Suggestion]:</b> {title} - {recommendation}</font>")
        self.show_toast_notification(f"{title}: {recommendation[:30]}...", "rgba(213, 0, 249, 0.95)")
        # Route through the executor thread to avoid cross-thread pyttsx3 calls
        self.executor_thread.speak_from_main_thread(recommendation)

    def update_date_label(self):
        current_date = datetime.datetime.now().strftime("%A, %d %B %Y")
        self.date_label.setText(f"  📅  {current_date}")

    def closeEvent(self, event):
        self.monitoring_timer.stop()
        self.listener_thread.running = False
        self.listener_thread.terminate()
        self.executor_thread.running = False
        self.executor_thread.terminate()
        self.tts_speaker.stop_speaker()
        self.tts_speaker.wait(2000)
        self.autonomy_thread.stop()
        self.autonomy_thread.terminate()
        
        # Clean up temp voices directory
        voice_dir = os.path.abspath("temp_voices")
        if os.path.exists(voice_dir):
            for f in os.listdir(voice_dir):
                try:
                    os.remove(os.path.join(voice_dir, f))
                except Exception:
                    pass
            try:
                os.rmdir(voice_dir)
            except Exception:
                pass
                
        event.accept()


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == "__main__":
    app = QApplication(sys.argv)
    app.setStyleSheet(f"""
        QToolTip {{
            background-color: {COLORS['bg_secondary']};
            color: {COLORS['text_primary']};
            border: 1px solid {COLORS['panel_border']};
            padding: 6px;
            font-family: {FONT_FAMILY};
            font-size: 10pt;
            border-radius: 6px;
        }}
    """)
    main_win = MainApp()
    main_win.show()
    sys.exit(app.exec_())
