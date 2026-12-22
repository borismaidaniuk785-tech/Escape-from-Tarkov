# -*- coding: utf-8 -*-
"""
Escape from Tarkov Cheat — Control Panel 1.0
================================
Offline visual demo panel. Every toggle, slider, preview, radar blip and map
marker is simulated locally inside this window. The program does not connect
to any game, does not read or write game memory or files, and sends nothing
over the network. Settings are stored in %APPDATA%\\EFT_CHEAT.
"""
from __future__ import annotations

import json
import math
import os
import random
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import (
    Qt, QObject, Signal, QTimer, QRectF, QPointF, QPoint, QSize, QEvent,
    QPropertyAnimation, QVariantAnimation, QEasingCurve, QParallelAnimationGroup,
)
from PySide6.QtGui import (
    QColor, QPainter, QPen, QBrush, QFont, QFontMetrics, QPainterPath,
    QLinearGradient, QRadialGradient, QConicalGradient, QPolygonF, QPixmap,
    QKeySequence, QGuiApplication, QIcon, QImage, QPainterPathStroker, QTransform,
)
from PySide6.QtWidgets import (
    QApplication, QWidget, QFrame, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QGridLayout, QStackedWidget, QScrollArea, QMenu, QColorDialog, QInputDialog,
    QMessageBox, QGraphicsOpacityEffect, QGraphicsDropShadowEffect, QSizePolicy, QLineEdit,
)

APP_NAME = "Tarkov"
APP_TITLE = "Escape from Tarkov Cheat"
VERSION = "1.0"
BUILD = "2026.12.21"
USER_NAME = "Operator"
WIN_W, WIN_H = 880, 572

DATA_DIR = Path(os.getenv("APPDATA") or (Path.home() / ".config")) / "EFT_CHEAT"
CONFIG_DIR = DATA_DIR / "configs"
SETTINGS_FILE = DATA_DIR / "settings.json"

FONT_FAMILIES = ["Segoe UI Variable Display", "Segoe UI", "Inter", "Roboto", "Arial"]

# ───────────────────────────────────────────────────────────── theme ──
BASE = {
    "bg": "#070A08", "side": "#0A0F0B", "card": "#0D140F", "card2": "#111A13",
    "field": "#142016", "line": "#1A271D", "line2": "#253629", "text": "#E9F1EA",
    "sub": "#A2B3A5", "muted": "#5D7062", "faint": "#37463A", "track": "#1B271E",
    "knob_off": "#384A3C", "red": "#F04D58", "green": "#35D07F", "yellow": "#F4BE45",
    "purple": "#AE7BFF", "orange": "#FF8B3D", "cyan": "#3CC8E8", "white": "#FFFFFF",
}
THEMES = {
    "Tarkov":  {"accent": "#3FD35B", "accent2": "#8CFF7E", "accent_dim": "#14361C"},
    "Olive":   {"accent": "#A7C83B", "accent2": "#D2EE6A", "accent_dim": "#2F3A12"},
    "Amber":   {"accent": "#E0A526", "accent2": "#FFD166", "accent_dim": "#3E2E0C"},
    "Blue":    {"accent": "#2F7CF6", "accent2": "#64A0FF", "accent_dim": "#1A345F"},
    "Cyan":    {"accent": "#12A6D6", "accent2": "#55D3F2", "accent_dim": "#0F3A4C"},
    "Violet":  {"accent": "#7A5AF2", "accent2": "#A890FF", "accent_dim": "#2E255E"},
    "Crimson": {"accent": "#E5434F", "accent2": "#FF7D84", "accent_dim": "#4B1B21"},
    "Emerald": {"accent": "#1FB57A", "accent2": "#55DDA6", "accent_dim": "#124031"},
}
C: dict = {}


def apply_theme_colors(name: str) -> None:
    C.clear()
    C.update(BASE)
    C.update(THEMES.get(name, THEMES["Tarkov"]))


apply_theme_colors("Tarkov")


def qc(key: str, alpha=None) -> QColor:
    col = QColor(C.get(key, key))
    if alpha is not None:
        col.setAlpha(max(0, min(255, int(alpha))))
    return col


def mix(a: QColor, b: QColor, t: float) -> QColor:
    t = max(0.0, min(1.0, t))
    return QColor(
        int(a.red() + (b.red() - a.red()) * t),
        int(a.green() + (b.green() - a.green()) * t),
        int(a.blue() + (b.blue() - a.blue()) * t),
        int(a.alpha() + (b.alpha() - a.alpha()) * t),
    )


def ui_font(size: float = 9.5, weight=QFont.Normal, spacing: float = 0.0) -> QFont:
    f = QFont()
    f.setFamilies(FONT_FAMILIES)
    f.setPointSizeF(size)
    f.setWeight(weight)
    if spacing:
        f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    f.setHintingPreference(QFont.PreferNoHinting)
    return f


def mono_font(size: float = 8.5, weight=QFont.DemiBold) -> QFont:
    f = QFont()
    f.setFamilies(["Cascadia Mono", "Consolas", "JetBrains Mono", "DejaVu Sans Mono", "monospace"])
    f.setPointSizeF(size)
    f.setWeight(weight)
    return f


def shadow_text(p: QPainter, x: float, y: float, text: str, color: QColor, outline=True):
    """Cheat-style text: 1px dark outline so labels stay readable on any background."""
    if outline:
        p.setPen(QColor(0, 0, 0, 200))
        for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1), (0, 1), (1, 0)):
            p.drawText(QPointF(x + dx, y + dy), text)
    p.setPen(color)
    p.drawText(QPointF(x, y), text)


def centered_text(p: QPainter, cx: float, y: float, text: str, color: QColor, outline=True):
    w = p.fontMetrics().horizontalAdvance(text)
    shadow_text(p, cx - w / 2, y, text, color, outline)


# ─────────────────────────────────────────────────────── translations ──
# Keys are the English strings; RU holds the Russian translation.
RU: dict = {}


class I18n(QObject):
    changed = Signal()

    def __init__(self):
        super().__init__()
        self.lang = "EN"

    def t(self, key: str) -> str:
        if self.lang == "RU":
            return RU.get(key, key)
        return key

    def set_lang(self, lang: str) -> None:
        lang = "RU" if lang == "RU" else "EN"
        if lang != self.lang:
            self.lang = lang
            self.changed.emit()


I18N = I18n()


def tr(key: str) -> str:
    return I18N.t(key)


def on_lang(fn) -> None:
    """Call fn now and every time the language changes (no restart needed)."""
    def safe():
        try:
            fn()
        except RuntimeError:  # widget already destroyed
            try:
                I18N.changed.disconnect(safe)
            except Exception:
                pass
    safe()
    I18N.changed.connect(safe)


# ─────────────────────────────────────────────────────────── settings ──
class Store(QObject):
    changed = Signal(str, object)

    def __init__(self):
        super().__init__()
        self.defaults: dict = {}
        self.data: dict = {}
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(350)
        self._timer.timeout.connect(self.save)
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            self.data = json.loads(SETTINGS_FILE.read_text(encoding="utf-8"))
        except Exception:
            self.data = {}

    def ensure(self, key: str, default):
        self.defaults.setdefault(key, default)
        if key not in self.data:
            self.data[key] = default
        return self.data[key]

    def get(self, key: str, default=None):
        if key in self.data:
            return self.data[key]
        if key in self.defaults:
            return self.defaults[key]
        return default

    def set(self, key: str, value) -> None:
        if self.data.get(key) == value:
            return
        self.data[key] = value
        self.changed.emit(key, value)
        self._timer.start()

    def save(self) -> None:
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            SETTINGS_FILE.write_text(json.dumps(self.data, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception:
            pass

    def snapshot(self, exclude=("lang", "theme", "active_config", "win_opacity", "on_top")) -> dict:
        return {k: v for k, v in self.data.items() if k not in exclude}

    def apply(self, values: dict) -> None:
        for k, v in values.items():
            self.set(k, v)

    def reset(self) -> None:
        keep = {k: self.data.get(k) for k in ("lang",)}
        for k, v in self.defaults.items():
            self.set(k, v)
        for k, v in keep.items():
            if v is not None:
                self.set(k, v)


S: Store = None  # created in main() after QApplication exists


def rad(x: float) -> float:
    """Corner radius scaled by the "Corner roundness" setting."""
    try:
        return x * S.get("ui_round", 100) / 100.0
    except Exception:
        return x


def watch(keys, fn) -> None:
    """Call fn() whenever one of the given store keys changes."""
    keys = {keys} if isinstance(keys, str) else set(keys)

    def handler(k, _v):
        if k in keys:
            try:
                fn()
            except RuntimeError:
                pass
    S.changed.connect(handler)


# ─────────────────────────────────────────────────────────────── icons ──
def draw_icon(p: QPainter, name: str, r: QRectF, color: QColor, width: float = 1.6) -> None:
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    pen = QPen(color, width, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    cx, cy = r.center().x(), r.center().y()
    s = min(r.width(), r.height())
    u = s / 18.0

    def P(x, y):
        return QPointF(cx + x * u, cy + y * u)

    if name == "aim":
        p.drawEllipse(P(0, 0), 6.2 * u, 6.2 * u)
        for a, b in (((0, -9), (0, -3.5)), ((0, 9), (0, 3.5)), ((-9, 0), (-3.5, 0)), ((9, 0), (3.5, 0))):
            p.drawLine(P(*a), P(*b))
        p.setBrush(color)
        p.drawEllipse(P(0, 0), 1.3 * u, 1.3 * u)
    elif name == "eye":
        path = QPainterPath(P(-8, 0))
        path.quadTo(P(0, -8.5), P(8, 0))
        path.quadTo(P(0, 8.5), P(-8, 0))
        p.drawPath(path)
        p.drawEllipse(P(0, 0), 2.8 * u, 2.8 * u)
        p.setBrush(color)
        p.drawEllipse(P(0, 0), 1.1 * u, 1.1 * u)
    elif name == "radar":
        p.drawArc(QRectF(P(-7.5, -7.5), P(7.5, 7.5)), 30 * 16, 300 * 16)
        p.drawArc(QRectF(P(-4, -4), P(4, 4)), 60 * 16, 270 * 16)
        p.drawLine(P(0, 0), P(6.5, -6.5))
        p.setBrush(color)
        p.drawEllipse(P(0, 0), 1.4 * u, 1.4 * u)
        p.drawEllipse(P(4.5, 3.2), 1.1 * u, 1.1 * u)
    elif name == "map":
        poly = QPolygonF([P(-8, -5.5), P(-3, -7.5), P(3, -5.5), P(8, -7.5), P(8, 5.5), P(3, 7.5), P(-3, 5.5), P(-8, 7.5)])
        p.drawPolygon(poly)
        p.drawLine(P(-3, -7.5), P(-3, 5.5))
        p.drawLine(P(3, -5.5), P(3, 7.5))
    elif name == "hud":
        p.drawArc(QRectF(P(-8, -8), P(8, 8)), -30 * 16, 240 * 16)
        p.drawLine(P(0, 0), P(4.2, -4.2))
        p.setBrush(color)
        p.drawEllipse(P(0, 0), 1.6 * u, 1.6 * u)
        for a in (210, 150, 90, 30, -30):
            ra = math.radians(a)
            p.drawLine(P(math.cos(ra) * 6, -math.sin(ra) * 6), P(math.cos(ra) * 7.6, -math.sin(ra) * 7.6))
    elif name in ("gear", "settings"):
        teeth = 8
        path = QPainterPath()
        for i in range(teeth * 2):
            a = math.pi * 2 * i / (teeth * 2)
            rad = 8.0 if i % 2 == 0 else 6.2
            a1 = a - math.pi / (teeth * 2) * 0.55
            a2 = a + math.pi / (teeth * 2) * 0.55
            pt1 = P(math.cos(a1) * rad, math.sin(a1) * rad)
            pt2 = P(math.cos(a2) * rad, math.sin(a2) * rad)
            if i == 0:
                path.moveTo(pt1)
            else:
                path.lineTo(pt1)
            path.lineTo(pt2)
        path.closeSubpath()
        p.drawPath(path)
        p.drawEllipse(P(0, 0), 2.6 * u, 2.6 * u)
    elif name == "misc":
        for x, y in ((-4, -4), (4, -4), (-4, 4)):
            p.drawRoundedRect(QRectF(P(x - 3, y - 3), P(x + 3, y + 3)), 1.5 * u, 1.5 * u)
        p.drawEllipse(P(4, 4), 3.2 * u, 3.2 * u)
    elif name == "skins":
        for y, k in ((-5, 3), (0, -3), (5, 1)):
            p.drawLine(P(-8, y), P(8, y))
            p.setBrush(qc("side"))
            p.drawEllipse(P(k, y), 2.1 * u, 2.1 * u)
            p.setBrush(Qt.NoBrush)
    elif name == "bolt":
        poly = QPolygonF([P(1.5, -9), P(-6, 1.5), P(-0.5, 1.5), P(-1.5, 9), P(6, -1.5), P(0.5, -1.5)])
        p.drawPolygon(poly)
    elif name == "folder":
        path = QPainterPath(P(-8, -5.5))
        path.lineTo(P(-2.5, -5.5))
        path.lineTo(P(-0.5, -3.5))
        path.lineTo(P(8, -3.5))
        path.lineTo(P(8, 6.5))
        path.lineTo(P(-8, 6.5))
        path.closeSubpath()
        p.drawPath(path)
        p.drawLine(P(-8, -1), P(8, -1))
    elif name == "user":
        p.drawEllipse(P(0, -3.5), 3.6 * u, 3.6 * u)
        path = QPainterPath(P(-7, 8))
        path.cubicTo(P(-7, 1.5), P(7, 1.5), P(7, 8))
        p.drawPath(path)
    elif name == "close":
        p.drawLine(P(-4.5, -4.5), P(4.5, 4.5))
        p.drawLine(P(4.5, -4.5), P(-4.5, 4.5))
    elif name == "min":
        p.drawLine(P(-5, 0), P(5, 0))
    elif name == "chev":
        p.drawPolyline(QPolygonF([P(-4, -2), P(0, 2.2), P(4, -2)]))
    elif name == "plus":
        p.drawLine(P(0, -6), P(0, 6))
        p.drawLine(P(-6, 0), P(6, 0))
    elif name == "check":
        p.drawPolyline(QPolygonF([P(-5.5, 0.5), P(-1.5, 4.5), P(6, -4.5)]))
    elif name == "trash":
        p.drawLine(P(-7, -5), P(7, -5))
        p.drawLine(P(-2.5, -7.5), P(2.5, -7.5))
        p.drawPolyline(QPolygonF([P(-5.5, -5), P(-4.5, 7.5), P(4.5, 7.5), P(5.5, -5)]))
        p.drawLine(P(-1.5, -2), P(-1.5, 4.5))
        p.drawLine(P(1.5, -2), P(1.5, 4.5))
    elif name == "save":
        p.drawRoundedRect(QRectF(P(-7.5, -7.5), P(7.5, 7.5)), 2 * u, 2 * u)
        p.drawRect(QRectF(P(-4, -7.5), P(4, -2.5)))
        p.drawRect(QRectF(P(-4.5, 2), P(4.5, 7.5)))
    elif name == "download":
        p.drawLine(P(0, -8), P(0, 3))
        p.drawPolyline(QPolygonF([P(-4.5, -1.5), P(0, 3), P(4.5, -1.5)]))
        p.drawPolyline(QPolygonF([P(-7.5, 4), P(-7.5, 7.5), P(7.5, 7.5), P(7.5, 4)]))
    elif name == "upload":
        p.drawLine(P(0, 3), P(0, -8))
        p.drawPolyline(QPolygonF([P(-4.5, -3.5), P(0, -8), P(4.5, -3.5)]))
        p.drawPolyline(QPolygonF([P(-7.5, 4), P(-7.5, 7.5), P(7.5, 7.5), P(7.5, 4)]))
    elif name == "globe":
        p.drawEllipse(P(0, 0), 7.5 * u, 7.5 * u)
        p.drawEllipse(P(0, 0), 3.2 * u, 7.5 * u)
        p.drawLine(P(-7.5, 0), P(7.5, 0))
    elif name == "shield":
        path = QPainterPath(P(0, -8))
        path.lineTo(P(7, -5))
        path.cubicTo(P(7, 3), P(3, 6.5), P(0, 8.5))
        path.cubicTo(P(-3, 6.5), P(-7, 3), P(-7, -5))
        path.closeSubpath()
        p.drawPath(path)
    elif name == "lock":
        p.drawRoundedRect(QRectF(P(-6, -1), P(6, 8)), 1.8 * u, 1.8 * u)
        p.drawArc(QRectF(P(-4, -8), P(4, 2)), 0, 180 * 16)
        p.drawLine(P(-4, -3), P(-4, -1))
        p.drawLine(P(4, -3), P(4, -1))
    elif name == "car":
        path = QPainterPath(P(-8.5, 3))
        path.lineTo(P(-8.5, -0.5))
        path.lineTo(P(-5, -1.5))
        path.lineTo(P(-2.5, -5.5))
        path.lineTo(P(3.5, -5.5))
        path.lineTo(P(6, -1.5))
        path.lineTo(P(8.5, -0.5))
        path.lineTo(P(8.5, 3))
        path.closeSubpath()
        p.drawPath(path)
        p.setBrush(qc("card"))
        p.drawEllipse(P(-4.5, 3.5), 2.2 * u, 2.2 * u)
        p.drawEllipse(P(4.5, 3.5), 2.2 * u, 2.2 * u)
    elif name == "box":
        poly = QPolygonF([P(0, -8), P(7.5, -4), P(7.5, 4.5), P(0, 8.5), P(-7.5, 4.5), P(-7.5, -4)])
        p.drawPolygon(poly)
        p.drawPolyline(QPolygonF([P(-7.5, -4), P(0, 0), P(7.5, -4)]))
        p.drawLine(P(0, 0), P(0, 8.5))
    elif name == "dot":
        p.setBrush(color)
        p.drawEllipse(P(0, 0), 3 * u, 3 * u)
    p.restore()


def draw_emblem(p: QPainter, r: QRectF, t: float = 0.0) -> None:
    """Tactical emblem — a hexagon badge with a scope reticle and rank chevrons."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    cx, cy = r.center().x(), r.center().y()
    s = min(r.width(), r.height()) / 2

    def hexa(rr):
        return QPolygonF([QPointF(cx + rr * math.cos(math.radians(60 * i - 90)), cy + rr * math.sin(math.radians(60 * i - 90)))
                          for i in range(6)])
    glow = QRadialGradient(QPointF(cx, cy), s * 1.6)
    glow.setColorAt(0, qc("accent", 70 + 25 * math.sin(t * 2)))
    glow.setColorAt(1, qc("accent", 0))
    p.setPen(Qt.NoPen)
    p.setBrush(glow)
    p.drawEllipse(QPointF(cx, cy), s * 1.6, s * 1.6)
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, qc("accent2"))
    g.setColorAt(1, qc("accent"))
    p.setBrush(g)
    p.drawPolygon(hexa(s))
    p.setBrush(QColor("#0A110C"))
    p.drawPolygon(hexa(s * 0.8))
    w = max(1.1, s * 0.09)
    p.setPen(QPen(qc("accent2"), w, Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(QPointF(cx, cy - s * 0.08), s * 0.34, s * 0.34)
    for dx, dy in ((0, -1), (0, 1), (-1, 0), (1, 0)):
        p.drawLine(QPointF(cx + dx * s * 0.18, cy - s * 0.08 + dy * s * 0.18), QPointF(cx + dx * s * 0.5, cy - s * 0.08 + dy * s * 0.5))
    p.setPen(QPen(qc("white"), w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    for k in (0, 1):
        y = cy + s * (0.38 + k * 0.16)
        p.drawPolyline(QPolygonF([QPointF(cx - s * 0.26, y), QPointF(cx, y - s * 0.12), QPointF(cx + s * 0.26, y)]))
    p.setPen(Qt.NoPen)
    p.setBrush(qc("white"))
    p.drawEllipse(QPointF(cx, cy - s * 0.08), s * 0.07, s * 0.07)
    p.restore()


RU.update({
    # navigation & pages
    "AIM ASSISTANCE": "НАВЕДЕНИЕ", "VISUALS": "ВИЗУАЛ", "RADAR": "РАДАР", "MAP": "КАРТА", "HUD": "HUD",
    "MISC": "РАЗНОЕ", "SKINS": "СКИНЫ", "EXPLOITS": "ЭКСПЛОЙТЫ", "CONFIGS": "КОНФИГИ", "SETTINGS": "НАСТРОЙКИ",
    "Aim Assistance": "Наведение", "Visuals": "Визуал", "Radar": "Радар", "Map": "Карта", "HUD": "HUD",
    "Misc": "Разное", "Skins": "Скины", "Exploits": "Эксплойты", "Configs": "Конфиги", "Settings": "Настройки",
    "Aimbot": "Aimbot", "Triggerbot": "Triggerbot", "Players": "Игроки", "NPC": "NPC", "Loot": "Лут",
    "Minimap": "Мини-карта", "Big map": "Большая карта", "Weapons": "Оружие", "Vehicles": "Транспорт",
    "EN": "EN", "RU": "RU", "Lifetime · Online": "Навсегда · В сети", "RobRun": "RobRun",
    "Minimize": "Свернуть", "Close": "Закрыть", "Options": "Параметры", "Pick color": "Выбрать цвет",
    "Click, then press a key or mouse button. Esc — clear": "Нажми, затем клавишу или кнопку мыши. Esc — сброс",
    # cards / common
    "General": "Основное", "Checks": "Проверки", "Hitboxes": "Хитбоксы", "Live preview": "Живой предпросмотр",
    "Preview": "Предпросмотр", "Nearby entities": "Объекты рядом", "Filters": "Фильтры", "Display": "Отображение",
    "Show": "Показывать", "Base info": "Информация о базах", "Minimap preview": "Предпросмотр мини-карты",
    "Overlay": "Оверлей", "Crosshair": "Прицел", "Movement": "Передвижение", "Utility": "Утилиты",
    "Alerts": "Оповещения", "Session": "Сессия", "Inventory": "Инвентарь", "Skin collection": "Коллекция скинов",
    "Robbery": "Ограбления", "Vehicle": "Транспорт", "Player": "Игрок", "Risk levels": "Уровни риска",
    "Details": "Подробности", "Share": "Обмен", "Interface": "Интерфейс", "Account": "Аккаунт", "About": "О программе",
    "Live radar": "Радар в реальном времени",
    "Enabled": "Включено", "Enable": "Включить", "Mode": "Режим", "Style": "Стиль", "Size": "Размер",
    "Range": "Дальность", "Opacity": "Прозрачность", "Icon size": "Размер иконок", "Text size": "Размер текста",
    "Max distance": "Макс. дистанция", "Toggle key": "Клавиша вкл/выкл", "Priority": "Приоритет",
    # aim
    "Aim key": "Клавиша наведения", "Hold": "Удержание", "Toggle": "Переключение", "Always": "Всегда",
    "Field of view": "Поле обзора (FOV)", "Smoothing": "Плавность", "Visible check": "Проверка видимости",
    "Team check": "Не целиться в своих", "Ignore knocked": "Игнорировать сбитых",
    "Movement prediction": "Упреждение движения", "Draw FOV": "Рисовать FOV", "Fill circle": "Заливка круга",
    "Target line": "Линия к цели", "Head": "Голова", "Neck": "Шея", "Chest": "Грудь", "Stomach": "Живот",
    "Pelvis": "Таз", "Arms": "Руки", "Legs": "Ноги", "Closest": "Ближайший",
    "Trigger key": "Клавиша триггера", "Reaction delay": "Задержка реакции", "Hit chance": "Шанс попадания",
    "Only when scoped": "Только в прицеле", "Burst fire": "Огонь очередями",
    "Triggerbot fires when the aim point settles on a selected hitbox. Hit markers in the preview show each shot.":
        "Triggerbot стреляет, когда точка наведения останавливается на выбранном хитбоксе. Хитмаркеры в превью показывают каждый выстрел.",
    "AIM PREVIEW": "ПРЕВЬЮ AIM", "LOCKED": "ЗАХВАТ", "SCANNING": "ПОИСК", "DISABLED": "ВЫКЛЮЧЕН",
    "TARGET": "ЦЕЛЬ", "DIST": "ДИСТ", "BONE": "КОСТЬ", "SMOOTH": "ПЛАВН",
    # esp
    "Box": "Рамка", "Chams": "Чамсы", "Skeleton": "Скелет", "Head circle": "Круг на голове", "Name": "Имя",
    "Clan tag": "Тег клана", "Distance": "Дистанция", "Weapon": "Оружие", "Role": "Роль",
    "Health bar": "Полоса здоровья", "Armor": "Броня", "In vehicle": "В транспорте", "Snapline": "Линии к цели",
    "View direction": "Направление взгляда", "Offscreen arrows": "Стрелки за экраном",
    "Box style": "Стиль рамки", "Filled box": "Заливка рамки", "Corner": "Угловая", "2D": "2D", "3D": "3D",
    "Chams style": "Стиль чамсов", "Flat": "Плоский", "Glow": "Свечение", "Wireframe": "Каркас",
    "Through walls": "Сквозь стены", "Snapline from": "Линия от", "Bottom": "Снизу", "Center": "Центр", "Top": "Сверху",
    "Ignore teammates": "Игнорировать союзников", "Show civilians": "Показывать гражданских",
    "Show guards": "Показывать охрану", "Cash": "Деньги", "Gems & valuables": "Камни и ценности",
    "Keycards": "Ключ-карты", "Value": "Стоимость", "PREVIEW": "ПРЕВЬЮ", "PLAYER": "ИГРОК", "LOOT": "ЛУТ",
    "ACTIVE": "АКТИВНО", "ESP DISABLED": "ESP ВЫКЛЮЧЕН", "Drag to rotate the 3D box": "Потяни, чтобы вращать 3D-рамку",
    "Security": "Охрана", "Robber": "Грабитель", "Cash bag": "Мешок денег", "Diamond": "Бриллиант",
    "Weapon crate": "Ящик с оружием", "Keycard": "Ключ-карта", "Vault": "Хранилище", "Cash stack": "Пачка денег",
    "NAME": "ИМЯ", "TYPE": "ТИП", "HP": "HP", "Enemy": "Враг", "Team": "Союзник", "Cop": "Коп",
    # radar
    "Rotate with camera": "Вращать с камерой", "Sweep animation": "Анимация развёртки", "Grid": "Сетка",
    "View cone": "Конус обзора", "Cone angle": "Угол конуса", "Names": "Имена", "Circle": "Круг", "Square": "Квадрат",
    "Teammates": "Союзники", "Enemies": "Враги", "Police": "Полиция", "RADAR DISABLED": "РАДАР ВЫКЛЮЧЕН",
    # map
    "Round minimap": "Круглая мини-карта", "Hide overlapping labels": "Скрывать наложенные подписи",
    "Places": "Места", "Bases": "Базы", "Owner & buildings": "Владелец и постройки",
    "Defense & doors": "Защита и двери", "Money laundering": "Отмывание денег", "Weapon crates": "Ящики с оружием",
    "Shops": "Магазины", "Banks & stores": "Банки и магазины", "Police stations": "Полицейские участки",
    "LIVE MAP": "КАРТА ОНЛАЙН", "MAP DISABLED": "КАРТА ВЫКЛЮЧЕНА", "ROBBERY": "ОГРАБЛЕНИЕ",
    "Wheel — zoom · Drag — pan · Double-click — reset": "Колесо — масштаб · Перетаскивание — сдвиг · Двойной клик — сброс",
    "Bank": "Банк", "Jewelry": "Ювелирный", "Museum": "Музей", "Police HQ": "Полиция", "Prison": "Тюрьма",
    "Gas Station": "Заправка", "Airfield": "Аэродром", "Harbor": "Порт", "Casino": "Казино",
    "Power Plant": "Электростанция", "Gun Store": "Оружейный", "Hospital": "Больница",
    # hud
    "Watermark": "Водяной знак", "FPS counter": "Счётчик FPS", "Clock": "Часы", "Compass": "Компас",
    "Keybind list": "Список биндов", "Spectator list": "Список зрителей", "Notifications": "Уведомления",
    "HUD scale": "Масштаб HUD", "HUD opacity": "Прозрачность HUD", "Custom crosshair": "Свой прицел",
    "Cross": "Крест", "Dot": "Точка", "Gap": "Зазор", "Keybinds": "Бинды", "Spectators": "Зрители",
    "No spectators": "Нет зрителей", "hold": "удерж.", "toggle": "перекл.", "ESP": "ESP",
    "Config “Legit” loaded": "Конфиг «Legit» загружен", "Aimbot armed": "Aimbot активирован",
    "6 players in ESP range": "6 игроков в зоне ESP", "Robbery started: Bank": "Началось ограбление: Банк",
    # misc
    "Speed boost": "Ускорение", "Speed multiplier": "Множитель скорости", "High jump": "Высокий прыжок",
    "Infinite stamina": "Бесконечная выносливость", "No ragdoll": "Без падений", "Auto sprint": "Автобег",
    "Anti-AFK": "Анти-AFK", "Auto respawn": "Авто-возрождение", "Fast interact": "Быстрое взаимодействие",
    "Stream proof": "Скрыть от записи", "FPS boost": "Буст FPS", "Kill notifications": "Уведомления об убийствах",
    "Robbery alerts": "Оповещения об ограблениях", "Police nearby": "Полиция рядом", "Sound feedback": "Звуковой отклик",
    "Uptime": "Время работы", "Modules": "Модули", "Config": "Конфиг", "Status": "Статус", "Active": "Активен",
    "Low": "Низкий", "Medium": "Средний", "High": "Высокий",
    # skins
    "Skin equipped": "Скин установлен", "Default": "Стандартный", "Midnight Carbon": "Полночный карбон",
    "Neon Pulse": "Неоновый пульс", "Desert Storm": "Буря в пустыне", "Crimson Web": "Багровая паутина",
    "Arctic Frost": "Арктический иней", "Gold Rush": "Золотая лихорадка", "Emerald Wave": "Изумрудная волна",
    "Common": "Обычный", "Uncommon": "Необычный", "Rare": "Редкий", "Epic": "Эпический", "Legendary": "Легендарный",
    "Combat Knife": "Боевой нож", "Sedan": "Седан", "Sports Car": "Спорткар", "SUV": "Внедорожник",
    "Police Cruiser": "Полицейская машина", "AK-74": "AK-74", "M4A1": "M4A1", "MP5": "MP5",
    "Remington 870": "Remington 870", "Glock-18": "Glock-18",
    # exploits
    "Instant robbery": "Мгновенное ограбление", "Skip mini-games": "Пропуск мини-игр",
    "Auto collect cash": "Автосбор денег", "Silent alarms": "Тихая сигнализация", "Open locked doors": "Открывать запертые двери",
    "Vehicle speed": "Скорость транспорта", "Infinite nitro": "Бесконечное нитро", "Anti flip": "Анти-переворот",
    "Auto escape cuffs": "Авто-побег из наручников", "Teleport to waypoint": "Телепорт к метке", "Anti-arrest": "Анти-арест",
    "Barely noticeable, safe for everyday use.": "Почти незаметно, подходит для постоянного использования.",
    "Noticeable to attentive players.": "Заметно для внимательных игроков.",
    "Very noticeable, use with care.": "Очень заметно, используй осторожно.",
    # configs
    "New": "Новый", "Load": "Загрузить", "Save": "Сохранить", "Delete": "Удалить", "Export": "Экспорт",
    "Import": "Импорт", "Cancel": "Отмена", "No configs yet": "Конфигов пока нет", "by": "от",
    "Type": "Тип", "Author": "Автор", "Created": "Создан", "Updated": "Обновлён", "Settings stored": "Сохранено параметров",
    "Legit": "Legit", "Rage": "Rage", "Custom": "Свой",
    "Export copies the selected config to the clipboard as JSON. Import reads it back.":
        "Экспорт копирует выбранный конфиг в буфер обмена в формате JSON. Импорт читает его обратно.",
    "New config": "Новый конфиг", "Config name": "Название конфига", "Config created": "Конфиг создан",
    "Config loaded": "Конфиг загружен", "Config saved": "Конфиг сохранён", "Config deleted": "Конфиг удалён",
    "Delete this config?": "Удалить этот конфиг?", "Copied to clipboard": "Скопировано в буфер обмена",
    "Config imported": "Конфиг импортирован", "Clipboard has no valid config": "В буфере нет корректного конфига",
    # settings
    "Language": "Язык", "Accent color": "Цвет акцента", "Menu key": "Клавиша меню", "Animations": "Анимации",
    "Always on top": "Поверх всех окон", "Window opacity": "Прозрачность окна", "User": "Пользователь",
    "License": "Лицензия", "Lifetime": "Навсегда", "Expires": "Истекает", "Never": "Никогда", "Version": "Версия",
    "Premium · Lifetime license": "Premium · Пожизненная лицензия",
    "RobRun Cheat is a visual control panel. This build is an offline demo: it does not connect to games, read game memory or send any data.":
        "RobRun Cheat — визуальная панель управления. Эта сборка — офлайн-демо: она не подключается к играм, не читает память игр и не отправляет данные.",
    "Reset all settings": "Сбросить все настройки", "Open data folder": "Открыть папку данных",
    "Restore every setting to its default value?": "Вернуть все настройки к значениям по умолчанию?",
    "Reset": "Сбросить", "Settings reset": "Настройки сброшены", "Could not open folder": "Не удалось открыть папку",
    "Theme applied": "Тема применена", "Blue": "Синий", "Cyan": "Бирюзовый", "Violet": "Фиолетовый",
    "Crimson": "Багровый", "Emerald": "Изумрудный", "Welcome back,": "С возвращением,",
    # splash
    "Authorizing RobRun…": "Авторизация RobRun…", "Checking license…": "Проверка лицензии…",
    "Loading modules…": "Загрузка модулей…", "Preparing interface…": "Подготовка интерфейса…", "Ready": "Готово",
})

RU.update({
    "Character": "Персонаж", "Outfit": "Образ", "Skin tone": "Цвет кожи", "Colors": "Цвета", "Shirt": "Верх",
    "Pants": "Низ", "Hat": "Шапка", "Headwear": "Головной убор", "Face": "Лицо", "Armor vest": "Бронежилет",
    "Backpack": "Рюкзак", "Animation": "Анимация", "Background": "Фон", "Turntable": "Вращение по кругу",
    "Civilian": "Гражданский", "Guard": "Охранник", "SWAT": "Спецназ", "None": "Нет", "Hair": "Волосы",
    "Cap": "Кепка", "Beanie": "Шапка", "Police cap": "Фуражка", "Helmet": "Шлем", "Smile": "Улыбка",
    "Serious": "Серьёзное", "Mask": "Маска", "Idle": "Стойка", "Walk": "Ходьба", "Run": "Бег", "Aim": "Прицеливание",
    "Rifle": "Винтовка", "Pistol": "Пистолет", "Unarmed": "Без оружия", "City": "Город", "Studio": "Студия",
    "Dark": "Тёмный", "Drag — rotate · Wheel — zoom": "Перетаскивание — поворот · Колесо — масштаб",
    "BEHIND WALL": "ЗА СТЕНОЙ",
    "Map style": "Стиль карты", "Theme": "Тема", "Markers": "Маркеры", "Icons": "Иконки", "Dots": "Точки",
    "Arrows": "Стрелки", "Grid & coordinates": "Сетка и координаты", "Player names": "Имена игроков",
    "Route to waypoint": "Маршрут к метке", "Danger zones": "Опасные зоны", "Route": "Маршрут", "Zones": "Зоны",
    "Waypoint": "Метка", "Zoom in": "Приблизить", "Zoom out": "Отдалить", "Police zone": "Зона полиции",
    "Prison zone": "Зона тюрьмы", "Midnight": "Полночь", "Satellite": "Спутник", "Blueprint": "Чертёж",
    "Daylight": "День",
    "Appearance": "Внешний вид", "Toggle style": "Стиль переключателей", "Button style": "Стиль кнопок",
    "Pill": "Капсула", "Square": "Квадрат", "Checkbox": "Галочка", "Gradient": "Градиент", "Flat": "Плоский",
    "Outline": "Контур", "Clean": "Чистый", "Grid": "Сетка", "Carbon": "Карбон",
    "Corner roundness": "Скругление углов", "Accent glow": "Свечение акцента",
    "RobRun Cheat Hack is a visual control panel. This build is an offline demo: it does not connect to games, read game memory or send any data.":
        "RobRun Cheat Hack — визуальная панель управления. Эта сборка — офлайн-демо: она не подключается к играм, не читает память игр и не отправляет данные.",
})

RU.update({
    "Vest / harness": "Жилет / разгрузка", "Duffel bag": "Сумка", "View": "Ракурс", "Location": "Локация",
    "Front": "Спереди", "Back": "Сзади", "Street": "Улица", "Prison": "Тюрьма", "Garage": "Гараж",
    "Prisoner": "Заключённый", "Skull mask": "Маска-череп", "Cap + headphones": "Кепка + наушники",
    "Sunglasses": "Очки", "Beard": "Борода",
    "Double-click — turn the character around": "Двойной клик — развернуть персонажа",
})

RU.update({
    "AIMBOT": "AIMBOT", "LOOT": "ЛУТ", "WORLD": "МИР", "Aimbot": "Aimbot", "World": "Мир", "Loot": "Лут",
    "AI": "ИИ", "AI (Scavs, bosses)": "ИИ (Дикие, боссы)", "AI Scavs": "Дикие (ИИ)", "PMC": "ЧВК", "Scav": "Дикий",
    "Scavs": "Дикие", "Boss": "Босс", "Bosses": "Боссы", "BOSS": "БОСС", "Exfils": "Выходы", "Operator": "Оператор",
    "PMC & bosses": "ЧВК и боссы", "PMC · Lv. 42": "ЧВК · Ур. 42", "Boss · Customs": "Босс · Таможня",
    "Faction tag": "Тег фракции", "Level & side": "Уровень и сторона", "Gear value": "Стоимость снаряжения", "Gear": "Снаряжение",
    "Show Scavs": "Показывать Диких", "Show bosses & raiders": "Показывать боссов и рейдеров",
    "Barter items": "Бартер", "Valuables (LEDX, GPU)": "Ценности (LEDX, видеокарты)", "Weapons & boxes": "Оружие и ящики",
    "Red keycard": "Красная ключ-карта", "Weapon box": "Оружейный ящик",
    "Targets": "Цели", "Everyone": "Все", "PMC only": "Только ЧВК", "Scavs & bosses": "Дикие и боссы", "Bosses only": "Только боссы",
    "Ballistics": "Баллистика", "Bullet drop compensation": "Компенсация падения пули", "Ammo velocity from weapon": "Скорость пули по оружию",
    "Avoid armored zones": "Обходить бронированные зоны", "Ammo profile": "Профиль патрона", "Auto": "Авто",
    "Item filter": "Фильтр предметов", "Filter": "Фильтр", "Custom (price)": "Кастом (цена)", "All items": "Все предметы",
    "Keys & keycards": "Ключи и ключ-карты", "Barter": "Бартер", "Gear & cases": "Снаряжение и кейсы", "Quest items": "Квестовые предметы",
    "Search items…": "Строка поиска…", "Nothing found": "Ничего не найдено", "Minimum price": "Минимальная цена", "Main": "Основное",
    "Items": "Предметы", "Stack identical items": "Объединять одинаковые", "Containers": "Контейнеры", "Corpses": "Трупы",
    "Airdrops": "Аирдропы", "Show all items": "Отобразить все предметы", "Dark background": "Тёмный фон",
    "Container title": "Заголовок контейнера", "Container icon": "Иконка контейнера", "Distance to container": "Дистанция до контейнера",
    "Hide contents behind icon": "Скрыть содержимое иконкой", "Price under icon": "Цена под иконкой", "Distance under icon": "Дистанция под иконкой",
    "Price source": "Источник цены", "Flea market": "Барахолка", "Best trader": "Лучший торговец", "Highest": "Максимальная",
    "Price per slot": "Цена за слот", "Highlight valuable items": "Подсвечивать ценное",
    "Extracts": "Выходы", "Show extracts": "Показывать выходы", "Only available": "Только доступные", "Requirements": "Условия выхода",
    "Extract timer": "Таймер выхода", "Co-op & Scav extracts": "Кооп и выходы Диких", "Hazards": "Опасности", "Minefields": "Минные поля",
    "Tripwires": "Растяжки", "Sniper zones": "Зоны снайперов", "Grenades": "Гранаты", "Trajectory": "Траектория", "Fuse timer": "Таймер запала",
    "Objects": "Объекты", "Quest zones": "Квестовые зоны", "Locked doors & keys": "Запертые двери и ключи", "Switches & levers": "Рубильники и рычаги",
    "BTR & vehicles": "БТР и техника", "Environment": "Окружение", "Always day": "Всегда день", "No fog": "Без тумана", "No rain": "Без дождя",
    "Draw distance": "Дальность отрисовки", "Extract info": "Информация о выходах", "Only open extracts": "Только открытые выходы",
    "Boss spawns": "Спавны боссов",
    "Weapon": "Оружие", "No recoil": "Без отдачи", "Recoil reduction": "Снижение отдачи", "No sway": "Без раскачки",
    "Instant aim down sights": "Мгновенное прицеливание", "No malfunctions": "Без клинов", "Fast reload & mag check": "Быстрая перезарядка",
    "Player": "Игрок", "Ignore overweight": "Игнорировать перевес", "Instant search": "Мгновенный обыск", "Instant examine": "Мгновенный осмотр",
    "No visor overlay": "Без эффекта визора", "Vision": "Зрение", "Night vision boost": "Усиление ПНВ", "Thermal vision": "Тепловизор",
    "Full bright": "Полная яркость", "Remove grass": "Убрать траву", "Boss spawned": "Появился босс", "PMC nearby": "ЧВК рядом",
    "Grenade warning": "Предупреждение о гранате",
    "Dorms": "Общаги", "Fortress": "Крепость", "Construction": "Стройка", "Big Red": "Большая красная", "Old Gas": "Старая заправка",
    "New Gas": "Новая заправка", "Crossroads": "Перекрёсток", "Smuggler's Boat": "Лодка контрабандиста", "Stronghold": "Укрепление",
    "Factory Shacks": "Заводские бараки", "Warehouse 4": "Склад 4", "Trailer Park": "Трейлерный парк",
    "Tarkov": "Тарков", "Olive": "Олива", "Amber": "Янтарь", "Light": "Светлая",
    "Exfil available: ZB-1011": "Выход доступен: ZB-1011", "3 PMC in ESP range": "3 ЧВК в зоне ESP",
    "Authorizing operator…": "Авторизация оператора…",
    "Escape from Tarkov Cheat is a visual control panel. This build is an offline demo: it does not connect to games, read game memory or send any data.":
        "Escape from Tarkov Cheat — визуальная панель управления. Эта сборка — офлайн-демо: она не подключается к играм, не читает память игр и не отправляет данные.",
})


# ───────────────────────────────────────────────────────────── widgets ──
class Toggle(QWidget):
    toggled = Signal(bool)

    def __init__(self, checked=False, parent=None):
        super().__init__(parent)
        self.setFixedSize(44, 26)
        self.setCursor(Qt.PointingHandCursor)
        self._on = bool(checked)
        self._pos = 1.0 if checked else 0.0
        self._hover = 0.0
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(190)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._set_pos)

    def _set_pos(self, v):
        self._pos = float(v)
        self.update()

    def isChecked(self):
        return self._on

    def setChecked(self, value, animate=True, emit=False):
        value = bool(value)
        if value == self._on:
            return
        self._on = value
        self._anim.stop()
        if animate and S.get("ui_anim", True):
            self._anim.setStartValue(self._pos)
            self._anim.setEndValue(1.0 if value else 0.0)
            self._anim.start()
        else:
            self._set_pos(1.0 if value else 0.0)
        if emit:
            self.toggled.emit(value)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.isEnabled():
            self.setChecked(not self._on, emit=True)

    def enterEvent(self, e):
        self._hover = 1.0
        self.update()

    def leaveEvent(self, e):
        self._hover = 0.0
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        en = self.isEnabled()
        r = QRectF(3, 3, self.width() - 6, self.height() - 6)
        if self._pos > 0.02 and en and S.get("ui_glow", True):
            halo = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
            p.setPen(Qt.NoPen)
            p.setBrush(qc("accent", 55 * self._pos))
            p.drawRoundedRect(halo, halo.height() / 2, halo.height() / 2)
        off = qc("track")
        on = qc("accent")
        track = mix(off, on, self._pos)
        if self._pos > 0.5:
            tg = QLinearGradient(r.topLeft(), r.topRight())
            tg.setColorAt(0, mix(off, qc("accent"), self._pos))
            tg.setColorAt(1, mix(off, qc("accent2"), self._pos))
            track = QBrush(tg)
        if not en:
            track = qc("track", 120)
        style = S.get("ui_toggle", "Pill")
        if style == "Checkbox":
            b = QRectF(r.left() + 9, r.top() + 0.5, r.height() - 1, r.height() - 1)
            p.setPen(QPen(qc("accent2", 160) if self._pos > 0.5 else qc("line2"), 1.2))
            p.setBrush(mix(qc("field"), qc("accent"), self._pos) if en else qc("track", 120))
            p.drawRoundedRect(b, rad(5), rad(5))
            if self._pos > 0.02:
                p.save()
                p.setClipRect(QRectF(b.left(), b.top(), b.width() * min(1.0, self._pos * 1.2), b.height()))
                draw_icon(p, "check", b.adjusted(3, 3, -3, -3), qc("white") if en else qc("muted"), 2.0)
                p.restore()
            if self._hover and en:
                p.setPen(Qt.NoPen)
                p.setBrush(qc("white", 22))
                p.drawRoundedRect(b.adjusted(-3, -3, 3, 3), rad(7), rad(7))
            return
        rr = r.height() / 2 if style == "Pill" else min(r.height() / 2, rad(5))
        p.setPen(QPen(qc("line2") if self._pos < 0.5 else qc("accent2", 90), 1))
        p.setBrush(track)
        p.drawRoundedRect(r, rr, rr)
        if self._pos > 0.05 and en:
            glow = QLinearGradient(r.topLeft(), r.bottomLeft())
            glow.setColorAt(0, QColor(255, 255, 255, int(40 * self._pos)))
            glow.setColorAt(1, QColor(255, 255, 255, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(glow)
            p.drawRoundedRect(r, rr, rr)
            if S.get("ui_glow", True):
                p.setBrush(qc("accent", 40 * self._pos))
                p.drawRoundedRect(r, rr, rr)
        d = r.height() - 6
        x = r.left() + 3 + self._pos * (r.width() - d - 6)
        knob = mix(qc("knob_off"), qc("white"), self._pos)
        if not en:
            knob = qc("faint")
        kr = d / 2 if style == "Pill" else min(d / 2, rad(3.5))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 70))
        p.drawRoundedRect(QRectF(x, r.top() + 4, d, d), kr, kr)
        if self._hover and en:
            p.setBrush(qc("white", 30))
            p.drawRoundedRect(QRectF(x - 3, r.top(), d + 6, d + 6), kr + 3, kr + 3)
        p.setBrush(knob)
        p.drawRoundedRect(QRectF(x, r.top() + 3, d, d), kr, kr)


class ColorSwatch(QWidget):
    def __init__(self, key: str, default: str, parent=None):
        super().__init__(parent)
        self.key = key
        S.ensure(key, default)
        self.setFixedSize(18, 18)
        self.setCursor(Qt.PointingHandCursor)
        self._hover = False
        watch(key, self.update)
        on_lang(lambda: self.setToolTip(tr("Pick color")))

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def mousePressEvent(self, e):
        if not self.isEnabled():
            return
        col = QColorDialog.getColor(QColor(S.get(self.key)), self.window(), tr("Pick color"),
                                    QColorDialog.ShowAlphaChannel)
        if col.isValid():
            S.set(self.key, col.name(QColor.HexArgb) if col.alpha() < 255 else col.name())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(2, 2, 14, 14)
        col = QColor(S.get(self.key))
        if not self.isEnabled():
            col.setAlpha(70)
        if self._hover:
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(col.red(), col.green(), col.blue(), 60))
            p.drawRoundedRect(QRectF(0, 0, 18, 18), 6, 6)
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.setBrush(col)
        p.drawRoundedRect(r, 4.5, 4.5)


class Flyout(QFrame):
    """Small popup panel opened from a gear button."""

    def __init__(self, title_key: str, parent=None):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint | Qt.NoDropShadowWindowHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(14, 12, 14, 12)
        self.lay.setSpacing(4)
        head = QLabel()
        head.setFont(ui_font(9, QFont.DemiBold, 0.6))
        head.setStyleSheet(f"color:{C['muted']};")
        on_lang(lambda: head.setText(tr(title_key).upper()))
        self.lay.addWidget(head)
        self.setMinimumWidth(230)

    def add(self, w):
        self.lay.addWidget(w)
        return w

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(qc("line2"), 1))
        p.setBrush(qc("card2"))
        p.drawRoundedRect(r, rad(10), rad(10))


class IconButton(QWidget):
    clicked = Signal()

    def __init__(self, icon: str, size=22, icon_size=14, tooltip_key: str = "", danger=False, parent=None):
        super().__init__(parent)
        self.icon = icon
        self.icon_size = icon_size
        self.danger = danger
        self.setFixedSize(size, size)
        self.setCursor(Qt.PointingHandCursor)
        self._hover = False
        self._angle = 0.0
        if tooltip_key:
            on_lang(lambda: self.setToolTip(tr(tooltip_key)))

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.isEnabled():
            self.clicked.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect())
        if self._hover and self.isEnabled():
            p.setPen(Qt.NoPen)
            p.setBrush(qc("red", 200) if self.danger else qc("white", 18))
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 6, 6)
        col = qc("white") if (self._hover and self.danger) else (qc("text") if self._hover else qc("muted"))
        if not self.isEnabled():
            col = qc("faint")
        s = self.icon_size
        draw_icon(p, self.icon, QRectF(r.center().x() - s / 2, r.center().y() - s / 2, s, s), col, 1.5)


class GearButton(IconButton):
    def __init__(self, title_key: str, builder, parent=None):
        super().__init__("gear", 22, 15, "Options", parent=parent)
        self._title = title_key
        self._builder = builder
        self._fly = None
        self.clicked.connect(self.open)

    def open(self):
        if self._fly is None:
            self._fly = Flyout(self._title, self.window())
            self._builder(self._fly)
            self._fly.adjustSize()
        g = self.mapToGlobal(QPoint(self.width(), self.height() + 4))
        self._fly.move(g.x() - self._fly.width(), g.y())
        self._fly.show()


class Badge(QWidget):
    def __init__(self, text_key: str, color_key: str, fixed: int = 0, parent=None):
        super().__init__(parent)
        self.fixed = fixed
        self.key = text_key
        self.color_key = color_key
        self.setFont(ui_font(7, QFont.Bold, 0.6))
        on_lang(self._resize)

    def _resize(self):
        fm = QFontMetrics(self.font())
        self.setFixedSize(max(self.fixed, fm.horizontalAdvance(tr(self.key).upper()) + 14), 17)
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        col = qc(self.color_key)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(qc(self.color_key, 90), 1))
        p.setBrush(qc(self.color_key, 28))
        p.drawRoundedRect(r, 8, 8)
        p.setPen(col)
        p.setFont(self.font())
        p.drawText(r, Qt.AlignCenter, tr(self.key).upper())


class ToggleRow(QWidget):
    """[toggle] Label ........ [badge] [color] [gear]"""

    def __init__(self, key: str, label_key: str, default=False, color=None, gear=None,
                 depends: str = None, badge=None, parent=None):
        super().__init__(parent)
        self.key = key
        self.depends = depends
        S.ensure(key, default)
        self.setFixedHeight(32)
        self.setCursor(Qt.PointingHandCursor)
        self._hover = False
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 0, 2, 0)
        lay.setSpacing(10)
        self.toggle = Toggle(S.get(key))
        self.toggle.toggled.connect(lambda v: S.set(key, v))
        self.label = QLabel()
        self.label.setFont(ui_font(9.6, QFont.Medium))
        on_lang(lambda: self.label.setText(tr(label_key)))
        lay.addWidget(self.toggle)
        lay.addWidget(self.label, 1)
        if badge:
            lay.addWidget(Badge(badge[0], badge[1]))
        self.swatch = None
        if color:
            self.swatch = ColorSwatch(color[0], color[1])
            lay.addWidget(self.swatch)
        if gear:
            lay.addWidget(GearButton(label_key, gear))
        watch(key, self._sync)
        if depends:
            watch(depends, self._sync)
        self._sync()

    def _sync(self):
        v = bool(S.get(self.key))
        self.toggle.setChecked(v)
        enabled = True if not self.depends else bool(S.get(self.depends))
        self.setEnabled(enabled)
        self.toggle.setEnabled(enabled)
        col = C["text"] if (v and enabled) else (C["muted"] if enabled else C["faint"])
        self.label.setStyleSheet(f"color:{col}; background:transparent;")
        self.update()

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.isEnabled():
            S.set(self.key, not bool(S.get(self.key)))

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, _):
        if self._hover and self.isEnabled():
            p = QPainter(self)
            p.setRenderHint(QPainter.Antialiasing)
            p.setPen(Qt.NoPen)
            p.setBrush(qc("white", 7))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(-4, 1, 4, -1), 7, 7)


class SlideBar(QWidget):
    valueChanged = Signal(float)

    def __init__(self, lo, hi, value, step=1, parent=None):
        super().__init__(parent)
        self.lo, self.hi, self.step = lo, hi, step
        self._v = value
        self._drag = False
        self._hover = False
        self.setFixedHeight(20)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)

    def value(self):
        return self._v

    def setValue(self, v):
        v = max(self.lo, min(self.hi, v))
        if v != self._v:
            self._v = v
            self.update()

    def _frac(self):
        return (self._v - self.lo) / float(self.hi - self.lo or 1)

    def _from_x(self, x):
        pad = 8
        f = (x - pad) / max(1, self.width() - pad * 2)
        f = max(0.0, min(1.0, f))
        v = self.lo + f * (self.hi - self.lo)
        v = round(v / self.step) * self.step
        if isinstance(self.step, int):
            v = int(v)
        if v != self._v:
            self._v = v
            self.update()
            self.valueChanged.emit(v)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton and self.isEnabled():
            self._drag = True
            self._from_x(e.position().x())

    def mouseMoveEvent(self, e):
        if self._drag:
            self._from_x(e.position().x())

    def mouseReleaseEvent(self, e):
        self._drag = False
        self.update()

    def wheelEvent(self, e):
        if not self.isEnabled():
            return
        d = self.step if e.angleDelta().y() > 0 else -self.step
        nv = max(self.lo, min(self.hi, self._v + d))
        if nv != self._v:
            self._v = nv
            self.update()
            self.valueChanged.emit(nv)
        e.accept()

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        en = self.isEnabled()
        pad = 8
        y = self.height() / 2
        track = QRectF(pad, y - 2, self.width() - pad * 2, 4)
        p.setPen(Qt.NoPen)
        p.setBrush(qc("track") if en else qc("track", 110))
        p.drawRoundedRect(track, 2, 2)
        fx = pad + self._frac() * track.width()
        fill = QRectF(pad, y - 2, fx - pad, 4)
        g = QLinearGradient(fill.topLeft(), fill.topRight())
        g.setColorAt(0, qc("accent") if en else qc("faint"))
        g.setColorAt(1, qc("accent2") if en else qc("faint"))
        p.setBrush(g)
        p.drawRoundedRect(fill, 2, 2)
        rad = 7.5 if (self._hover or self._drag) and en else 6.5
        if (self._hover or self._drag) and en:
            p.setBrush(qc("accent", 55))
            p.drawEllipse(QPointF(fx, y), rad + 4.5, rad + 4.5)
        p.setBrush(QColor(0, 0, 0, 90))
        p.drawEllipse(QPointF(fx, y + 1), rad, rad)
        p.setBrush(qc("white") if en else qc("muted"))
        p.drawEllipse(QPointF(fx, y), rad, rad)


class SliderRow(QWidget):
    def __init__(self, key: str, label_key: str, lo, hi, default, suffix="", step=1,
                 depends: str = None, fmt=None, parent=None):
        super().__init__(parent)
        self.key, self.suffix, self.depends, self.fmt = key, suffix, depends, fmt
        S.ensure(key, default)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(4, 4, 0, 2)
        lay.setSpacing(3)
        top = QHBoxLayout()
        top.setContentsMargins(0, 0, 4, 0)
        self.label = QLabel()
        self.label.setFont(ui_font(9.6, QFont.Medium))
        self.value = QLabel()
        self.value.setFont(ui_font(9, QFont.DemiBold))
        self.value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        top.addWidget(self.label)
        top.addStretch(1)
        top.addWidget(self.value)
        lay.addLayout(top)
        self.bar = SlideBar(lo, hi, S.get(key), step)
        self.bar.valueChanged.connect(lambda v: S.set(key, v))
        lay.addWidget(self.bar)
        on_lang(lambda: self.label.setText(tr(label_key)))
        on_lang(self._sync)
        watch(key, self._sync)
        if depends:
            watch(depends, self._sync)
        self._sync()

    def _sync(self):
        v = S.get(self.key)
        self.bar.setValue(v)
        if self.fmt:
            txt = self.fmt(v)
        elif isinstance(v, float):
            txt = f"{v:.1f}{self.suffix}"
        else:
            txt = f"{v}{self.suffix}"
        self.value.setText(txt)
        en = True if not self.depends else bool(S.get(self.depends))
        self.setEnabled(en)
        self.label.setStyleSheet(f"color:{C['text'] if en else C['faint']};")
        self.value.setStyleSheet(f"color:{C['sub'] if en else C['faint']};")


class Segmented(QWidget):
    changed = Signal(int)

    def __init__(self, keys, index=0, height=32, compact=False, width=None, parent=None):
        super().__init__(parent)
        self.keys = list(keys)
        self.index = index
        self._pos = float(index)
        self._hover = -1
        self.compact = compact
        self.fixed_w = width
        self.setFixedHeight(height)
        self.setCursor(Qt.PointingHandCursor)
        self.setMouseTracking(True)
        self.setFont(ui_font(9.2 if not compact else 8.8, QFont.DemiBold))
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(240)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._set_pos)
        on_lang(self._relayout)

    def _set_pos(self, v):
        self._pos = float(v)
        self.update()

    def _widths(self):
        fm = QFontMetrics(self.font())
        pad = 26 if not self.compact else 18
        return [fm.horizontalAdvance(tr(k)) + pad for k in self.keys]

    def _relayout(self):
        if self.fixed_w:
            self._ws = [(self.fixed_w - 8) / len(self.keys)] * len(self.keys)
            self.setFixedWidth(self.fixed_w)
            self.update()
            return
        ws = self._widths()
        if self.compact:
            m = max(ws)
            ws = [m] * len(ws)
        self._ws = ws
        self.setFixedWidth(int(sum(ws) + 8))
        self.update()

    def _rects(self):
        x = 4.0
        out = []
        for w in self._ws:
            out.append(QRectF(x, 4, w, self.height() - 8))
            x += w
        return out

    def setIndex(self, i, emit=False):
        if i == self.index:
            return
        self.index = i
        self._anim.stop()
        if S.get("ui_anim", True):
            self._anim.setStartValue(self._pos)
            self._anim.setEndValue(float(i))
            self._anim.start()
        else:
            self._set_pos(float(i))
        if emit:
            self.changed.emit(i)

    def mousePressEvent(self, e):
        for i, r in enumerate(self._rects()):
            if r.contains(e.position()):
                self.setIndex(i, emit=True)

    def mouseMoveEvent(self, e):
        h = -1
        for i, r in enumerate(self._rects()):
            if r.contains(e.position()):
                h = i
        if h != self._hover:
            self._hover = h
            self.update()

    def leaveEvent(self, e):
        self._hover = -1
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        outer = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(qc("line"), 1))
        p.setBrush(qc("card"))
        p.drawRoundedRect(outer, rad(9), rad(9))
        rects = self._rects()
        i0 = int(math.floor(self._pos))
        i1 = min(len(rects) - 1, i0 + 1)
        f = self._pos - i0
        a, b = rects[i0], rects[i1]
        hl = QRectF(a.x() + (b.x() - a.x()) * f, a.y(), a.width() + (b.width() - a.width()) * f, a.height())
        g = QLinearGradient(hl.topLeft(), hl.bottomLeft())
        g.setColorAt(0, mix(qc("accent_dim"), qc("accent"), 0.35))
        g.setColorAt(1, qc("accent_dim"))
        if S.get("ui_glow", True):
            p.setPen(Qt.NoPen)
            p.setBrush(qc("accent", 40))
            p.drawRoundedRect(hl.adjusted(-2, -2, 2, 2), rad(9), rad(9))
        p.setPen(QPen(qc("accent", 120), 1))
        p.setBrush(g)
        p.drawRoundedRect(hl, rad(7), rad(7))
        p.setFont(self.font())
        for i, r in enumerate(rects):
            sel = i == self.index
            col = qc("white") if sel else (qc("sub") if i == self._hover else qc("muted"))
            p.setPen(col)
            p.drawText(r, Qt.AlignCenter, tr(self.keys[i]))


class Dropdown(QWidget):
    changed = Signal(str)

    def __init__(self, key: str, options, default=None, width=128, depends=None, parent=None):
        super().__init__(parent)
        self.key = key
        self.options = list(options)  # list of (value, label_key)
        self.depends = depends
        S.ensure(key, default if default is not None else self.options[0][0])
        self.setFixedSize(width, 28)
        self.setCursor(Qt.PointingHandCursor)
        self._hover = False
        self.setFont(ui_font(9, QFont.Medium))
        watch(key, self.update)
        if depends:
            watch(depends, self._dep)
            self._dep()
        on_lang(self.update)

    def _dep(self):
        self.setEnabled(bool(S.get(self.depends)))
        self.update()

    def _label(self):
        v = S.get(self.key)
        for val, lab in self.options:
            if val == v:
                return tr(lab)
        return str(v)

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def mousePressEvent(self, e):
        if not self.isEnabled():
            return
        m = QMenu(self)
        cur = S.get(self.key)
        for val, lab in self.options:
            act = m.addAction(("✓  " if val == cur else "     ") + tr(lab))
            act.setData(val)
        act = m.exec(self.mapToGlobal(QPoint(0, self.height() + 3)))
        if act is not None:
            S.set(self.key, act.data())
            self.changed.emit(act.data())

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        en = self.isEnabled()
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(qc("accent", 140) if (self._hover and en) else qc("line2"), 1))
        p.setBrush(qc("field"))
        p.drawRoundedRect(r, rad(7), rad(7))
        p.setFont(self.font())
        p.setPen(qc("text") if en else qc("faint"))
        p.drawText(r.adjusted(11, 0, -24, 0), Qt.AlignVCenter | Qt.AlignLeft, self._label())
        draw_icon(p, "chev", QRectF(r.right() - 22, r.center().y() - 6, 12, 12), qc("sub") if en else qc("faint"), 1.6)


class FieldRow(QWidget):
    """Label on the left, any control on the right."""

    def __init__(self, label_key: str, control: QWidget, depends: str = None, parent=None):
        super().__init__(parent)
        self.setFixedHeight(36)
        self.depends = depends
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 0, 2, 0)
        self.label = QLabel()
        self.label.setFont(ui_font(9.6, QFont.Medium))
        on_lang(lambda: self.label.setText(tr(label_key)))
        lay.addWidget(self.label)
        lay.addStretch(1)
        lay.addWidget(control)
        self.control = control
        if depends:
            watch(depends, self._sync)
        self._sync()

    def _sync(self):
        en = True if not self.depends else bool(S.get(self.depends))
        self.setEnabled(en)
        self.label.setStyleSheet(f"color:{C['text'] if en else C['faint']};")


class KeyBind(QWidget):
    MOUSE = {Qt.LeftButton: "LMB", Qt.RightButton: "RMB", Qt.MiddleButton: "MMB",
             Qt.BackButton: "MB4", Qt.ForwardButton: "MB5"}

    def __init__(self, key: str, default="RMB", parent=None):
        super().__init__(parent)
        self.key = key
        S.ensure(key, default)
        self.setFixedSize(78, 28)
        self.setCursor(Qt.PointingHandCursor)
        self.setFocusPolicy(Qt.StrongFocus)
        self._listen = False
        self._t = 0
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._blink)
        self.setFont(mono_font(8.6))
        watch(key, self.update)
        on_lang(lambda: self.setToolTip(tr("Click, then press a key or mouse button. Esc — clear")))

    def _blink(self):
        self._t += 1
        self.update()

    def _stop(self):
        self._listen = False
        self._timer.stop()
        self.releaseKeyboard()
        self.update()

    def mousePressEvent(self, e):
        if not self._listen:
            if e.button() == Qt.LeftButton:
                self._listen = True
                self._timer.start(90)
                self.grabKeyboard()
                self.setFocus()
                self.update()
            return
        S.set(self.key, self.MOUSE.get(e.button(), "MB?"))
        self._stop()

    def keyPressEvent(self, e):
        if not self._listen:
            return super().keyPressEvent(e)
        if e.key() == Qt.Key_Escape:
            S.set(self.key, "None")
        else:
            name = QKeySequence(e.key()).toString() or f"0x{e.key():X}"
            S.set(self.key, name.upper()[:8])
        self._stop()

    def focusOutEvent(self, e):
        if self._listen:
            self._stop()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self._listen:
            a = 120 + 100 * abs(math.sin(self._t * 0.35))
            p.setPen(QPen(qc("accent", a), 1.2))
            p.setBrush(qc("accent_dim"))
        else:
            p.setPen(QPen(qc("line2"), 1))
            p.setBrush(qc("field"))
        p.drawRoundedRect(r, rad(7), rad(7))
        p.setFont(self.font())
        p.setPen(qc("accent2") if self._listen else qc("text"))
        txt = "· · ·" if self._listen else f"[ {S.get(self.key)} ]"
        p.drawText(r, Qt.AlignCenter, txt)


class Card(QFrame):
    def __init__(self, title_key: str = "", right: QWidget = None, parent=None, pad=14):
        super().__init__(parent)
        self.setAttribute(Qt.WA_StyledBackground, False)
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(pad, 12, pad - 2, 12)
        self.lay.setSpacing(3)
        if title_key:
            head = QHBoxLayout()
            head.setContentsMargins(0, 0, 0, 6)
            head.setSpacing(8)
            bar = QWidget()
            bar.setFixedSize(3, 14)
            bar.paintEvent = lambda e, b=bar: self._paint_bar(b)
            self.title = QLabel()
            self.title.setFont(ui_font(10.6, QFont.Bold))
            self.title.setStyleSheet(f"color:{C['text']};")
            on_lang(lambda: self.title.setText(tr(title_key)))
            head.addWidget(bar)
            head.addWidget(self.title)
            head.addStretch(1)
            if right is not None:
                head.addWidget(right)
            self.lay.addLayout(head)

    @staticmethod
    def _paint_bar(b):
        p = QPainter(b)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(qc("accent"))
        p.drawRoundedRect(QRectF(b.rect()), 1.5, 1.5)

    def add(self, w):
        self.lay.addWidget(w)
        return w

    def add_layout(self, l):
        self.lay.addLayout(l)
        return l

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, qc("card2"))
        g.setColorAt(1, qc("card"))
        p.setPen(QPen(qc("line"), 1))
        p.setBrush(g)
        p.drawRoundedRect(r, rad(12), rad(12))


class Divider(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(9)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setPen(QPen(qc("line"), 1))
        p.drawLine(4, 4, self.width() - 4, 4)


class SubLabel(QLabel):
    def __init__(self, key: str, parent=None):
        super().__init__(parent)
        self.setFont(ui_font(8, QFont.Bold, 0.8))
        self.setStyleSheet(f"color:{C['muted']}; padding: 6px 4px 2px 4px;")
        on_lang(lambda: self.setText(tr(key).upper()))


class Note(QLabel):
    def __init__(self, key: str, parent=None):
        super().__init__(parent)
        self.setWordWrap(True)
        self.setFont(ui_font(8.4))
        self.setStyleSheet(f"color:{C['muted']}; padding: 2px 4px;")
        on_lang(lambda: self.setText(tr(key)))


class Button(QPushButton):
    def __init__(self, text_key: str, kind="ghost", icon: str = None, parent=None):
        super().__init__(parent)
        self.kind = kind
        self.icon_name = icon
        self.text_key = text_key
        self._hover = False
        self.setCursor(Qt.PointingHandCursor)
        self.setFont(ui_font(9, QFont.DemiBold))
        self.setFixedHeight(32)
        self._ripple = None
        self._rt = QTimer(self)
        self._rt.timeout.connect(self._ripple_tick)
        on_lang(self._relabel)

    def mousePressEvent(self, e):
        self._ripple = [e.position(), time.perf_counter()]
        self._rt.start(16)
        super().mousePressEvent(e)

    def _ripple_tick(self):
        if self._ripple and time.perf_counter() - self._ripple[1] > 0.5:
            self._ripple = None
            self._rt.stop()
        self.update()

    def _relabel(self):
        fm = QFontMetrics(self.font())
        w = fm.horizontalAdvance(tr(self.text_key)) + (44 if self.icon_name else 26)
        self.setMinimumWidth(w)
        self.update()

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        down = self.isDown()
        bstyle = S.get("ui_btn", "Gradient")
        if self.kind == "primary" and bstyle == "Outline":
            p.setPen(QPen(qc("accent2") if self._hover else qc("accent"), 1.3))
            p.setBrush(qc("accent", 60 if self._hover else 28))
            fg = qc("accent2") if not self._hover else qc("white")
        elif self.kind == "primary" and bstyle == "Flat":
            p.setPen(Qt.NoPen)
            p.setBrush(qc("accent2") if self._hover else qc("accent"))
            fg = qc("white")
        elif self.kind == "primary":
            if S.get("ui_glow", True):
                p.setPen(Qt.NoPen)
                p.setBrush(qc("accent", 50 if self._hover else 28))
                p.drawRoundedRect(r.adjusted(-2, -1, 2, 3), rad(10), rad(10))
            g = QLinearGradient(r.topLeft(), r.bottomLeft())
            top = qc("accent2") if self._hover else mix(qc("accent"), qc("accent2"), 0.45)
            g.setColorAt(0, top)
            g.setColorAt(1, qc("accent"))
            p.setPen(Qt.NoPen)
            p.setBrush(qc("accent") if down else g)
            fg = qc("white")
        elif self.kind == "danger":
            p.setPen(QPen(qc("red", 150 if self._hover else 90), 1))
            p.setBrush(qc("red", 60 if self._hover else 26))
            fg = qc("red") if not self._hover else qc("white")
        else:
            p.setPen(QPen(qc("accent", 140) if self._hover else qc("line2"), 1))
            p.setBrush(qc("field") if not self._hover else mix(qc("field"), qc("accent_dim"), 0.5))
            fg = qc("text")
        if not self.isEnabled():
            fg = qc("faint")
        p.drawRoundedRect(r, rad(8), rad(8))
        if self._ripple:
            age = (time.perf_counter() - self._ripple[1]) / 0.5
            p.save()
            clip = QPainterPath()
            clip.addRoundedRect(r, rad(8), rad(8))
            p.setClipPath(clip)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, int(70 * (1 - age))))
            p.drawEllipse(self._ripple[0], r.width() * age, r.width() * age)
            p.restore()
        p.setFont(self.font())
        fm = QFontMetrics(self.font())
        tw = fm.horizontalAdvance(tr(self.text_key))
        total = tw + (20 if self.icon_name else 0)
        x = r.center().x() - total / 2
        if self.icon_name:
            draw_icon(p, self.icon_name, QRectF(x, r.center().y() - 7, 14, 14), fg, 1.5)
            x += 20
        p.setPen(fg)
        p.drawText(QRectF(x, r.top(), tw + 2, r.height()), Qt.AlignVCenter | Qt.AlignLeft, tr(self.text_key))


class Toast(QWidget):
    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.text = ""
        self.kind = "ok"
        self._op = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self._op)
        self._op.setOpacity(0.0)
        self.hide()
        self._hide = QTimer(self)
        self._hide.setSingleShot(True)
        self._hide.timeout.connect(self._fade_out)
        self.setFont(ui_font(9, QFont.DemiBold))

    def show_msg(self, text, kind="ok"):
        self.text, self.kind = text, kind
        fm = QFontMetrics(self.font())
        w = fm.horizontalAdvance(text) + 52
        par = self.parentWidget()
        self.setFixedSize(w, 38)
        end = QPoint(par.width() - w - 22, par.height() - 38 - 22)
        self.move(end + QPoint(0, 14))
        self.show()
        self.raise_()
        g = QParallelAnimationGroup(self)
        a1 = QPropertyAnimation(self._op, b"opacity", self)
        a1.setDuration(220)
        a1.setStartValue(0.0)
        a1.setEndValue(1.0)
        a2 = QPropertyAnimation(self, b"pos", self)
        a2.setDuration(260)
        a2.setStartValue(end + QPoint(0, 14))
        a2.setEndValue(end)
        a2.setEasingCurve(QEasingCurve.OutCubic)
        g.addAnimation(a1)
        g.addAnimation(a2)
        g.start(QPropertyAnimation.DeleteWhenStopped)
        self._hide.start(2300)
        self.update()

    def _fade_out(self):
        a = QPropertyAnimation(self._op, b"opacity", self)
        a.setDuration(300)
        a.setStartValue(1.0)
        a.setEndValue(0.0)
        a.finished.connect(self.hide)
        a.start(QPropertyAnimation.DeleteWhenStopped)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        col = qc("green") if self.kind == "ok" else (qc("red") if self.kind == "err" else qc("accent"))
        p.setPen(QPen(qc("line2"), 1))
        p.setBrush(qc("card2"))
        p.drawRoundedRect(r, rad(10), rad(10))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(col.red(), col.green(), col.blue(), 40))
        p.drawEllipse(QPointF(20, r.center().y()), 10, 10)
        draw_icon(p, "check" if self.kind == "ok" else "dot", QRectF(13, r.center().y() - 7, 14, 14), col, 1.8)
        p.setFont(self.font())
        p.setPen(qc("text"))
        p.drawText(r.adjusted(38, 0, -10, 0), Qt.AlignVCenter, self.text)


def toast(text_key: str, kind="ok", extra: str = ""):
    w = QApplication.instance().property("main_window")
    if w is not None and hasattr(w, "toast"):
        w.toast.show_msg(tr(text_key) + extra, kind)


class Canvas(QWidget):
    """Base for animated preview widgets: runs a ~60 fps timer only while visible."""

    def __init__(self, parent=None, fps=60):
        super().__init__(parent)
        self.t = 0.0
        self._last = time.perf_counter()
        self._timer = QTimer(self)
        self._timer.setInterval(int(1000 / fps))
        self._timer.timeout.connect(self._tick)
        self.setAttribute(Qt.WA_OpaquePaintEvent, False)

    def showEvent(self, e):
        self._last = time.perf_counter()
        self._timer.start()

    def hideEvent(self, e):
        self._timer.stop()

    def _tick(self):
        now = time.perf_counter()
        dt = min(0.05, now - self._last)
        self._last = now
        self.t += dt
        self.step(dt)
        self.update()

    def step(self, dt):
        pass

    @staticmethod
    def frame(p: QPainter, r: QRectF, radius=None):
        radius = rad(10) if radius is None else radius
        """Draws the rounded clip + subtle inner border used by every preview."""
        path = QPainterPath()
        path.addRoundedRect(r, radius, radius)
        p.setClipPath(path)
        return path

    @staticmethod
    def border(p: QPainter, r: QRectF, radius=None):
        radius = rad(10) if radius is None else radius
        p.setClipping(False)
        p.setPen(QPen(qc("line2"), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, radius, radius)

    @staticmethod
    def chip(p: QPainter, x, y, text, color: QColor, dot=True, t=0.0):
        f = ui_font(7.2, QFont.Bold, 0.8)
        p.setFont(f)
        fm = QFontMetrics(f)
        w = fm.horizontalAdvance(text) + (22 if dot else 14)
        r = QRectF(x, y, w, 18)
        p.setPen(QPen(QColor(color.red(), color.green(), color.blue(), 90), 1))
        p.setBrush(QColor(8, 11, 17, 200))
        p.drawRoundedRect(r, 9, 9)
        tx = x + 7
        if dot:
            a = 140 + 115 * abs(math.sin(t * 2.4))
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(color.red(), color.green(), color.blue(), int(a)))
            p.drawEllipse(QPointF(x + 10, y + 9), 3, 3)
            tx = x + 17
        p.setPen(color)
        p.drawText(QRectF(tx, y, w, 18), Qt.AlignVCenter | Qt.AlignLeft, text)
        return w


# ───────────────────────────────────────────────────────── mannequin ──
BONES = [("head", "neck"), ("neck", "chest"), ("chest", "spine"), ("spine", "pelvis"),
         ("neck", "l_sh"), ("l_sh", "l_el"), ("l_el", "l_ha"),
         ("neck", "r_sh"), ("r_sh", "r_el"), ("r_el", "r_ha"),
         ("pelvis", "l_hip"), ("l_hip", "l_kn"), ("l_kn", "l_ft"),
         ("pelvis", "r_hip"), ("r_hip", "r_kn"), ("r_kn", "r_ft")]
LIMBS = [("l_hip", "l_kn", 0.074), ("l_kn", "l_ft", 0.060), ("r_hip", "r_kn", 0.074), ("r_kn", "r_ft", 0.060),
         ("l_sh", "l_el", 0.052), ("l_el", "l_ha", 0.044), ("r_sh", "r_el", 0.052), ("r_el", "r_ha", 0.044)]


def pose(t: float, phase: float = 0.0, walk: float = 0.0) -> dict:
    """Joint positions in body units: x around 0, y from -1 (top of head) to 0 (feet)."""
    br = math.sin(t * 1.7 + phase) * 0.005
    sw = math.sin(t * 0.7 + phase) * 0.008
    arm = math.sin(t * 1.1 + phase) * 0.010
    wk = math.sin(t * 6.0 + phase) * walk
    J = {
        "head": (sw * 0.7, -0.915 + br), "neck": (sw * 0.55, -0.828 + br),
        "chest": (sw * 0.45, -0.735 + br), "spine": (sw * 0.3, -0.62 + br * 0.6),
        "pelvis": (sw * 0.1, -0.505),
        "l_sh": (-0.118 + sw * 0.45, -0.795 + br), "r_sh": (0.118 + sw * 0.45, -0.795 + br),
        "l_el": (-0.152 - wk * 0.01, -0.638 + arm - wk * 0.03), "r_el": (0.152 + wk * 0.01, -0.638 - arm + wk * 0.03),
        "l_ha": (-0.168 + wk * 0.02, -0.488 + arm * 1.4 - wk * 0.05), "r_ha": (0.168 - wk * 0.02, -0.488 - arm * 1.4 + wk * 0.05),
        "l_hip": (-0.066, -0.492), "r_hip": (0.066, -0.492),
        "l_kn": (-0.074 + wk * 0.035, -0.258), "r_kn": (0.074 - wk * 0.035, -0.258),
        "l_ft": (-0.084 + wk * 0.07, -0.016 + max(0, wk) * 0.02), "r_ft": (0.084 - wk * 0.07, -0.016 + max(0, -wk) * 0.02),
    }
    return J


def to_screen(J: dict, ox: float, oy: float, sc: float, mirror: float = 1.0) -> dict:
    return {k: QPointF(ox + x * sc * mirror, oy + y * sc) for k, (x, y) in J.items()}


def body_rect(P: dict, sc: float) -> QRectF:
    xs = [p.x() for p in P.values()]
    ys = [p.y() for p in P.values()]
    pad = 0.07 * sc
    return QRectF(QPointF(min(xs) - pad, min(ys) - 0.085 * sc), QPointF(max(xs) + pad, max(ys) + 0.02 * sc))


def _tapered(a: QPointF, b: QPointF, ra: float, rb: float, bulge: float = 0.0, n: int = 10) -> QPainterPath:
    dx, dy = b.x() - a.x(), b.y() - a.y()
    L = math.hypot(dx, dy) or 1e-6
    ux, uy = dx / L, dy / L
    nx, ny = -uy, ux
    left, right = [], []
    for i in range(n + 1):
        t = i / n
        r = ra + (rb - ra) * t + bulge * math.sin(math.pi * t) ** 1.3
        cx, cy = a.x() + dx * t, a.y() + dy * t
        left.append(QPointF(cx + nx * r, cy + ny * r))
        right.append(QPointF(cx - nx * r, cy - ny * r))
    path = QPainterPath(left[0])
    for q in left[1:]:
        path.lineTo(q)
    for k in range(1, 8):
        th = math.pi * k / 8
        path.lineTo(QPointF(b.x() + (nx * math.cos(th) + ux * math.sin(th)) * rb,
                            b.y() + (ny * math.cos(th) + uy * math.sin(th)) * rb))
    for q in reversed(right):
        path.lineTo(q)
    for k in range(1, 8):
        th = math.pi * k / 8
        path.lineTo(QPointF(a.x() + (-nx * math.cos(th) - ux * math.sin(th)) * ra,
                            a.y() + (-ny * math.cos(th) - uy * math.sin(th)) * ra))
    path.closeSubpath()
    return path


def _smooth_closed(pts) -> QPainterPath:
    n = len(pts)
    path = QPainterPath(QPointF((pts[-1].x() + pts[0].x()) / 2, (pts[-1].y() + pts[0].y()) / 2))
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        path.quadTo(a, QPointF((a.x() + b.x()) / 2, (a.y() + b.y()) / 2))
    path.closeSubpath()
    return path


def _torso(P: dict, sc: float) -> QPainterPath:
    """Anatomical torso: trapezius slope, deltoids, chest, rib cage, waist, hips."""
    nk, ch, sp, pv = P["neck"], P["chest"], P["spine"], P["pelvis"]
    ls, rs = P["l_sh"], P["r_sh"]

    def S(base, dx, dy):
        return QPointF(base.x() + dx * sc, base.y() + dy * sc)
    right = [S(nk, 0.030, 0.004), S(nk, 0.060, 0.020), S(rs, -0.010, -0.018), S(rs, 0.026, -0.004),
             S(rs, 0.030, 0.030), S(ch, 0.104, 0.040), S(sp, 0.096, -0.020), S(sp, 0.082, 0.050),
             S(pv, 0.092, -0.010), S(pv, 0.098, 0.030), S(pv, 0.070, 0.062), S(pv, 0.010, 0.070)]
    left = [S(pv, -0.010, 0.070), S(pv, -0.070, 0.062), S(pv, -0.098, 0.030), S(pv, -0.092, -0.010),
            S(sp, -0.082, 0.050), S(sp, -0.096, -0.020), S(ch, -0.104, 0.040), S(ls, -0.030, 0.030),
            S(ls, -0.026, -0.004), S(ls, 0.010, -0.018), S(nk, -0.060, 0.020), S(nk, -0.030, 0.004)]
    return _smooth_closed(right + left)


def _head(P: dict, sc: float) -> QPainterPath:
    h = P["head"]

    def S(dx, dy):
        return QPointF(h.x() + dx * sc, h.y() + dy * sc)
    pts = [S(0, -0.072), S(0.042, -0.064), S(0.058, -0.030), S(0.060, 0.006), S(0.052, 0.034),
           S(0.034, 0.060), S(0.0, 0.072), S(-0.034, 0.060), S(-0.052, 0.034), S(-0.060, 0.006),
           S(-0.058, -0.030), S(-0.042, -0.064)]
    return _smooth_closed(pts)


def _foot(ft: QPointF, side: float, sc: float) -> QPainterPath:
    path = QPainterPath(QPointF(ft.x() - 0.024 * sc, ft.y() - 0.03 * sc))
    path.cubicTo(QPointF(ft.x() - 0.034 * sc, ft.y() + 0.0 * sc), QPointF(ft.x() - 0.03 * sc, ft.y() + 0.018 * sc),
                 QPointF(ft.x() + side * 0.004 * sc - 0.012 * sc, ft.y() + 0.02 * sc))
    path.lineTo(QPointF(ft.x() + 0.016 * sc, ft.y() + 0.02 * sc))
    path.cubicTo(QPointF(ft.x() + 0.034 * sc, ft.y() + 0.018 * sc), QPointF(ft.x() + 0.034 * sc, ft.y()),
                 QPointF(ft.x() + 0.024 * sc, ft.y() - 0.03 * sc))
    path.closeSubpath()
    return path


def body_parts(P: dict, sc: float, gear: str = "pmc") -> list:
    parts = []
    for side, k in ((-1, "l"), (1, "r")):
        hip, kn, ft = P[k + "_hip"], P[k + "_kn"], P[k + "_ft"]
        hip2 = QPointF(hip.x() + side * 0.004 * sc, hip.y() - 0.008 * sc)
        parts.append(_tapered(hip2, kn, 0.049 * sc, 0.031 * sc, 0.008 * sc))
        ank = QPointF(ft.x(), ft.y() - 0.03 * sc)
        parts.append(_tapered(kn, ank, 0.033 * sc, 0.018 * sc, 0.010 * sc))
        parts.append(_foot(ft, side, sc))
    parts.append(_torso(P, sc))
    for side, k in ((-1, "l"), (1, "r")):
        sh, el, ha = P[k + "_sh"], P[k + "_el"], P[k + "_ha"]
        sh2 = QPointF(sh.x() + side * 0.012 * sc, sh.y() + 0.012 * sc)
        parts.append(_tapered(sh2, el, 0.034 * sc, 0.024 * sc, 0.007 * sc))
        parts.append(_tapered(el, ha, 0.025 * sc, 0.016 * sc, 0.006 * sc))
        d = QPointF(ha.x() - el.x(), ha.y() - el.y())
        L = math.hypot(d.x(), d.y()) or 1
        tip = QPointF(ha.x() + d.x() / L * 0.055 * sc, ha.y() + d.y() / L * 0.055 * sc)
        parts.append(_tapered(ha, tip, 0.018 * sc, 0.014 * sc, 0.004 * sc))
    nk = P["neck"]
    parts.append(_tapered(QPointF(nk.x(), nk.y() + 0.01 * sc), QPointF(P["head"].x(), P["head"].y() + 0.03 * sc),
                          0.027 * sc, 0.024 * sc))
    parts.append(_head(P, sc))
    h = P["head"]

    def H(dx, dy):
        return QPointF(h.x() + dx * sc, h.y() + dy * sc)
    if gear in ("pmc", "boss"):
        parts.append(_smooth_closed([H(0.0, -0.092), H(0.048, -0.084), H(0.071, -0.046), H(0.073, -0.004),
                                     H(0.066, 0.012), H(-0.066, 0.012), H(-0.073, -0.004), H(-0.071, -0.046), H(-0.048, -0.084)]))
    if gear == "pmc":
        for s_ in (-1, 1):
            cup = QPainterPath()
            cup.addEllipse(H(s_ * 0.066, 0.014), 0.019 * sc, 0.028 * sc)
            parts.append(cup)
        ls, rs = P["l_sh"], P["r_sh"]
        pack = QPainterPath()
        pack.addRoundedRect(QRectF(ls.x() + 0.02 * sc, ls.y() - 0.05 * sc, rs.x() - ls.x() - 0.04 * sc, 0.2 * sc), 0.03 * sc, 0.03 * sc)
        parts.insert(0, pack)
    if gear == "scav":
        parts.append(_smooth_closed([H(0.0, -0.084), H(0.05, -0.074), H(0.066, -0.03), H(0.064, 0.01),
                                     H(-0.064, 0.01), H(-0.066, -0.03), H(-0.05, -0.074)]))
    return parts


def _gear_details(p: QPainter, P: dict, sc: float, gear: str, line: QColor, fill: QColor):
    if gear not in ("pmc", "boss", "scav"):
        return
    ch, sp, pv, h = P["chest"], P["spine"], P["pelvis"], P["head"]
    w = max(0.8, sc * 0.0045)
    p.setPen(QPen(line, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    if gear in ("pmc", "boss"):
        pc = QRectF(ch.x() - 0.088 * sc, ch.y() - 0.03 * sc, 0.176 * sc, sp.y() - ch.y() + 0.08 * sc)
        p.setBrush(fill)
        p.drawRoundedRect(pc, 0.018 * sc, 0.018 * sc)
        for i in range(3):
            mr = QRectF(pc.left() + 0.012 * sc + i * 0.054 * sc, pc.bottom() - 0.07 * sc, 0.044 * sc, 0.062 * sc)
            p.drawRoundedRect(mr, 0.008 * sc, 0.008 * sc)
            p.drawLine(QPointF(mr.left(), mr.top() + 0.016 * sc), QPointF(mr.right(), mr.top() + 0.016 * sc))
        p.drawLine(QPointF(pc.left() + 0.02 * sc, pc.top() + 0.03 * sc), QPointF(pc.right() - 0.02 * sc, pc.top() + 0.03 * sc))
        for s_ in (-1, 1):
            p.drawLine(QPointF(ch.x() + s_ * 0.05 * sc, pc.top()), QPointF(ch.x() + s_ * 0.06 * sc, ch.y() - 0.07 * sc))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(h.x() - 0.073 * sc, h.y() - 0.092 * sc, 0.146 * sc, 0.2 * sc), 20 * 16, 140 * 16)
        p.drawLine(QPointF(h.x() - 0.068 * sc, h.y() + 0.004 * sc), QPointF(h.x() + 0.068 * sc, h.y() + 0.004 * sc))
        p.setBrush(fill)
        p.drawRoundedRect(QRectF(h.x() - 0.016 * sc, h.y() - 0.086 * sc, 0.032 * sc, 0.022 * sc), 0.005 * sc, 0.005 * sc)
    else:
        p.setBrush(Qt.NoBrush)
        p.drawLine(QPointF(h.x() - 0.064 * sc, h.y() + 0.006 * sc), QPointF(h.x() + 0.064 * sc, h.y() + 0.006 * sc))
        p.drawLine(QPointF(ch.x() - 0.07 * sc, ch.y() + 0.0 * sc), QPointF(ch.x() + 0.05 * sc, sp.y() + 0.05 * sc))
    p.setBrush(fill)
    belt = QRectF(pv.x() - 0.094 * sc, pv.y() - 0.016 * sc, 0.188 * sc, 0.024 * sc)
    p.drawRect(belt)
    for s_ in (-1, 1):
        p.drawRoundedRect(QRectF(pv.x() + s_ * 0.07 * sc - 0.018 * sc, pv.y() - 0.02 * sc, 0.036 * sc, 0.04 * sc), 0.006 * sc, 0.006 * sc)


def silhouette(P: dict, sc: float, parts=None) -> QPainterPath:
    parts = parts or body_parts(P, sc)
    sil = QPainterPath()
    for pth in parts:
        sil = sil.united(pth)
    return sil.simplified()


def _relief(p: QPainter, P: dict, sc: float, col: QColor):
    """Anatomy lines: collarbones, chest, abs, deltoids, knees, calves, quads."""
    nk, ch, sp, pv = P["neck"], P["chest"], P["spine"], P["pelvis"]

    def S(base, dx, dy):
        return QPointF(base.x() + dx * sc, base.y() + dy * sc)
    w = max(0.7, sc * 0.0035)
    p.setBrush(Qt.NoBrush)
    p.setPen(QPen(col, w, Qt.SolidLine, Qt.RoundCap))
    for s in (-1, 1):
        cl = QPainterPath(S(nk, s * 0.012, 0.03))
        cl.quadTo(S(nk, s * 0.05, 0.024), S(nk, s * 0.094, 0.03))
        p.drawPath(cl)
        pec = QPainterPath(S(ch, s * 0.004, 0.044))
        pec.cubicTo(S(ch, s * 0.04, 0.066), S(ch, s * 0.084, 0.052), S(ch, s * 0.098, 0.018))
        p.drawPath(pec)
        side = "l" if s < 0 else "r"
        sh, el = P[side + "_sh"], P[side + "_el"]
        dl = QPainterPath(S(sh, -s * 0.018, 0.02))
        dl.quadTo(QPointF((sh.x() + el.x()) / 2 + -s * 0.01 * sc, (sh.y() + el.y()) / 2 - 0.02 * sc),
                  QPointF((sh.x() + el.x()) / 2 + s * 0.022 * sc, (sh.y() + el.y()) / 2 + 0.004 * sc))
        p.drawPath(dl)
        kn = P[side + "_kn"]
        p.drawArc(QRectF(kn.x() - 0.016 * sc, kn.y() - 0.02 * sc, 0.032 * sc, 0.03 * sc), 200 * 16, 140 * 16)
        hip = P[side + "_hip"]
        q = QPainterPath(S(hip, -s * 0.01, 0.03))
        q.quadTo(QPointF((hip.x() + kn.x()) / 2 - s * 0.012 * sc, (hip.y() + kn.y()) / 2),
                 QPointF(kn.x() - s * 0.012 * sc, kn.y() - 0.03 * sc))
        p.drawPath(q)
        ft = P[side + "_ft"]
        c = QPainterPath(QPointF(kn.x() + s * 0.022 * sc, kn.y() + 0.03 * sc))
        c.quadTo(QPointF(kn.x() + s * 0.03 * sc, (kn.y() + ft.y()) / 2 - 0.02 * sc),
                 QPointF(ft.x() + s * 0.014 * sc, (kn.y() + ft.y()) / 2 + 0.04 * sc))
        p.drawPath(c)
        ob = QPainterPath(S(sp, s * 0.08, 0.0))
        ob.quadTo(S(sp, s * 0.07, 0.07), S(pv, s * 0.03, 0.05))
        p.drawPath(ob)
    p.drawLine(S(ch, 0, 0.03), S(pv, 0, 0.03))
    for i, dy in enumerate((0.0, 0.036, 0.072)):
        y = sp.y() - 0.025 * sc + dy * sc
        p.drawLine(QPointF(sp.x() - 0.034 * sc, y), QPointF(sp.x() - 0.006 * sc, y + 0.004 * sc))
        p.drawLine(QPointF(sp.x() + 0.006 * sc, y + 0.004 * sc), QPointF(sp.x() + 0.034 * sc, y))


def _ccw(path: QPainterPath) -> QPainterPath:
    poly = path.toFillPolygon()
    area = 0.0
    n = poly.count()
    for i in range(n):
        a, b = poly.at(i), poly.at((i + 1) % n)
        area += a.x() * b.y() - b.x() * a.y()
    return path if area >= 0 else path.toReversed()


def _limb_lines(p: QPainter, P: dict, sc: float, col: QColor):
    """Inner contour of the arms against the torso and hip creases."""
    w = max(0.8, sc * 0.0042)
    p.setPen(QPen(col, w, Qt.SolidLine, Qt.RoundCap))
    p.setBrush(Qt.NoBrush)
    for side, k in ((-1, "l"), (1, "r")):
        sh, el, ha = P[k + "_sh"], P[k + "_el"], P[k + "_ha"]
        a = QPointF(sh.x() - side * 0.016 * sc, sh.y() + 0.05 * sc)
        b = QPointF(el.x() - side * 0.024 * sc, el.y())
        c = QPointF(ha.x() - side * 0.016 * sc, ha.y())
        path = QPainterPath(a)
        path.quadTo(QPointF((a.x() + b.x()) / 2 - side * 0.004 * sc, (a.y() + b.y()) / 2), b)
        path.quadTo(QPointF((b.x() + c.x()) / 2 - side * 0.002 * sc, (b.y() + c.y()) / 2), c)
        p.drawPath(path)
        pv, hip = P["pelvis"], P[k + "_hip"]
        cr = QPainterPath(QPointF(pv.x() + side * 0.088 * sc, pv.y() - 0.005 * sc))
        cr.quadTo(QPointF(hip.x() + side * 0.01 * sc, pv.y() + 0.045 * sc), QPointF(pv.x() + side * 0.012 * sc, pv.y() + 0.07 * sc))
        p.drawPath(cr)


def draw_body(p: QPainter, P: dict, sc: float, mode: str = "model", color: QColor = None, t: float = 0.0, gear: str = "pmc"):
    parts = [_ccw(pth) for pth in body_parts(P, sc, gear)]
    sil = QPainterPath()
    sil.setFillRule(Qt.WindingFill)
    for pth in parts:
        sil.addPath(pth)
    br = sil.boundingRect()
    rim = max(1.1, sc * 0.0055)

    def fill(brush):
        p.setPen(Qt.NoPen)
        p.setBrush(brush)
        p.drawPath(sil)

    def outer_stroke(col, w):
        # stroke every part, the fill drawn afterwards hides the inner halves → clean outer contour
        p.setPen(QPen(col, w, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
        p.setBrush(Qt.NoBrush)
        p.drawPath(sil)
    p.save()
    if mode == "model":
        g = QLinearGradient(br.topLeft(), br.topRight())
        g.setColorAt(0.0, mix(QColor("#4F7F5A"), qc("accent"), 0.18))
        g.setColorAt(0.35, QColor("#284A31"))
        g.setColorAt(0.72, QColor("#16291B"))
        g.setColorAt(1.0, QColor("#0C1810"))
        for w, a in ((rim * 6, 14), (rim * 3.6, 26)):
            outer_stroke(qc("accent", a), w)
        outer_stroke(qc("accent2", 225), rim * 2)
        fill(g)
        hl = QRadialGradient(QPointF(br.center().x() - br.width() * 0.15, br.top() + br.height() * 0.28), br.height() * 0.45)
        hl.setColorAt(0, QColor(180, 255, 190, 55))
        hl.setColorAt(1, QColor(180, 255, 190, 0))
        fill(hl)
        p.setClipPath(sil)
        _limb_lines(p, P, sc, QColor(6, 12, 26, 150))
        _relief(p, P, sc, qc("accent2", 80))
        _gear_details(p, P, sc, gear, qc("accent2", 150), QColor(10, 22, 13, 150))
        h = P["head"]
        visor = QRectF(h.x() - 0.04 * sc, h.y() - 0.016 * sc, 0.08 * sc, 0.024 * sc)
        p.setPen(Qt.NoPen)
        p.setBrush(qc("accent2", 140))
        p.drawRoundedRect(visor, visor.height() / 2, visor.height() / 2)
        p.setPen(QPen(QColor(255, 255, 255, 11), 1))
        y = br.top() + ((t * 40) % 5)
        while y < br.bottom():
            p.drawLine(QPointF(br.left(), y), QPointF(br.right(), y))
            y += 5
    else:
        col = QColor(color) if color is not None else qc("accent")
        if mode == "glow":
            for w, a in ((14, 18), (9, 34), (5, 60)):
                outer_stroke(QColor(col.red(), col.green(), col.blue(), a), w)
            outer_stroke(col.lighter(140), 2.6)
            fill(QColor(col.red(), col.green(), col.blue(), 255))
            fill(QColor(0, 0, 0, 70))
            p.setClipPath(sil)
            _limb_lines(p, P, sc, QColor(255, 255, 255, 60))
            _relief(p, P, sc, QColor(255, 255, 255, 75))
        elif mode == "flat":
            fill(QColor(col.red(), col.green(), col.blue(), 225))
        elif mode == "wire":
            outer_stroke(col, 2.8)
            fill(QColor("#0B111C"))
            fill(QColor(col.red(), col.green(), col.blue(), 30))
            p.setClipPath(sil)
            p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 140), 1))
            y = br.top() + ((t * 30) % 4)
            while y < br.bottom():
                p.drawLine(QPointF(br.left(), y), QPointF(br.right(), y))
                y += 4
            _relief(p, P, sc, QColor(col.red(), col.green(), col.blue(), 200))
        elif mode == "ghost":
            p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 110), 1, Qt.DashLine))
            p.setBrush(QColor(col.red(), col.green(), col.blue(), 22))
            p.drawPath(sil)
    p.restore()
    return sil


def draw_skeleton(p: QPainter, P: dict, col: QColor, width=1.5, joints=True):
    p.save()
    p.setPen(QPen(QColor(0, 0, 0, 170), width + 2, Qt.SolidLine, Qt.RoundCap))
    for a, b in BONES:
        p.drawLine(P[a], P[b])
    p.setPen(QPen(col, width, Qt.SolidLine, Qt.RoundCap))
    for a, b in BONES:
        p.drawLine(P[a], P[b])
    if joints:
        p.setPen(QPen(QColor(0, 0, 0, 160), 1))
        p.setBrush(col)
        for k in ("neck", "l_el", "r_el", "l_kn", "r_kn", "pelvis", "l_sh", "r_sh", "l_hip", "r_hip"):
            p.drawEllipse(P[k], 1.9, 1.9)
    p.restore()


def draw_box(p: QPainter, r: QRectF, col: QColor, style="Corner", fill=False, yaw=0.0, width=1.4):
    p.save()
    if fill:
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, QColor(col.red(), col.green(), col.blue(), 10))
        g.setColorAt(1, QColor(col.red(), col.green(), col.blue(), 55))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRect(r)
    p.setBrush(Qt.NoBrush)

    def stroke(lines):
        p.setPen(QPen(QColor(0, 0, 0, 190), width + 2, Qt.SolidLine, Qt.SquareCap))
        for a, b in lines:
            p.drawLine(a, b)
        p.setPen(QPen(col, width, Qt.SolidLine, Qt.SquareCap))
        for a, b in lines:
            p.drawLine(a, b)

    if style == "Corner":
        lx, ly = r.width() * 0.28, r.height() * 0.16
        tl, tr_, bl, br = r.topLeft(), r.topRight(), r.bottomLeft(), r.bottomRight()
        stroke([(tl, tl + QPointF(lx, 0)), (tl, tl + QPointF(0, ly)),
                (tr_, tr_ - QPointF(lx, 0)), (tr_, tr_ + QPointF(0, ly)),
                (bl, bl + QPointF(lx, 0)), (bl, bl - QPointF(0, ly)),
                (br, br - QPointF(lx, 0)), (br, br - QPointF(0, ly))])
    elif style == "3D":
        d = r.width() * 0.45
        dx, dy = math.cos(yaw) * d * 0.55, -math.sin(yaw) * d * 0.25 - d * 0.18
        f = [r.topLeft(), r.topRight(), r.bottomRight(), r.bottomLeft()]
        b = [q + QPointF(dx, dy) for q in f]
        lines = [(f[i], f[(i + 1) % 4]) for i in range(4)] + [(b[i], b[(i + 1) % 4]) for i in range(4)] + [(f[i], b[i]) for i in range(4)]
        stroke(lines)
    else:
        stroke([(r.topLeft(), r.topRight()), (r.topRight(), r.bottomRight()),
                (r.bottomRight(), r.bottomLeft()), (r.bottomLeft(), r.topLeft())])
    p.restore()


def draw_vbar(p: QPainter, r: QRectF, frac: float, c_hi: QColor, c_lo: QColor):
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 200))
    p.drawRect(r.adjusted(-1, -1, 1, 1))
    h = r.height() * max(0.0, min(1.0, frac))
    fr = QRectF(r.left(), r.bottom() - h, r.width(), h)
    p.setBrush(mix(c_lo, c_hi, frac))
    p.drawRect(fr)
    p.restore()


def draw_hbar(p: QPainter, r: QRectF, frac: float, col: QColor):
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(0, 0, 0, 200))
    p.drawRect(r.adjusted(-1, -1, 1, 1))
    p.setBrush(col)
    p.drawRect(QRectF(r.left(), r.top(), r.width() * max(0.0, min(1.0, frac)), r.height()))
    p.restore()


def scene_backdrop(p: QPainter, r: QRectF, t: float, horizon=0.62, grid=True):
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0, QColor("#111B2C"))
    g.setColorAt(horizon, QColor("#0C1320"))
    g.setColorAt(1, QColor("#090E17"))
    p.fillRect(r, g)
    glow = QRadialGradient(QPointF(r.center().x(), r.top() + r.height() * 0.35), r.height() * 0.75)
    glow.setColorAt(0, qc("accent", 38))
    glow.setColorAt(1, qc("accent", 0))
    p.fillRect(r, glow)
    if grid:
        hy = r.top() + r.height() * horizon
        vp = QPointF(r.center().x(), r.top() + r.height() * (horizon - 0.32))
        p.setPen(QPen(qc("accent", 26), 1))
        for i in range(-9, 10):
            x = r.center().x() + i * r.width() * 0.16
            p.drawLine(QPointF(vp.x() + (x - vp.x()) * ((hy - vp.y()) / (r.bottom() - vp.y())), hy), QPointF(x, r.bottom()))
        k = 0
        y = hy
        step = 4.0
        while y < r.bottom():
            p.setPen(QPen(qc("accent", 18 + k * 2), 1))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            y += step
            step *= 1.35
            k += 1


def vignette(p: QPainter, r: QRectF):
    v = QRadialGradient(r.center(), max(r.width(), r.height()) * 0.72)
    v.setColorAt(0.55, QColor(0, 0, 0, 0))
    v.setColorAt(1.0, QColor(0, 0, 0, 150))
    p.fillRect(r, v)


# ─────────────────────────────────────────────────────── ESP preview ──
# ─────────────────────────────────────────── optional user model images ──
def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(sys.argv[0]).resolve().parent


_MODEL_CACHE = {}


def model_pixmap(kind: str):
    """Looks for assets/<kind>.png (or assets/model.png) next to the program or in the data folder."""
    for base in (app_dir() / "assets", DATA_DIR / "assets"):
        for name in (f"{kind}.png", "model.png"):
            f = base / name
            try:
                if f.exists():
                    key = (str(f), f.stat().st_mtime)
                    if key not in _MODEL_CACHE:
                        img = QImage(str(f))
                        if img.isNull():
                            continue
                        # crop transparent margins so feet / head line up with the skeleton
                        rect = _opaque_rect(img)
                        _MODEL_CACHE[key] = QPixmap.fromImage(img.copy(rect))
                    return _MODEL_CACHE[key]
            except Exception:
                pass
    return None


def _opaque_rect(img: QImage):
    from PySide6.QtCore import QRect
    if not img.hasAlphaChannel():
        return img.rect()
    small = img.scaled(max(1, img.width() // 4), max(1, img.height() // 4))
    xs, ys = [], []
    for y in range(small.height()):
        for x in range(small.width()):
            if QColor(small.pixel(x, y)).alpha() > 20 or (small.pixel(x, y) >> 24) > 20:
                xs.append(x)
                ys.append(y)
    if not xs:
        return img.rect()
    k = img.width() / small.width()
    return QRect(int(min(xs) * k), int(min(ys) * k), int((max(xs) - min(xs) + 1) * k), int((max(ys) - min(ys) + 1) * k)).intersected(img.rect())


def draw_model_image(p: QPainter, pm: QPixmap, cx: float, feet: float, height: float, mode="model", tint=None) -> QRectF:
    w = height * pm.width() / max(1, pm.height())
    rect = QRectF(cx - w / 2, feet - height, w, height)
    if mode == "model":
        p.drawPixmap(rect, pm, QRectF(pm.rect()))
        return rect
    img = QImage(pm.size(), QImage.Format_ARGB32_Premultiplied)
    img.fill(Qt.transparent)
    q = QPainter(img)
    q.drawPixmap(0, 0, pm)
    q.setCompositionMode(QPainter.CompositionMode_SourceIn)
    col = QColor(tint or qc("accent"))
    col.setAlpha(230 if mode == "flat" else 170)
    q.fillRect(img.rect(), col)
    q.end()
    if mode == "glow":
        for d, a in ((6, 0.18), (3, 0.3)):
            p.setOpacity(a)
            for dx, dy in ((d, 0), (-d, 0), (0, d), (0, -d)):
                p.drawImage(rect.translated(dx, dy), img)
        p.setOpacity(1.0)
        p.drawPixmap(rect, pm, QRectF(pm.rect()))
        p.setOpacity(0.55)
    p.drawImage(rect, img)
    p.setOpacity(1.0)
    return rect


class EspPreview(Canvas):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.mode = "p"     # p = players, n = npc, l = loot
        self.yaw = 0.6
        self._drag = None
        self.hp = 1.0
        self.armor = 0.7
        self.setMinimumHeight(300)
        self.setCursor(Qt.OpenHandCursor)
        on_lang(lambda: self.setToolTip(tr("Drag to rotate the 3D box")))

    def k(self, name, default=False):
        return S.get(f"esp_{self.mode}_{name}", default)

    def mousePressEvent(self, e):
        self._drag = e.position().x()
        self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            dx = e.position().x() - self._drag
            self._drag = e.position().x()
            self.yaw += dx * 0.02

    def mouseReleaseEvent(self, e):
        self._drag = None
        self.setCursor(Qt.OpenHandCursor)

    def step(self, dt):
        if self._drag is None:
            self.yaw += dt * 0.35
        cyc = (self.t * 0.12) % 1.0
        self.hp = 1.0 - 0.62 * math.sin(cyc * math.pi) ** 2
        self.armor = 0.55 + 0.25 * math.sin(self.t * 0.4)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.TextAntialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        self.frame(p, r)
        scene_backdrop(p, r, self.t, horizon=0.78)
        if self.mode == "l":
            self._paint_loot(p, r)
        else:
            self._paint_actor(p, r)
        vignette(p, r)
        tag = {"p": "PLAYER", "n": "NPC", "l": "LOOT"}[self.mode]
        self.chip(p, r.left() + 10, r.top() + 10, tr("PREVIEW") + " · " + tr(tag), qc("accent2"), True, self.t)
        on = self.k("enable", True)
        st = tr("ACTIVE") if on else tr("DISABLED")
        p.setFont(ui_font(7.2, QFont.Bold, 0.8))
        w = QFontMetrics(p.font()).horizontalAdvance(st) + 22
        self.chip(p, r.right() - w - 10, r.top() + 10, st, qc("green") if on else qc("red"), True, self.t)
        self.border(p, r)

    def _paint_actor(self, p: QPainter, r: QRectF):
        on = self.k("enable", True)
        npc = self.mode == "n"
        sc = r.height() * 0.64
        ox = r.center().x()
        oy = r.top() + r.height() * 0.86
        # floor glow
        fg = QRadialGradient(QPointF(ox, oy), sc * 0.32)
        fg.setColorAt(0, qc("accent", 80))
        fg.setColorAt(1, qc("accent", 0))
        p.setPen(Qt.NoPen)
        p.setBrush(fg)
        p.drawEllipse(QPointF(ox, oy), sc * 0.32, sc * 0.07)
        p.setPen(QPen(qc("accent2", 90), 1))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(QPointF(ox, oy), sc * 0.2, sc * 0.04)
        J = pose(self.t, 0.0)
        P = to_screen(J, ox, oy, sc)
        box = body_rect(P, sc)

        # off-screen arrows (demo enemies outside view)
        if on and self.k("offscreen"):
            col = QColor(S.get(f"esp_{self.mode}_offscreen_c", "#F04D58"))
            for side, yy in ((-1, 0.38), (1, 0.62)):
                a = 150 + 100 * math.sin(self.t * 3 + side)
                cx = r.left() + 18 if side < 0 else r.right() - 18
                cy = r.top() + r.height() * yy
                poly = QPolygonF([QPointF(cx + side * 8, cy), QPointF(cx - side * 4, cy - 8), QPointF(cx - side * 4, cy + 8)])
                p.setPen(QPen(QColor(0, 0, 0, 160), 1))
                p.setBrush(QColor(col.red(), col.green(), col.blue(), int(a)))
                p.drawPolygon(poly)
                p.setFont(mono_font(7))
                lab = f"{int(48 + 30 * (side + 1))}m"
                shadow_text(p, cx - side * 4 - (22 if side > 0 else -6), cy + 20, lab, qc("sub"))

        # snapline
        if on and self.k("snap"):
            col = QColor(S.get(f"esp_{self.mode}_snap_c", "#FFFFFF"))
            frm = S.get(f"esp_{self.mode}_snap_from", "Bottom")
            start = {"Bottom": QPointF(r.center().x(), r.bottom()), "Top": QPointF(r.center().x(), r.top()),
                     "Center": r.center()}[frm]
            end = QPointF(box.center().x(), box.bottom() if frm != "Top" else box.top())
            p.setPen(QPen(QColor(0, 0, 0, 150), 2.6))
            p.drawLine(start, end)
            p.setPen(QPen(col, 1.2))
            p.drawLine(start, end)

        # body / chams (user PNG model if present, otherwise the hologram)
        pm = model_pixmap("boss" if npc else "pmc")
        style, col = "model", None
        if on and self.k("chams"):
            style = {"Flat": "flat", "Glow": "glow", "Wireframe": "wire"}.get(S.get(f"esp_{self.mode}_chams_style", "Glow"), "glow")
            col = QColor(S.get(f"esp_{self.mode}_chams_c", "#FF6B3D" if not npc else "#F4BE45"))
        if pm is not None:
            box = draw_model_image(p, pm, ox, oy, sc * 1.02, style if style != "wire" else "flat", col).adjusted(-3, -3, 3, 2)
        else:
            draw_body(p, P, sc, style, col, self.t, "boss" if npc else "pmc")

        if not on:
            p.setFont(ui_font(10, QFont.Bold, 1.2))
            centered_text(p, r.center().x(), r.top() + r.height() * 0.18, tr("ESP DISABLED"), qc("muted"))
            return

        if self.k("skeleton"):
            draw_skeleton(p, P, QColor(S.get(f"esp_{self.mode}_skeleton_c", "#FFFFFF")), 1.4)
        if self.k("head"):
            col = QColor(S.get(f"esp_{self.mode}_head_c", "#FFFFFF"))
            p.setPen(QPen(QColor(0, 0, 0, 170), 3))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(P["head"], sc * 0.072, sc * 0.08)
            p.setPen(QPen(col, 1.3))
            p.drawEllipse(P["head"], sc * 0.072, sc * 0.08)
        if self.k("view"):
            col = QColor(S.get(f"esp_{self.mode}_view_c", "#F04D58"))
            a = self.yaw
            end = P["head"] + QPointF(math.cos(a) * sc * 0.42, math.sin(a) * sc * 0.08 + sc * 0.05)
            p.setPen(QPen(QColor(0, 0, 0, 160), 3))
            p.drawLine(P["head"], end)
            p.setPen(QPen(col, 1.4))
            p.drawLine(P["head"], end)
            p.setBrush(col)
            p.drawEllipse(end, 2.2, 2.2)
        if self.k("box"):
            col = QColor(S.get(f"esp_{self.mode}_box_c", "#FFFFFF"))
            draw_box(p, box, col, S.get(f"esp_{self.mode}_box_style", "Corner"), self.k("box_fill"), self.yaw)
        if self.k("health"):
            hb = QRectF(box.left() - 7, box.top(), 3, box.height())
            draw_vbar(p, hb, self.hp, qc("green"), qc("red"))
            if self.hp < 0.98:
                p.setFont(mono_font(6.8, QFont.Bold))
                shadow_text(p, hb.left() - 16, hb.bottom() - hb.height() * self.hp + 4, str(int(self.hp * 100)), qc("white"))
        if self.k("armor") and not npc:
            draw_hbar(p, QRectF(box.left(), box.bottom() + 4, box.width(), 3), self.armor, qc("cyan"))

        # name above
        y_top = box.top() - 6
        if self.k("name"):
            ncol = QColor(S.get(f"esp_{self.mode}_name_c", "#FFFFFF"))
            name = "Reshala" if npc else "USEC_Ghost"
            clan = " [BOSS]" if npc else (" [USEC]" if self.k("clan") else "")
            p.setFont(ui_font(8.4, QFont.Bold))
            fm = p.fontMetrics()
            total = fm.horizontalAdvance(name + clan)
            x = box.center().x() - total / 2
            shadow_text(p, x, y_top, name, ncol)
            if clan:
                shadow_text(p, x + fm.horizontalAdvance(name), y_top, clan, qc("accent2") if not npc else qc("yellow"))
            y_top -= 14
        # info stack below
        y = box.bottom() + (16 if (self.k("armor") and not npc) else 13)
        p.setFont(ui_font(7.8, QFont.DemiBold))
        lines = []
        if self.k("dist"):
            lines.append((f"{17 + 6 * math.sin(self.t * 0.3):.1f}m", qc("white")))
        if self.k("weapon"):
            lines.append(("TT pistol (gold)" if npc else "M4A1 · M855A1", QColor(S.get(f"esp_{self.mode}_weapon_c", "#9FB3D1"))))
        if self.k("role"):
            lines.append((tr("Boss · Customs") if npc else tr("PMC · Lv. 42"), qc("orange") if not npc else qc("yellow")))
        if self.k("armor") and not npc:
            lines.append((tr("Armor") + f" {int(self.armor * 100)}", qc("cyan")))
        if self.k("vehicle") and not npc:
            lines.append((tr("Gear") + " ₽1.24M", qc("purple")))
        for text, col in lines:
            centered_text(p, box.center().x(), y, text, col)
            y += 12

    def _paint_loot(self, p: QPainter, r: QRectF):
        on = self.k("enable", True)
        items = [
            ("cash", "Physical Bitcoin", "₽452K", 0.24, 0.40, "#35D07F"),
            ("gem", "LEDX", "₽1.24M", 0.72, 0.36, "#3CC8E8"),
            ("weapon", tr("Weapon box"), "₽380K", 0.50, 0.62, "#FF8B3D"),
            ("key", tr("Red keycard"), "₽17.0M", 0.80, 0.82, "#F04D58"),
            ("cash", "Graphics card", "₽780K", 0.20, 0.84, "#35D07F"),
        ]
        maxd = S.get("esp_l_maxdist", 150)
        for i, (kind, name, val, fx, fy, colhex) in enumerate(items):
            allowed = {"cash": "cash", "gem": "gems", "weapon": "weapons", "key": "keys"}[kind]
            if not S.get(f"esp_l_{allowed}", True):
                continue
            dist = int(8 + i * 11 + 3 * math.sin(self.t * 0.5 + i))
            if dist > maxd:
                continue
            col = QColor(colhex)
            cx = r.left() + r.width() * fx
            cy = r.top() + r.height() * fy + math.sin(self.t * 2 + i) * 2.5
            s = 13 - i * 0.6
            glow = QRadialGradient(QPointF(cx, cy), s * 2.6)
            glow.setColorAt(0, QColor(col.red(), col.green(), col.blue(), 110 if on else 30))
            glow.setColorAt(1, QColor(col.red(), col.green(), col.blue(), 0))
            p.setPen(Qt.NoPen)
            p.setBrush(glow)
            p.drawEllipse(QPointF(cx, cy), s * 2.6, s * 2.6)
            p.setPen(QPen(col.lighter(130), 1.2))
            p.setBrush(QColor(col.red(), col.green(), col.blue(), 70))
            if kind == "gem":
                p.drawPolygon(QPolygonF([QPointF(cx, cy - s), QPointF(cx + s * 0.8, cy - s * 0.2), QPointF(cx, cy + s), QPointF(cx - s * 0.8, cy - s * 0.2)]))
            elif kind == "key":
                p.drawRoundedRect(QRectF(cx - s * 0.9, cy - s * 0.6, s * 1.8, s * 1.2), 3, 3)
                p.drawLine(QPointF(cx - s * 0.5, cy - s * 0.15), QPointF(cx + s * 0.5, cy - s * 0.15))
            elif kind == "weapon":
                p.drawRect(QRectF(cx - s, cy - s * 0.6, s * 2, s * 1.2))
                p.drawLine(QPointF(cx - s, cy), QPointF(cx + s, cy))
            else:
                p.drawEllipse(QPointF(cx, cy), s * 0.85, s * 0.85)
                p.setFont(ui_font(8, QFont.Black))
                p.setPen(col.lighter(150))
                p.drawText(QRectF(cx - s, cy - s, 2 * s, 2 * s), Qt.AlignCenter, "$")
            if not on:
                continue
            if S.get("esp_l_box", True):
                draw_box(p, QRectF(cx - s * 1.5, cy - s * 1.4, s * 3, s * 2.8), col, "Corner", False, 0, 1.2)
            p.setFont(ui_font(7.8, QFont.Bold))
            ty = cy - s * 1.4 - 5
            if S.get("esp_l_name", True):
                centered_text(p, cx, ty, name, qc("white"))
                ty -= 12
            sub = []
            if S.get("esp_l_value", True):
                sub.append(val)
            if S.get("esp_l_dist", True):
                sub.append(f"{dist}m")
            if sub:
                p.setFont(ui_font(7.2, QFont.DemiBold))
                centered_text(p, cx, cy + s * 1.4 + 12, " · ".join(sub), col.lighter(120))
        if not on:
            p.setFont(ui_font(10, QFont.Bold, 1.2))
            centered_text(p, r.center().x(), r.top() + r.height() * 0.3, tr("ESP DISABLED"), qc("muted"))


class EntityList(Canvas):
    """Live table of nearby (simulated) entities."""
    TYPES = {"player": "#F04D58", "team": "#35D07F", "npc": "#F4BE45", "cop": "#FF8B3D"}

    def __init__(self, parent=None):
        super().__init__(parent, fps=20)
        rnd = random.Random(4)
        names = [("USEC_Ghost", "player", "USEC"), ("Reshala", "cop", "BOSS"), ("Scav_Dimon", "npc", ""),
                 ("BEAR_Volk", "player", "BEAR"), ("Raider_07", "cop", ""), ("Lis_Team", "team", "BEAR"),
                 ("Scav_Grisha", "npc", "")]
        self.rows = []
        for n, ty, clan in names:
            self.rows.append({"name": n, "type": ty, "clan": clan, "d": rnd.uniform(9, 160),
                              "v": rnd.uniform(-6, 6), "hp": rnd.uniform(0.35, 1.0)})
        self._hover = -1
        self.setMouseTracking(True)
        self.setFixedHeight(28 + 22 * len(self.rows) + 6)

    def step(self, dt):
        for r in self.rows:
            r["d"] += r["v"] * dt
            if r["d"] < 6 or r["d"] > 180:
                r["v"] *= -1
            r["hp"] = max(0.1, min(1.0, r["hp"] + math.sin(self.t * 0.6 + r["d"]) * dt * 0.05))

    def mouseMoveEvent(self, e):
        i = int((e.position().y() - 28) // 22)
        self._hover = i if 0 <= i < len(self.rows) else -1

    def leaveEvent(self, e):
        self._hover = -1

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        cols = [10, w * 0.44, w * 0.66, w * 0.80]
        p.setFont(ui_font(7.2, QFont.Bold, 0.7))
        p.setPen(qc("muted"))
        for x, k in zip(cols, ("NAME", "TYPE", "DIST", "HP")):
            p.drawText(QRectF(x, 4, 120, 18), Qt.AlignVCenter | Qt.AlignLeft, tr(k))
        p.setPen(QPen(qc("line"), 1))
        p.drawLine(QPointF(4, 25), QPointF(w - 4, 25))
        rows = sorted(self.rows, key=lambda r: r["d"])
        for i, r in enumerate(rows):
            y = 28 + i * 22
            if i == self._hover:
                p.setPen(Qt.NoPen)
                p.setBrush(qc("white", 9))
                p.drawRoundedRect(QRectF(2, y, w - 4, 21), 6, 6)
            col = QColor(self.TYPES[r["type"]])
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawEllipse(QPointF(cols[0] + 3, y + 10.5), 3, 3)
            p.setFont(ui_font(8.4, QFont.DemiBold))
            p.setPen(qc("text"))
            nm = r["name"] + (f" [{r['clan']}]" if r["clan"] else "")
            p.drawText(QRectF(cols[0] + 12, y, cols[1] - cols[0] - 14, 21), Qt.AlignVCenter | Qt.AlignLeft,
                       p.fontMetrics().elidedText(nm, Qt.ElideRight, int(cols[1] - cols[0] - 16)))
            label = {"player": "PMC", "team": "Team", "npc": "Scav", "cop": "Boss"}[r["type"]]
            p.setFont(ui_font(7, QFont.Bold, 0.4))
            tw = p.fontMetrics().horizontalAdvance(tr(label).upper()) + 12
            pr = QRectF(cols[1], y + 3.5, tw, 14)
            p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 90), 1))
            p.setBrush(QColor(col.red(), col.green(), col.blue(), 30))
            p.drawRoundedRect(pr, 7, 7)
            p.setPen(col)
            p.drawText(pr, Qt.AlignCenter, tr(label).upper())
            p.setFont(mono_font(8))
            p.setPen(qc("sub"))
            p.drawText(QRectF(cols[2], y, 60, 21), Qt.AlignVCenter | Qt.AlignLeft, f"{r['d']:5.1f}m")
            bw = w - cols[3] - 12
            br = QRectF(cols[3], y + 9, bw, 4)
            p.setPen(Qt.NoPen)
            p.setBrush(qc("track"))
            p.drawRoundedRect(br, 2, 2)
            p.setBrush(mix(qc("red"), qc("green"), r["hp"]))
            p.drawRoundedRect(QRectF(br.left(), br.top(), bw * r["hp"], 4), 2, 2)


# ───────────────────────────────────────────────────── aimbot preview ──
HITBOX_JOINT = {"head": "head", "neck": "neck", "chest": "chest", "stomach": "spine",
                "pelvis": "pelvis", "arms": "r_el", "legs": "r_kn"}


class AimPreview(Canvas):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setMinimumHeight(250)
        self.aim = None
        self.locked = None
        self.fire_t = -10.0
        self.hits = []
        rnd = random.Random(11)
        self.dummies = []
        specs = [(-0.55, 0.55, 0.55, 0.42, False, False, "USEC_Ghost"),
                 (0.05, 0.82, 0.35, 0.30, False, False, "BEAR_Volk"),
                 (0.50, 0.62, 0.45, 0.25, False, True, "Scav_Dimon"),
                 (-0.10, 0.40, 0.70, 0.55, True, False, "Lis_Team"),
                 (0.72, 0.38, 0.30, 0.50, False, False, "Reshala")]
        for x, z, amp, spd, team, occl, name in specs:
            self.dummies.append({"x0": x, "z": z, "amp": amp * 0.35, "spd": spd, "team": team,
                                 "occl": occl, "name": name, "ph": rnd.uniform(0, 6), "P": None, "vel": QPointF()})

    def _layout(self, r: QRectF):
        horizon = r.top() + r.height() * 0.50
        out = []
        for d in self.dummies:
            x = d["x0"] + math.sin(self.t * d["spd"] + d["ph"]) * d["amp"]
            vx = math.cos(self.t * d["spd"] + d["ph"]) * d["amp"] * d["spd"]
            z = d["z"]
            sc = r.height() * (0.17 + 0.30 * z)
            ox = r.center().x() + x * r.width() * 0.5
            oy = horizon + (r.bottom() - 40 - horizon) * (0.02 + 0.98 * z)
            J = pose(self.t, d["ph"], walk=min(1.0, abs(vx) * 3))
            P = to_screen(J, ox, oy, sc, 1.0)
            d["P"], d["sc"], d["ox"], d["oy"] = P, sc, ox, oy
            d["vel"] = QPointF(vx * r.width() * 0.5, 0)
            d["dist"] = 6 + (1 - z) * 95
            out.append(d)
        return out

    def _target_bone(self, d, center):
        sel = S.get("aim_hitboxes", ["head", "chest"]) or ["head"]
        pri = S.get("aim_bone", "head")
        if pri != "closest" and pri in sel:
            return HITBOX_JOINT[pri], d["P"][HITBOX_JOINT[pri]]
        best = None
        for hb in sel:
            pt = d["P"][HITBOX_JOINT[hb]]
            dd = math.hypot(pt.x() - center.x(), pt.y() - center.y())
            if best is None or dd < best[0]:
                best = (dd, HITBOX_JOINT[hb], pt)
        return best[1], best[2]

    def step(self, dt):
        r = QRectF(self.rect())
        if r.width() < 10:
            return
        center = QPointF(r.center().x(), r.top() + r.height() * 0.47)
        if self.aim is None:
            self.aim = QPointF(center)
        ds = self._layout(r)
        en = S.get("aim_enabled", True)
        fov_r = S.get("aim_fov", 90) / 180.0 * r.height() * 0.9
        maxd = S.get("aim_distance", 250)
        best = None
        if en:
            for d in ds:
                if d["team"] and S.get("aim_team", True):
                    continue
                if d["occl"] and S.get("aim_visible", True):
                    continue
                if d["dist"] > maxd:
                    continue
                bone, pt = self._target_bone(d, center)
                if S.get("aim_predict", False):
                    lead = 0.10 + d["dist"] / 400
                    pt = pt + d["vel"] * lead
                dd = math.hypot(pt.x() - center.x(), pt.y() - center.y())
                if dd <= fov_r and (best is None or dd < best[0]):
                    best = (dd, d, bone, pt)
        self.locked = best
        tgt = best[3] if best else center
        k = 0.32 - 0.30 * (S.get("aim_smooth", 35) / 100.0)
        a = 1 - (1 - k) ** (dt * 60)
        self.aim = self.aim + (tgt - self.aim) * a
        if best and S.get("trig_enabled", False):
            near = math.hypot(self.aim.x() - tgt.x(), self.aim.y() - tgt.y()) < 5
            if near and self.t - self.fire_t > S.get("trig_delay", 120) / 1000.0 + 0.25:
                self.fire_t = self.t
                self.hits.append([QPointF(self.aim), self.t])
        self.hits = [h for h in self.hits if self.t - h[1] < 0.6]

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        self.frame(p, r)
        hy = r.top() + r.height() * 0.50
        sky = QLinearGradient(r.topLeft(), QPointF(r.left(), hy))
        sky.setColorAt(0, QColor("#0D1510"))
        sky.setColorAt(1, QColor("#2A3A2F"))
        p.fillRect(QRectF(r.left(), r.top(), r.width(), hy - r.top()), sky)
        sun = QRadialGradient(QPointF(r.left() + r.width() * 0.78, hy - 8), r.width() * 0.4)
        sun.setColorAt(0, qc("accent", 70))
        sun.setColorAt(1, qc("accent", 0))
        p.fillRect(r, sun)
        # skyline
        rnd = random.Random(3)
        p.setPen(Qt.NoPen)
        x = r.left()
        for layer, col in ((0, "#16221A"), (1, "#0F1912")):
            x = r.left() - 10
            while x < r.right() + 10:
                w = rnd.uniform(14, 26)
                h = rnd.uniform(30, 70) * (0.75 if layer == 0 else 1.0)
                base = hy + layer * 3
                p.setBrush(QColor(col))
                for k in range(4):
                    yy = base - h * k / 4.0
                    ww = w * (1 - k / 4.6)
                    p.drawPolygon(QPolygonF([QPointF(x - ww / 2, yy), QPointF(x + ww / 2, yy), QPointF(x, yy - h * 0.42)]))
                p.drawRect(QRectF(x - 1.2, base - 3, 2.4, 5))
                x += w * rnd.uniform(0.55, 0.9)
        fog = QLinearGradient(QPointF(0, hy - 40), QPointF(0, hy + 10))
        fog.setColorAt(0, QColor(150, 175, 155, 0))
        fog.setColorAt(1, QColor(150, 175, 155, 45))
        p.fillRect(QRectF(r.left(), hy - 40, r.width(), 50), fog)
        ground = QLinearGradient(QPointF(r.left(), hy), r.bottomLeft())
        ground.setColorAt(0, QColor("#1B2519"))
        ground.setColorAt(1, QColor("#0A100B"))
        p.fillRect(QRectF(r.left(), hy, r.width(), r.bottom() - hy), ground)
        vp = QPointF(r.center().x(), hy)
        p.setPen(QPen(qc("accent", 26), 1))
        for i in range(-12, 13):
            p.drawLine(vp, QPointF(r.center().x() + i * r.width() * 0.12, r.bottom()))
        y, step = hy, 3.0
        while y < r.bottom():
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            y += step
            step *= 1.33

        ds = sorted([d for d in self.dummies if d.get("P")], key=lambda d: d["z"])
        lockd = self.locked[1] if self.locked else None
        placed = []
        for d in ds:
            col = qc("green") if d["team"] else (qc("red") if d is lockd else QColor("#9DB0CC"))
            mode = "model"
            draw_body(p, d["P"], d["sc"], mode, None, self.t, "scav" if d["name"].startswith("Scav") else ("boss" if d["name"] == "Reshala" else "pmc"))
            if d["occl"]:
                wall = QRectF(d["ox"] - d["sc"] * 0.3, d["oy"] - d["sc"] * 1.08, d["sc"] * 0.6, d["sc"] * 1.1)
                g = QLinearGradient(wall.topLeft(), wall.bottomLeft())
                g.setColorAt(0, QColor("#3A3F38"))
                g.setColorAt(1, QColor("#22261F"))
                p.setPen(QPen(QColor("#4C5348"), 1))
                p.setBrush(g)
                p.drawRect(wall)
                p.setPen(QPen(QColor(255, 255, 255, 14), 1))
                yy = wall.top() + 6
                while yy < wall.bottom():
                    p.drawLine(QPointF(wall.left(), yy), QPointF(wall.right(), yy))
                    yy += 7
                draw_body(p, d["P"], d["sc"], "ghost", qc("orange"), self.t)
            box = body_rect(d["P"], d["sc"])
            if d is lockd:
                draw_box(p, box, qc("red"), "Corner", True, 0, 1.4)
            else:
                draw_box(p, box, QColor(col.red(), col.green(), col.blue(), 150), "Corner", False, 0, 1.0)
            p.setFont(ui_font(6.8, QFont.Bold))
            tw = p.fontMetrics().horizontalAdvance(d["name"])
            nr = QRectF(box.center().x() - tw / 2, box.top() - 13, tw, 11)
            if d is lockd or not any(nr.intersects(o) for o in placed):
                placed.append(nr)
                centered_text(p, box.center().x(), box.top() - 4, d["name"], col if not d["team"] else qc("green"))
            p.setFont(mono_font(6.6))
            centered_text(p, box.center().x(), box.bottom() + 10, f"{d['dist']:.0f}m", qc("sub"))

        center = QPointF(r.center().x(), r.top() + r.height() * 0.47)
        en = S.get("aim_enabled", True)
        fov_r = S.get("aim_fov", 90) / 180.0 * r.height() * 0.9
        if en and S.get("aim_draw_fov", True):
            col = QColor(S.get("aim_fov_c", C["accent2"]))
            if S.get("aim_fov_fill", True):
                g = QRadialGradient(center, fov_r)
                g.setColorAt(0.7, QColor(col.red(), col.green(), col.blue(), 0))
                g.setColorAt(1.0, QColor(col.red(), col.green(), col.blue(), 40))
                p.setPen(Qt.NoPen)
                p.setBrush(g)
                p.drawEllipse(center, fov_r, fov_r)
            p.setPen(QPen(QColor(0, 0, 0, 120), 3))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(center, fov_r, fov_r)
            p.setPen(QPen(col, 1.2))
            p.drawEllipse(center, fov_r, fov_r)
        if self.locked and S.get("aim_draw_line", True):
            tgt = self.locked[3]
            p.setPen(QPen(QColor(0, 0, 0, 140), 3))
            p.drawLine(center, tgt)
            p.setPen(QPen(qc("red", 220), 1.3, Qt.DashLine))
            p.drawLine(center, tgt)
            p.setPen(Qt.NoPen)
            for rr, a in ((9, 40), (5, 90)):
                p.setBrush(qc("red", a))
                p.drawEllipse(tgt, rr, rr)
            p.setBrush(qc("white"))
            p.drawEllipse(tgt, 2.2, 2.2)
            if S.get("aim_predict", False):
                raw = self.locked[1]["P"][self.locked[2]]
                p.setPen(QPen(qc("yellow", 200), 1, Qt.DotLine))
                p.drawLine(raw, tgt)
                p.setPen(Qt.NoPen)
                p.setBrush(qc("yellow", 200))
                p.drawEllipse(raw, 2, 2)
        # static crosshair
        p.setPen(QPen(QColor(0, 0, 0, 160), 3))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p.drawLine(center + QPointF(dx * 4, dy * 4), center + QPointF(dx * 10, dy * 10))
        p.setPen(QPen(qc("white"), 1.4))
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            p.drawLine(center + QPointF(dx * 4, dy * 4), center + QPointF(dx * 10, dy * 10))
        # moving aim reticle
        if en and self.aim is not None:
            p.setPen(QPen(qc("accent2"), 1.4))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(self.aim, 5, 5)
            p.setBrush(qc("accent2"))
            p.drawEllipse(self.aim, 1.4, 1.4)
        for pt, t0 in self.hits:
            a = 1 - (self.t - t0) / 0.6
            p.setPen(QPen(QColor(255, 255, 255, int(255 * a)), 1.6))
            s1, s2 = 4, 9
            for dx, dy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
                p.drawLine(pt + QPointF(dx * s1, dy * s1), pt + QPointF(dx * s2, dy * s2))
        vignette(p, r)
        # HUD
        status = tr("LOCKED") if self.locked else (tr("SCANNING") if en else tr("DISABLED"))
        colst = qc("red") if self.locked else (qc("green") if en else qc("muted"))
        self.chip(p, r.left() + 10, r.top() + 10, tr("AIM PREVIEW"), qc("accent2"), False)
        p.setFont(ui_font(7.2, QFont.Bold, 0.8))
        w = QFontMetrics(p.font()).horizontalAdvance(status) + 22
        self.chip(p, r.right() - w - 10, r.top() + 10, status, colst, True, self.t)
        hud = QRectF(r.left() + 10, r.bottom() - 30, r.width() - 20, 22)
        p.setPen(QPen(qc("line2"), 1))
        p.setBrush(QColor(8, 11, 17, 210))
        p.drawRoundedRect(hud, 7, 7)
        fields = [(tr("TARGET"), self.locked[1]["name"] if self.locked else "—"),
                  (tr("DIST"), f"{self.locked[1]['dist']:.0f}m" if self.locked else "—"),
                  (tr("BONE"), tr(next((k for k, v in HITBOX_JOINT.items() if v == self.locked[2]), "head").capitalize()).upper() if self.locked else "—")]
        weights = [1.6, 1.05, 1.3]
        unit = hud.width() / sum(weights)
        x0 = hud.left()
        for i, (k, v) in enumerate(fields):
            cw = unit * weights[i]
            x = x0 + 8
            x0 += cw
            p.setFont(ui_font(6.6, QFont.Bold, 0.5))
            p.setPen(qc("muted"))
            p.drawText(QRectF(x, hud.top(), cw, hud.height()), Qt.AlignVCenter | Qt.AlignLeft, k)
            kw = p.fontMetrics().horizontalAdvance(k) + 5
            p.setFont(mono_font(7.2))
            p.setPen(qc("text"))
            p.drawText(QRectF(x + kw, hud.top(), cw - kw - 8, hud.height()), Qt.AlignVCenter | Qt.AlignLeft,
                       p.fontMetrics().elidedText(v, Qt.ElideRight, int(cw - kw - 10)))
        self.border(p, r)


class HitboxPicker(Canvas):
    REGIONS = ["head", "neck", "chest", "stomach", "pelvis", "arms", "legs"]

    def __init__(self, parent=None):
        super().__init__(parent, fps=30)
        S.ensure("aim_hitboxes", ["head", "chest"])
        self.setFixedHeight(214)
        self.setMouseTracking(True)
        self._hover = None
        self.setCursor(Qt.PointingHandCursor)

    def _pts(self):
        r = QRectF(self.rect())
        sc = r.height() * 0.86
        J = pose(self.t * 0.6)
        P = to_screen(J, r.left() + r.width() * 0.36, r.top() + r.height() * 0.95, sc)
        pts = {}
        for hb in self.REGIONS:
            if hb == "arms":
                pts[hb] = [P["l_el"], P["r_el"]]
            elif hb == "legs":
                pts[hb] = [P["l_kn"], P["r_kn"]]
            else:
                pts[hb] = [P[HITBOX_JOINT[hb]]]
        return P, sc, pts

    def _hit(self, pos):
        _, _, pts = self._pts()
        for hb, lst in pts.items():
            for q in lst:
                if math.hypot(q.x() - pos.x(), q.y() - pos.y()) < 10:
                    return hb
        # labels on the right
        r = self.rect()
        for i, hb in enumerate(self.REGIONS):
            lr = QRectF(r.width() * 0.66, 14 + i * 27, r.width() * 0.34 - 6, 22)
            if lr.contains(pos):
                return hb
        return None

    def mouseMoveEvent(self, e):
        self._hover = self._hit(e.position())

    def leaveEvent(self, e):
        self._hover = None

    def mousePressEvent(self, e):
        hb = self._hit(e.position())
        if hb:
            sel = list(S.get("aim_hitboxes", []))
            if hb in sel:
                if len(sel) > 1:
                    sel.remove(hb)
            else:
                sel.append(hb)
            S.set("aim_hitboxes", sel)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        self.frame(p, r)
        scene_backdrop(p, r, self.t, horizon=0.9, grid=False)
        P, sc, pts = self._pts()
        pm = model_pixmap("pmc")
        if pm is not None:
            draw_model_image(p, pm, P["pelvis"].x(), r.top() + r.height() * 0.95, sc * 1.02)
        else:
            draw_body(p, P, sc, "model", None, self.t)
        sel = S.get("aim_hitboxes", [])
        pri = S.get("aim_bone", "head")
        for i, hb in enumerate(self.REGIONS):
            on = hb in sel
            hov = hb == self._hover
            for q in pts[hb]:
                if on:
                    g = QRadialGradient(q, 14)
                    g.setColorAt(0, qc("accent", 150))
                    g.setColorAt(1, qc("accent", 0))
                    p.setPen(Qt.NoPen)
                    p.setBrush(g)
                    p.drawEllipse(q, 14, 14)
                p.setPen(QPen(qc("white") if (on or hov) else qc("muted"), 1.4))
                p.setBrush(qc("accent") if on else QColor(10, 14, 22, 220))
                rad = 5.5 if hov else 4.5
                p.drawEllipse(q, rad, rad)
            lr = QRectF(r.width() * 0.66, 14 + i * 27, r.width() * 0.34 - 8, 22)
            p.setPen(QPen(qc("accent", 140) if on else (qc("line2") if not hov else qc("faint")), 1))
            p.setBrush(qc("accent_dim") if on else qc("field"))
            p.drawRoundedRect(lr, 6, 6)
            p.setFont(ui_font(8, QFont.DemiBold))
            p.setPen(qc("white") if on else qc("sub"))
            p.drawText(lr.adjusted(9, 0, -6, 0), Qt.AlignVCenter | Qt.AlignLeft, tr(hb.capitalize()))
            if pri == hb:
                p.setPen(Qt.NoPen)
                p.setBrush(qc("yellow"))
                p.drawEllipse(QPointF(lr.right() - 9, lr.center().y()), 3, 3)
            # connector
            if on:
                q = pts[hb][-1]
                p.setPen(QPen(qc("accent", 90), 1, Qt.DotLine))
                p.drawLine(q, QPointF(lr.left(), lr.center().y()))
        self.border(p, r)


# ──────────────────────────────────────────────────────────── radar ──
RADAR_TYPES = {
    "enemy": ("#F04D58", "PMC"), "team": ("#35D07F", "Team"), "cop": ("#FF8B3D", "Bosses"),
    "npc": ("#F4BE45", "Scavs"), "vehicle": ("#3CC8E8", "Exfils"), "loot": ("#AE7BFF", "Loot"),
}
RADAR_KEY = {"enemy": "radar_players", "team": "radar_team", "cop": "radar_players", "npc": "radar_npc",
             "vehicle": "radar_vehicles", "loot": "radar_loot"}


class RadarWidget(Canvas):
    def __init__(self, parent=None):
        super().__init__(parent)
        rnd = random.Random(21)
        self.ents = []
        names = {"enemy": ["USEC_Ghost", "BEAR_Volk", "USEC_Hawk", "BEAR_Sova"],
                 "team": ["Lis_Team", "Medved"], "cop": ["Reshala", "Raider_07"],
                 "npc": ["Scav_Dimon", "Scav_Grisha", "Scav_Kolya"], "vehicle": ["ZB-1011", "Crossroads", "Trailer Park"],
                 "loot": ["LEDX", "GPU", "Bitcoin"]}
        for ty, lst in names.items():
            for n in lst:
                ang = rnd.uniform(0, math.tau)
                d = rnd.uniform(70, 340)
                spd = {"vehicle": 0, "loot": 0, "npc": 3}.get(ty, 7)
                h = rnd.uniform(0, math.tau)
                self.ents.append({"type": ty, "name": n, "x": math.cos(ang) * d, "y": math.sin(ang) * d,
                                  "vx": math.cos(h) * spd, "vy": math.sin(h) * spd, "h": h})
        self.heading = 0.0
        self.counts = {}
        self.setMinimumSize(240, 240)

    def step(self, dt):
        self.heading = math.radians(25 * math.sin(self.t * 0.15) + self.t * 6)
        for e in self.ents:
            if e["type"] == "loot":
                continue
            e["h"] += math.sin(self.t * 0.3 + e["x"] * 0.01) * dt * 0.4
            spd = math.hypot(e["vx"], e["vy"])
            e["vx"], e["vy"] = math.cos(e["h"]) * spd, math.sin(e["h"]) * spd
            e["x"] += e["vx"] * dt
            e["y"] += e["vy"] * dt
            if math.hypot(e["x"], e["y"]) > 360:
                e["h"] += math.pi
                e["x"] *= 0.98
                e["y"] *= 0.98

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        W, H = self.width(), self.height()
        size_f = S.get("radar_size", 100) / 100.0
        R = (min(W, H) / 2 - 20) * (0.62 + 0.38 * size_f)
        c = QPointF(W / 2, H / 2)
        en = S.get("radar_enabled", True)
        p.setOpacity(max(0.25, S.get("radar_opacity", 90) / 100.0) if en else 0.45)
        square = S.get("radar_style", "Circle") == "Square"
        rng = S.get("radar_range", 250)
        rot = S.get("radar_rotate", True)
        shape = QPainterPath()
        if square:
            shape.addRoundedRect(QRectF(c.x() - R, c.y() - R, 2 * R, 2 * R), 14, 14)
        else:
            shape.addEllipse(c, R, R)
        # outer glow
        og = QRadialGradient(c, R * 1.25)
        og.setColorAt(0.78, qc("accent", 40))
        og.setColorAt(1.0, qc("accent", 0))
        p.setPen(Qt.NoPen)
        p.setBrush(og)
        p.drawEllipse(c, R * 1.25, R * 1.25)
        bg = QRadialGradient(c, R)
        bg.setColorAt(0, QColor("#132036"))
        bg.setColorAt(1, QColor("#0A111D"))
        p.setBrush(bg)
        p.drawPath(shape)
        p.save()
        p.setClipPath(shape)
        if S.get("radar_grid", True):
            p.setPen(QPen(qc("accent", 18), 1))
            step = R / 5
            k = -5
            while k <= 5:
                p.drawLine(QPointF(c.x() + k * step, c.y() - R), QPointF(c.x() + k * step, c.y() + R))
                p.drawLine(QPointF(c.x() - R, c.y() + k * step), QPointF(c.x() + R, c.y() + k * step))
                k += 1
        p.setBrush(Qt.NoBrush)
        for i in range(1, 5):
            p.setPen(QPen(qc("accent", 55 if i < 4 else 90), 1, Qt.SolidLine if i % 2 == 0 else Qt.DashLine))
            rr = R * i / 4
            if square:
                p.drawRoundedRect(QRectF(c.x() - rr, c.y() - rr, rr * 2, rr * 2), 6 * i / 4 + 4, 6 * i / 4 + 4)
            else:
                p.drawEllipse(c, rr, rr)
        p.setPen(QPen(qc("accent", 45), 1))
        p.drawLine(QPointF(c.x() - R, c.y()), QPointF(c.x() + R, c.y()))
        p.drawLine(QPointF(c.x(), c.y() - R), QPointF(c.x(), c.y() + R))
        p.setFont(mono_font(6.6, QFont.DemiBold))
        p.setPen(qc("accent2", 150))
        for i in (1, 2, 3):
            rr = R * i / 4
            p.drawText(QPointF(c.x() + rr * 0.707 + 3, c.y() - rr * 0.707 - 2), f"{int(rng * i / 4)}m")

        sweep = (self.t * 110) % 360
        if en and S.get("radar_sweep", True):
            cg = QConicalGradient(c, sweep)
            cg.setColorAt(0.0, qc("accent", 0))
            cg.setColorAt(0.72, qc("accent", 0))
            cg.setColorAt(0.985, qc("accent", 95))
            cg.setColorAt(1.0, qc("accent", 130))
            p.setPen(Qt.NoPen)
            p.setBrush(cg)
            p.drawEllipse(c, R * 1.5, R * 1.5)
            a = math.radians(sweep)
            p.setPen(QPen(qc("accent2", 220), 1.4))
            p.drawLine(c, c + QPointF(math.cos(a) * R * 1.5, -math.sin(a) * R * 1.5))

        counts = {k: 0 for k in RADAR_TYPES}
        heading = self.heading if rot else 0.0
        if en:
            for e in self.ents:
                if not S.get(RADAR_KEY[e["type"]], True):
                    continue
                dist = math.hypot(e["x"], e["y"])
                if dist > rng:
                    continue
                counts[e["type"]] += 1
                ang = math.atan2(e["y"], e["x"]) - heading
                rr = dist / rng * R
                pos = QPointF(c.x() + math.cos(ang) * rr, c.y() - math.sin(ang) * rr)
                if square and (abs(pos.x() - c.x()) > R or abs(pos.y() - c.y()) > R):
                    continue
                bang = math.degrees(ang) % 360
                delta = (sweep - bang) % 360
                fade = max(0.35, 1 - delta / 330) if S.get("radar_sweep", True) else 1.0
                col = QColor(RADAR_TYPES[e["type"]][0])
                s = 4.2 * S.get("radar_icon", 100) / 100.0
                if delta < 25:
                    g = QRadialGradient(pos, s * 3.5)
                    g.setColorAt(0, QColor(col.red(), col.green(), col.blue(), int(120 * (1 - delta / 25))))
                    g.setColorAt(1, QColor(col.red(), col.green(), col.blue(), 0))
                    p.setPen(Qt.NoPen)
                    p.setBrush(g)
                    p.drawEllipse(pos, s * 3.5, s * 3.5)
                col.setAlphaF(fade)
                p.setPen(QPen(QColor(0, 0, 0, int(200 * fade)), 1))
                p.setBrush(col)
                ty = e["type"]
                if ty in ("enemy", "cop", "team"):
                    hd = e["h"] - heading
                    tip = pos + QPointF(math.cos(hd) * s * 1.7, -math.sin(hd) * s * 1.7)
                    l = pos + QPointF(math.cos(hd + 2.5) * s * 1.2, -math.sin(hd + 2.5) * s * 1.2)
                    rr2 = pos + QPointF(math.cos(hd - 2.5) * s * 1.2, -math.sin(hd - 2.5) * s * 1.2)
                    if ty == "team":
                        p.drawEllipse(pos, s, s)
                    else:
                        p.drawPolygon(QPolygonF([tip, l, rr2]))
                elif ty == "vehicle":
                    p.drawRoundedRect(QRectF(pos.x() - s * 1.2, pos.y() - s * 0.8, s * 2.4, s * 1.6), 2, 2)
                elif ty == "npc":
                    p.drawPolygon(QPolygonF([pos + QPointF(0, -s * 1.2), pos + QPointF(s * 1.1, 0), pos + QPointF(0, s * 1.2), pos + QPointF(-s * 1.1, 0)]))
                else:
                    p.drawRect(QRectF(pos.x() - s * 0.75, pos.y() - s * 0.75, s * 1.5, s * 1.5))
                lab = []
                if S.get("radar_names", True) and ty not in ("loot",):
                    lab.append(e["name"])
                if S.get("radar_dist", False):
                    lab.append(f"{dist:.0f}m")
                if lab:
                    p.setFont(ui_font(6.4, QFont.DemiBold))
                    tc = QColor(230, 236, 245, int(220 * fade))
                    shadow_text(p, pos.x() + s + 3, pos.y() + 3, " ".join(lab), tc)
        self.counts = counts
        # view cone + player
        if S.get("radar_cone", True):
            dirA = math.pi / 2 if rot else self.heading + math.pi / 2
            half = math.radians(S.get("radar_cone_deg", 70) / 2)
            path = QPainterPath(c)
            steps = 18
            for i in range(steps + 1):
                aa = dirA - half + 2 * half * i / steps
                path.lineTo(c + QPointF(math.cos(aa) * R * 0.55, -math.sin(aa) * R * 0.55))
            path.closeSubpath()
            g = QRadialGradient(c, R * 0.55)
            g.setColorAt(0, QColor(255, 255, 255, 60))
            g.setColorAt(1, QColor(255, 255, 255, 0))
            p.setPen(Qt.NoPen)
            p.setBrush(g)
            p.drawPath(path)
        p.restore()
        dirA = math.pi / 2 if rot else self.heading + math.pi / 2
        tip = c + QPointF(math.cos(dirA) * 9, -math.sin(dirA) * 9)
        l = c + QPointF(math.cos(dirA + 2.45) * 7, -math.sin(dirA + 2.45) * 7)
        r2 = c + QPointF(math.cos(dirA - 2.45) * 7, -math.sin(dirA - 2.45) * 7)
        back = c + QPointF(math.cos(dirA + math.pi) * 3, -math.sin(dirA + math.pi) * 3)
        p.setPen(QPen(QColor(0, 0, 0, 200), 1.2))
        p.setBrush(qc("white"))
        p.drawPolygon(QPolygonF([tip, l, back, r2]))
        # bezel with ticks
        p.setPen(QPen(qc("accent", 170), 1.6))
        p.setBrush(Qt.NoBrush)
        p.drawPath(shape)
        if not square:
            for deg in range(0, 360, 5):
                a = math.radians(deg) - (0 if not rot else -heading)
                a = math.radians(90 - deg) + (heading if rot else 0)
                major = deg % 30 == 0
                l1 = R + 3
                l2 = R + (9 if major else 6)
                p.setPen(QPen(qc("accent2", 200) if major else qc("muted", 160), 1.2 if major else 1))
                p.drawLine(c + QPointF(math.cos(a) * l1, -math.sin(a) * l1), c + QPointF(math.cos(a) * l2, -math.sin(a) * l2))
            p.setFont(ui_font(7.6, QFont.Black))
            for deg, lab in ((0, "N"), (90, "E"), (180, "S"), (270, "W")):
                a = math.radians(90 - deg) + (heading if rot else 0)
                pos = c + QPointF(math.cos(a) * (R + 16), -math.sin(a) * (R + 16))
                p.setPen(qc("red") if lab == "N" else qc("sub"))
                p.drawText(QRectF(pos.x() - 8, pos.y() - 8, 16, 16), Qt.AlignCenter, lab)
        if not en:
            p.setOpacity(1.0)
            p.setFont(ui_font(9.5, QFont.Bold, 1.2))
            centered_text(p, c.x(), c.y() + 4, tr("RADAR DISABLED"), qc("muted"))


class RadarLegend(QWidget):
    def __init__(self, radar: RadarWidget, parent=None):
        super().__init__(parent)
        self.radar = radar
        self.setFixedHeight(58)
        self._t = QTimer(self)
        self._t.timeout.connect(self.update)
        self._t.start(250)
        on_lang(self.update)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        items = list(RADAR_TYPES.items())
        cols = 3
        cw = self.width() / cols
        for i, (ty, (hexc, lab)) in enumerate(items):
            x = (i % cols) * cw
            y = (i // cols) * 28
            r = QRectF(x + 2, y + 2, cw - 4, 24)
            p.setPen(QPen(qc("line"), 1))
            p.setBrush(qc("field"))
            p.drawRoundedRect(r, 7, 7)
            col = QColor(hexc)
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawEllipse(QPointF(r.left() + 11, r.center().y()), 3.5, 3.5)
            p.setFont(ui_font(7.8, QFont.DemiBold))
            p.setPen(qc("sub"))
            p.drawText(r.adjusted(20, 0, -26, 0), Qt.AlignVCenter | Qt.AlignLeft,
                       p.fontMetrics().elidedText(tr(lab), Qt.ElideRight, int(r.width() - 46)))
            p.setFont(mono_font(8))
            p.setPen(qc("text"))
            p.drawText(r.adjusted(0, 0, -9, 0), Qt.AlignVCenter | Qt.AlignRight, str(self.radar.counts.get(ty, 0)))


# ────────────────────────────────────────────────────────────── map ──
POIS = [("Dorms", 505, 335, "lock"), ("Fortress", 600, 470, "shield"), ("Construction", 410, 520, "box"),
        ("Big Red", 300, 385, "box"), ("Old Gas", 150, 120, "fuel"), ("New Gas", 660, 715, "fuel"),
        ("Crossroads", 250, 835, "map"), ("Smuggler's Boat", 835, 610, "anchor"), ("Stronghold", 705, 300, "shield"),
        ("Factory Shacks", 105, 600, "bolt"), ("Warehouse 4", 465, 655, "box"), ("Trailer Park", 560, 165, "map")]
BASES = [(220, 470, "Exfil · ZB-1011"), (760, 830, "Exfil · RUAF Roadblock"), (380, 760, "Exfil · Old Road Gate")]


MAP_THEMES = {
    "Tarkov": dict(bg="#121A12", noise=(40, 58, 38), sea="#0E1C1A", sea_edge="#2E4A3C", river=("#16302A", "#1E4236"),
                   park="#18301A", tree=(40, 90, 44), block=(38, 46, 38), var=12, runway="#262E25",
                   road=("#1C241B", "#33402F"), line=(200, 220, 140, 50), bridge="#465243", outline=False),
    "Light": dict(bg="#ECE3C4", noise=(222, 210, 176), sea="#9DCBE6", sea_edge="#FFFFFF", river=("#A9D2EA", "#BEDDF0"),
                   park="#CFDDA4", tree=(150, 186, 110), block=(212, 204, 182), var=10, runway="#CFC8B2",
                   road=("#D6CEB8", "#FFFFFF"), line=(210, 200, 170, 0), bridge="#FFFFFF", outline=False),
    "Midnight": dict(bg="#0D141E", noise=(30, 44, 60), sea="#0A1A2C", sea_edge="#1B3A57", river=("#12304A", "#174064"),
                     park="#11251C", tree=(30, 80, 50), block=(24, 33, 48), var=14, runway="#1C2432",
                     road=("#1A2333", "#283447"), line=(255, 210, 120, 45), bridge="#3A4860", outline=False),
    "Satellite": dict(bg="#34432A", noise=(70, 92, 52), sea="#123B5C", sea_edge="#2B6A94", river=("#1B4F78", "#2A6FA3"),
                      park="#2B5524", tree=(46, 110, 44), block=(118, 115, 110), var=34, runway="#474A4F",
                      road=("#26272A", "#505257"), line=(240, 220, 120, 110), bridge="#6B6B6E", outline=False),
    "Blueprint": dict(bg="#0A2B50", noise=(30, 80, 140), sea="#082445", sea_edge="#6FB4F0", river=("#0E3C6E", "#1C5FA0"),
                      park="#0E3863", tree=(90, 160, 230), block=(17, 62, 112), var=8, runway="#164878",
                      road=("#2A6AAE", "#4C8DD0"), line=(210, 235, 255, 110), bridge="#6FA8E0", outline=True),
    "Daylight": dict(bg="#86B862", noise=(120, 172, 92), sea="#3F9BDB", sea_edge="#BFE3FA", river=("#3A90CC", "#5FB4EA"),
                     park="#68A852", tree=(52, 122, 44), block=(206, 206, 211), var=26, runway="#6E737B",
                     road=("#5A606B", "#868C97"), line=(255, 240, 150, 150), bridge="#A0A6AF", outline=False),
}


def _build_terrain(theme="Tarkov", size=1000) -> QPixmap:
    T = MAP_THEMES.get(theme, MAP_THEMES["Tarkov"])
    img = QImage(size, size, QImage.Format_ARGB32_Premultiplied)
    img.fill(QColor(T["bg"]))
    p = QPainter(img)
    p.setRenderHint(QPainter.Antialiasing)
    rnd = random.Random(1337)
    for _ in range(260):
        x, y = rnd.uniform(0, size), rnd.uniform(0, size)
        rr = rnd.uniform(20, 90)
        g = QRadialGradient(QPointF(x, y), rr)
        g.setColorAt(0, QColor(*T["noise"], 45))
        g.setColorAt(1, QColor(*T["noise"], 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(QPointF(x, y), rr, rr)
    sea = QPainterPath(QPointF(size, 0))
    sea.lineTo(QPointF(880, 0))
    pts = [(880, 0), (900, 150), (860, 300), (905, 430), (800, 560), (790, 700), (870, 820), (850, 1000)]
    for i in range(1, len(pts)):
        x0, y0 = pts[i - 1]
        x1, y1 = pts[i]
        sea.quadTo(QPointF((x0 + x1) / 2 + rnd.uniform(-30, 30), (y0 + y1) / 2), QPointF(x1, y1))
    sea.lineTo(QPointF(size, size))
    sea.closeSubpath()
    p.setBrush(QColor(T["sea"]))
    p.drawPath(sea)
    p.setPen(QPen(QColor(T["sea_edge"]), 2))
    p.setBrush(Qt.NoBrush)
    p.drawPath(sea)
    edge = QColor(T["sea_edge"])
    edge.setAlpha(40)
    p.setPen(QPen(edge, 1))
    for i in range(1, 6):
        p.drawPath(sea.translated(i * 9, 0))
    river = QPainterPath(QPointF(0, 290))
    river.cubicTo(QPointF(220, 250), QPointF(300, 560), QPointF(520, 590))
    river.cubicTo(QPointF(650, 610), QPointF(700, 560), QPointF(830, 590))
    p.setPen(QPen(QColor(T["river"][0]), 20, Qt.SolidLine, Qt.RoundCap))
    p.drawPath(river)
    p.setPen(QPen(QColor(T["river"][1]), 10, Qt.SolidLine, Qt.RoundCap))
    p.drawPath(river)
    p.setPen(Qt.NoPen)
    for x, y, w, h in ((560, 210, 110, 70), (90, 300, 120, 110), (330, 600, 90, 60), (640, 820, 110, 90)):
        p.setBrush(QColor(T["park"]))
        p.drawRoundedRect(QRectF(x, y, w, h), 18, 18)
        for _ in range(26):
            p.setBrush(QColor(*T["tree"], rnd.randint(90, 170)))
            p.drawEllipse(QPointF(x + rnd.uniform(8, w - 8), y + rnd.uniform(8, h - 8)), 3.5, 3.5)
    xs = [0, 180, 320, 500, 620, 720, 880]
    ys = [0, 200, 420, 560, 700, 900, 1000]
    br, bg_, bb = T["block"]
    for i in range(len(xs) - 1):
        for j in range(len(ys) - 1):
            x0, x1, y0, y1 = xs[i] + 12, xs[i + 1] - 12, ys[j] + 12, ys[j + 1] - 12
            dense = 280 < (x0 + x1) / 2 < 760 and 180 < (y0 + y1) / 2 < 720
            for _ in range(14 if dense else 5):
                bw = rnd.uniform(14, 40 if dense else 28)
                bh = rnd.uniform(12, 34 if dense else 24)
                bx = rnd.uniform(x0, max(x0 + 1, x1 - bw))
                by = rnd.uniform(y0, max(y0 + 1, y1 - bh))
                if bx > 860:
                    continue
                v = rnd.randint(0, T["var"])
                if T["outline"]:
                    p.setPen(QPen(QColor(150, 200, 250, 150), 1))
                    p.setBrush(QColor(br + v, bg_ + v, bb + v))
                else:
                    p.setPen(Qt.NoPen)
                    p.setBrush(QColor(min(255, br + v), min(255, bg_ + v), min(255, bb + v)))
                p.drawRect(QRectF(bx, by, bw, bh))
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(0, 0, 0, 40))
                p.drawRect(QRectF(bx + 2, by + bh, bw, 2.5))
                p.setBrush(QColor(255, 255, 255, 14))
                p.drawRect(QRectF(bx, by, bw, 2))
    p.setBrush(QColor(T["runway"]))
    p.drawRect(QRectF(110, 810, 300, 46))
    p.setPen(QPen(QColor(230, 235, 255, 90), 2, Qt.DashLine))
    p.drawLine(QPointF(120, 833), QPointF(400, 833))
    roads = [[(0, 200), (880, 200)], [(0, 420), (860, 420)], [(0, 700), (800, 700)], [(0, 560), (500, 560)],
             [(180, 0), (180, 1000)], [(500, 0), (500, 1000)], [(720, 0), (720, 900)], [(320, 200), (320, 900)],
             [(620, 200), (620, 900)], [(40, 980), (500, 700)], [(720, 420), (880, 300)]]
    for w, col in ((12, T["road"][0]), (8, T["road"][1])):
        p.setPen(QPen(QColor(col), w, Qt.SolidLine, Qt.RoundCap))
        for (a, b) in roads:
            p.drawLine(QPointF(*a), QPointF(*b))
    p.setPen(QPen(QColor(*T["line"]), 1, Qt.DashLine))
    for (a, b) in roads[:6]:
        p.drawLine(QPointF(*a), QPointF(*b))
    p.setPen(QPen(QColor(T["bridge"]), 10, Qt.SolidLine, Qt.FlatCap))
    for x, y in ((180, 300), (500, 588), (720, 575)):
        p.drawLine(QPointF(x, y - 14), QPointF(x, y + 14))
    p.end()
    return QPixmap.fromImage(img)


class MapView(Canvas):
    _terrains = {}

    def __init__(self, mini=False, parent=None):
        super().__init__(parent, fps=40)
        self.mini = mini
        self.zoom = 1.0
        self.pan = QPointF(0, 0)
        self._drag = None
        self.me = QPointF(470, 450)
        rnd = random.Random(8)
        self.agents = []
        for i, n in enumerate(["USEC_Ghost", "Reshala", "BEAR_Volk", "USEC_Hawk", "Raider_07", "BEAR_Sova", "Lis_Team"]):
            a = rnd.choice(POIS)
            self.agents.append({"name": n, "pos": QPointF(a[1] + rnd.uniform(-40, 40), a[2] + rnd.uniform(-40, 40)),
                                "tgt": None, "spd": rnd.uniform(18, 34), "cop": n.startswith(("Reshala", "Raider")),
                                "team": n.startswith("Lis"), "veh": False})
        for n in ["Scav", "Scav", "Scav"]:
            a = rnd.choice(POIS)
            self.agents.append({"name": n, "pos": QPointF(a[1], a[2]), "tgt": None, "spd": rnd.uniform(55, 90),
                                "cop": False, "team": False, "veh": True})
        self.loot = [(QPointF(rnd.uniform(150, 820), rnd.uniform(100, 900)), rnd.choice(["Cash", "Gem", "Crate"])) for _ in range(9)]
        self._rnd = rnd
        self.setMouseTracking(True)
        if not mini:
            self.setCursor(Qt.OpenHandCursor)
            on_lang(lambda: self.setToolTip(tr("Wheel — zoom · Drag — pan · Double-click — reset")))

    def step(self, dt):
        for a in self.agents:
            if a["tgt"] is None or (a["pos"] - a["tgt"]).manhattanLength() < 6:
                poi = self._rnd.choice(POIS)
                a["tgt"] = QPointF(poi[1] + self._rnd.uniform(-30, 30), poi[2] + self._rnd.uniform(-30, 30))
            d = a["tgt"] - a["pos"]
            L = math.hypot(d.x(), d.y()) or 1
            a["pos"] = a["pos"] + d * (min(L, a["spd"] * dt) / L)
            a["dir"] = math.atan2(d.y(), d.x())
        self.me = QPointF(470 + math.cos(self.t * 0.12) * 60, 450 + math.sin(self.t * 0.12) * 40)

    def wheelEvent(self, e):
        if self.mini:
            return
        old = self.zoom
        self.zoom = max(0.8, min(5.0, self.zoom * (1.15 if e.angleDelta().y() > 0 else 1 / 1.15)))
        mp = e.position()
        c = QPointF(self.width() / 2, self.height() / 2)
        self.pan = mp - (mp - c - self.pan) * (self.zoom / old) - c
        e.accept()

    def zoom_by(self, f):
        old = self.zoom
        self.zoom = max(0.8, min(5.0, self.zoom * f))
        self.pan = self.pan * (self.zoom / old)

    def mousePressEvent(self, e):
        if not self.mini:
            self._drag = e.position()
            self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, e):
        if self._drag is not None:
            self.pan += e.position() - self._drag
            self._drag = e.position()

    def mouseReleaseEvent(self, e):
        self._drag = None
        if not self.mini:
            self.setCursor(Qt.OpenHandCursor)

    def mouseDoubleClickEvent(self, e):
        self.zoom, self.pan = 1.0, QPointF()

    def _xf(self):
        W, H = self.width(), self.height()
        if self.mini:
            rng = S.get("map_range", 223)
            sc = min(W, H) / (rng * 2.2)
            return lambda q: QPointF(W / 2 + (q.x() - self.me.x()) * sc, H / 2 + (q.y() - self.me.y()) * sc), sc
        base = max(W, H) / 1000.0 * self.zoom
        ox = W / 2 - 500 * base + self.pan.x()
        oy = H / 2 - 500 * base + self.pan.y()
        return lambda q: QPointF(ox + q.x() * base, oy + q.y() * base), base

    def paintEvent(self, _):
        theme = S.get("map_theme", "Tarkov")
        if theme not in MapView._terrains:
            MapView._terrains[theme] = _build_terrain(theme)
        terrain = MapView._terrains[theme]
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        en = S.get("map_enabled", True)
        if self.mini:
            size_f = 0.55 + 0.45 * (S.get("map_size", 406) - 150) / 450
            side = min(r.width(), r.height()) * size_f
            box = QRectF(r.center().x() - side / 2, r.center().y() - side / 2, side, side)
            clip = QPainterPath()
            if S.get("map_round", False):
                clip.addEllipse(box)
            else:
                clip.addRoundedRect(box, rad(12), rad(12))
            p.fillRect(r, qc("card"))
            p.setClipPath(clip)
            p.setOpacity(max(0.2, S.get("map_opacity", 100) / 100.0) * (1 if en else 0.4))
        else:
            self.frame(p, r)
            box = r
        xf, sc = self._xf()
        tl = xf(QPointF(0, 0))
        p.drawPixmap(QRectF(tl.x(), tl.y(), 1000 * sc, 1000 * sc), terrain, QRectF(0, 0, 1000, 1000))
        icon = S.get("map_icon_size", 132) / 100.0 * (0.8 if self.mini else 1.0)
        tsize = 5.5 + 4.5 * S.get("map_text_size", 55) / 100.0
        labels = []

        def label(pt, text, col, pri=0):
            labels.append((pri, pt, text, col))

        if en and S.get("map_zones", False):
            for zx, zy, zr, zname in ((300, 385, 75, "Police zone"), (150, 120, 90, "Prison zone")):
                q = xf(QPointF(zx, zy))
                rr_ = zr * sc
                g = QRadialGradient(q, rr_)
                g.setColorAt(0, qc("red", 55))
                g.setColorAt(1, qc("red", 15))
                p.setPen(QPen(qc("red", 170), 1.3, Qt.DashLine))
                p.setBrush(g)
                p.drawEllipse(q, rr_, rr_)
                label(q + QPointF(0, -rr_ + 12), tr(zname).upper(), qc("red"), 0)
        if en and S.get("map_route", True):
            wp = QPointF(505, 335)
            path_pts = [self.me, QPointF(self.me.x(), 420), QPointF(500, 420), QPointF(500, 340), wp]
            pen = QPen(qc("accent2"), 2.6, Qt.DashLine, Qt.RoundCap)
            pen.setDashOffset(-self.t * 8)
            for w_, c_ in ((5.5, QColor(0, 0, 0, 120)), (2.6, None)):
                if c_ is None:
                    p.setPen(pen)
                else:
                    p.setPen(QPen(c_, w_, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
                p.setBrush(Qt.NoBrush)
                p.drawPolyline(QPolygonF([xf(q_) for q_ in path_pts]))
            length = sum(math.hypot(path_pts[i + 1].x() - path_pts[i].x(), path_pts[i + 1].y() - path_pts[i].y()) for i in range(len(path_pts) - 1))
            wq = xf(wp)
            p.setPen(QPen(QColor(0, 0, 0, 200), 1.2))
            p.setBrush(qc("accent2"))
            flag = QPolygonF([wq + QPointF(0, -22), wq + QPointF(14, -17), wq + QPointF(0, -12)])
            p.drawPolygon(flag)
            p.setPen(QPen(qc("white"), 1.6))
            p.drawLine(wq, wq + QPointF(0, -22))
            label(wq + QPointF(0, -26), f"{tr('Waypoint')} · {length:.0f} m", qc("accent2"), 4)
        if en and S.get("map_bases", False):
            for x, y, n in BASES:
                q = xf(QPointF(x, y))
                p.setPen(QPen(qc("purple", 160), 1, Qt.DashLine))
                p.setBrush(qc("purple", 26))
                p.drawEllipse(q, 34 * sc, 34 * sc)
                draw_icon(p, "shield", QRectF(q.x() - 7 * icon, q.y() - 7 * icon, 14 * icon, 14 * icon), qc("purple"), 1.6)
                label(q + QPointF(0, 14 * icon), n, qc("purple"), 2)
        if en and S.get("map_places", True):
            for name, x, y, ic in POIS:
                q = xf(QPointF(x, y))
                rob = S.get("map_robbery", False) and name in ("Dorms", "Fortress", "New Gas", "Stronghold")
                if rob:
                    ph = (self.t * 0.8 + x) % 1.0
                    p.setPen(QPen(qc("orange", int(200 * (1 - ph))), 1.6))
                    p.setBrush(Qt.NoBrush)
                    p.drawEllipse(q, 8 * icon + ph * 22 * icon, 8 * icon + ph * 22 * icon)
                s = 8 * icon
                p.setPen(QPen(qc("orange") if rob else qc("line2"), 1.2))
                p.setBrush(QColor(12, 17, 26, 235))
                p.drawRoundedRect(QRectF(q.x() - s, q.y() - s, 2 * s, 2 * s), 4, 4)
                icn = {"bank": "lock", "gem": "dot", "museum": "box", "fuel": "bolt", "plane": "map", "anchor": "globe"}.get(ic, ic)
                draw_icon(p, icn, QRectF(q.x() - s * 0.7, q.y() - s * 0.7, s * 1.4, s * 1.4), qc("orange") if rob else qc("text"), 1.3)
                label(q + QPointF(0, s + 10), tr(name) + (" · " + tr("BOSS") if rob else ""), qc("orange") if rob else qc("sub"), 1)
        if en and S.get("map_loot", True):
            for q0, kind in self.loot:
                q = xf(q0)
                s = 3.2 * icon
                p.setPen(QPen(QColor(0, 0, 0, 180), 1))
                p.setBrush(qc("purple"))
                p.drawPolygon(QPolygonF([q + QPointF(0, -s), q + QPointF(s, 0), q + QPointF(0, s), q + QPointF(-s, 0)]))
        if en:
            for a in self.agents:
                if a["veh"] and not S.get("map_vehicles", True):
                    continue
                if not a["veh"] and not S.get("map_players", True):
                    continue
                q = xf(a["pos"])
                if a["veh"]:
                    col = QColor(S.get("map_vehicles_c", "#3CC8E8"))
                elif a["cop"]:
                    col = qc("accent2")
                elif a["team"]:
                    col = qc("green")
                else:
                    col = QColor(S.get("map_players_c", "#F04D58"))
                s = 4.2 * icon
                mk = S.get("map_marker", "Icons")
                p.setPen(QPen(QColor(0, 0, 0, 200), 1.2))
                p.setBrush(col)
                if mk == "Dots":
                    p.drawEllipse(q, s * 0.75, s * 0.75)
                    if not a["veh"] and S.get("map_names", True):
                        label(q + QPointF(0, -s - 2), a["name"], col, 3)
                    continue
                if mk == "Arrows":
                    d_ = a.get("dir", 0)
                    tip = q + QPointF(math.cos(d_) * s * 1.8, math.sin(d_) * s * 1.8)
                    lft = q + QPointF(math.cos(d_ + 2.5) * s * 1.3, math.sin(d_ + 2.5) * s * 1.3)
                    rgt = q + QPointF(math.cos(d_ - 2.5) * s * 1.3, math.sin(d_ - 2.5) * s * 1.3)
                    p.drawPolygon(QPolygonF([tip, lft, q, rgt]))
                    if not a["veh"] and S.get("map_names", True):
                        label(q + QPointF(0, -s - 5), a["name"], col, 3)
                    continue
                if a["veh"]:
                    p.save()
                    p.translate(q)
                    p.rotate(math.degrees(a.get("dir", 0)))
                    p.drawRoundedRect(QRectF(-s * 1.3, -s * 0.75, s * 2.6, s * 1.5), 2, 2)
                    p.restore()
                else:
                    p.drawEllipse(q, s, s)
                    p.setBrush(QColor(255, 255, 255, 220))
                    p.setPen(Qt.NoPen)
                    p.drawEllipse(q, s * 0.35, s * 0.35)
                    if S.get("map_names", True):
                        label(q + QPointF(0, -s - 4), a["name"], col, 3)
        # me
        q = xf(self.me)
        g = QRadialGradient(q, 26)
        g.setColorAt(0, QColor(255, 255, 255, 60))
        g.setColorAt(1, QColor(255, 255, 255, 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawEllipse(q, 26, 26)
        a = self.t * 0.12 + math.pi / 2
        tip = q + QPointF(math.cos(a) * 9, math.sin(a) * 9)
        l = q + QPointF(math.cos(a + 2.4) * 7, math.sin(a + 2.4) * 7)
        rr = q + QPointF(math.cos(a - 2.4) * 7, math.sin(a - 2.4) * 7)
        p.setPen(QPen(QColor(0, 0, 0, 220), 1.2))
        p.setBrush(qc("white"))
        p.drawPolygon(QPolygonF([tip, l, q, rr]))
        # labels with overlap hiding
        f = ui_font(tsize, QFont.Bold)
        p.setFont(f)
        fm = QFontMetrics(f)
        placed = []
        for pri, pt, text, col in sorted(labels, key=lambda x: -x[0]):
            w = fm.horizontalAdvance(text)
            rect = QRectF(pt.x() - w / 2 - 2, pt.y() - fm.ascent(), w + 4, fm.height())
            if S.get("map_hide_overlap", True) and any(rect.intersects(o) for o in placed):
                continue
            placed.append(rect)
            shadow_text(p, pt.x() - w / 2, pt.y(), text, col)
        p.setOpacity(1.0)
        p.setClipping(False)
        if self.mini:
            p.setPen(QPen(qc("accent", 170), 1.5))
            p.setBrush(Qt.NoBrush)
            if S.get("map_round", False):
                p.drawEllipse(box)
            else:
                p.drawRoundedRect(box, rad(12), rad(12))
            p.setFont(ui_font(7.5, QFont.Black))
            p.setPen(qc("red"))
            p.drawText(QRectF(box.center().x() - 8, box.top() + 3, 16, 14), Qt.AlignCenter, "N")
            p.setFont(mono_font(7))
            p.setPen(qc("sub"))
            p.drawText(box.adjusted(0, 0, -8, -6), Qt.AlignRight | Qt.AlignBottom, f"{S.get('map_range', 223)} m")
            if not en:
                p.setFont(ui_font(9.5, QFont.Bold, 1.2))
                centered_text(p, box.center().x(), box.center().y(), tr("MAP DISABLED"), qc("muted"))
            return
        # grid coordinates
        p.setFont(mono_font(6.8))
        for i in (range(10) if S.get("map_grid", True) else []):
            qx = xf(QPointF(i * 100 + 50, 0)).x()
            qy = xf(QPointF(0, i * 100 + 50)).y()
            if r.left() + 10 < qx < r.right() - 10:
                shadow_text(p, qx - 3, r.top() + 13, "ABCDEFGHIJ"[i], qc("muted"))
            if r.top() + 20 < qy < r.bottom() - 10:
                shadow_text(p, r.left() + 6, qy + 3, str(i + 1), qc("muted"))
        p.setPen(QPen(QColor(255, 255, 255, 16), 1))
        for i in (range(1, 10) if S.get("map_grid", True) else []):
            a1 = xf(QPointF(i * 100, 0))
            a2 = xf(QPointF(i * 100, 1000))
            p.drawLine(a1, a2)
            b1 = xf(QPointF(0, i * 100))
            b2 = xf(QPointF(1000, i * 100))
            p.drawLine(b1, b2)
        vignette(p, r)
        self.chip(p, r.left() + 10, r.top() + 10, tr("LIVE MAP") + " · " + tr(S.get("map_theme", "Tarkov")).upper(), qc("green"), True, self.t)
        p.setFont(mono_font(7.2))
        txt = f"x{self.zoom:.1f}"
        p.setPen(qc("sub"))
        p.drawText(r.adjusted(0, 8, -12, 0), Qt.AlignRight | Qt.AlignTop, txt)
        if not en:
            p.setFont(ui_font(10, QFont.Bold, 1.2))
            centered_text(p, r.center().x(), r.center().y(), tr("MAP DISABLED"), qc("white"))
        self.border(p, r)


# ────────────────────────────────────────────────────────────── HUD ──
class HudPreview(Canvas):
    NOTES = ["Config “Legit” loaded", "Aimbot armed", "3 PMC in ESP range", "Exfil available: ZB-1011"]

    def __init__(self, parent=None):
        super().__init__(parent, fps=40)
        self.setMinimumHeight(250)
        self.fps = 803

    def step(self, dt):
        if int(self.t * 4) != int((self.t - dt) * 4):
            self.fps = int(780 + 40 * math.sin(self.t) + random.uniform(-12, 12))

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        self.frame(p, r)
        hy = r.top() + r.height() * 0.55
        sky = QLinearGradient(r.topLeft(), QPointF(r.left(), hy))
        sky.setColorAt(0, QColor("#59665F"))
        sky.setColorAt(1, QColor("#AEB8AE"))
        p.fillRect(QRectF(r.left(), r.top(), r.width(), hy - r.top()), sky)
        sun = QRadialGradient(QPointF(r.left() + r.width() * 0.2, r.top() + r.height() * 0.22), r.width() * 0.35)
        sun.setColorAt(0, QColor(255, 250, 230, 160))
        sun.setColorAt(1, QColor(255, 250, 230, 0))
        p.fillRect(r, sun)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor("#25321F"))
        mes = QPainterPath(QPointF(r.left(), hy))
        mes.lineTo(QPointF(r.left() + r.width() * 0.05, hy - 18))
        mes.lineTo(QPointF(r.left() + r.width() * 0.22, hy - 22))
        mes.lineTo(QPointF(r.left() + r.width() * 0.27, hy - 6))
        mes.lineTo(QPointF(r.left() + r.width() * 0.62, hy - 4))
        mes.lineTo(QPointF(r.left() + r.width() * 0.68, hy - 26))
        mes.lineTo(QPointF(r.left() + r.width() * 0.84, hy - 24))
        mes.lineTo(QPointF(r.left() + r.width() * 0.9, hy))
        mes.closeSubpath()
        p.drawPath(mes)
        sand = QLinearGradient(QPointF(r.left(), hy), r.bottomLeft())
        sand.setColorAt(0, QColor("#55603E"))
        sand.setColorAt(1, QColor("#323A26"))
        p.fillRect(QRectF(r.left(), hy, r.width(), r.bottom() - hy), sand)
        rnd = random.Random(5)
        for _ in range(40):
            x = rnd.uniform(r.left(), r.right())
            y = rnd.uniform(hy + 6, r.bottom())
            p.setBrush(QColor(40, 55, 30, 90))
            p.drawEllipse(QPointF(x, y), rnd.uniform(2, 6), 1.2)
        p.fillRect(r, QColor(5, 8, 14, 40))

        sc = S.get("hud_scale", 100) / 100.0
        p.setOpacity(S.get("hud_opacity", 92) / 100.0)
        f_small = ui_font(7.4 * sc, QFont.Bold)
        # watermark
        if S.get("hud_watermark", True):
            parts = [("emblem", ""), ("t", "EFT Cheat")]
            if S.get("hud_fps", True):
                parts.append(("t", f"{self.fps} fps"))
            if S.get("hud_time", True):
                parts.append(("t", datetime.now().strftime("%H:%M:%S")))
            p.setFont(f_small)
            fm = p.fontMetrics()
            w = 26 * sc + sum(fm.horizontalAdvance(t) + 16 * sc for k, t in parts if k == "t")
            wm = QRectF(r.left() + 10, r.top() + 10, w, 22 * sc)
            p.setPen(QPen(qc("line2"), 1))
            p.setBrush(QColor(10, 14, 22, 225))
            p.drawRoundedRect(wm, 6, 6)
            p.setPen(Qt.NoPen)
            p.setBrush(qc("accent"))
            p.drawRect(QRectF(wm.left() + 6, wm.top(), wm.width() - 12, 1.6))
            draw_emblem(p, QRectF(wm.left() + 6 * sc, wm.center().y() - 6 * sc, 12 * sc, 12 * sc), self.t)
            x = wm.left() + 24 * sc
            tparts = [q for q in parts if q[0] == "t"]
            for i, (k, t) in enumerate(tparts):
                p.setPen(qc("white") if i == 0 else qc("sub"))
                p.drawText(QRectF(x, wm.top(), 200, wm.height()), Qt.AlignVCenter | Qt.AlignLeft, t)
                x += fm.horizontalAdvance(t) + 8 * sc
                if i < len(tparts) - 1:
                    p.setPen(qc("faint"))
                    p.drawText(QRectF(x - 2, wm.top(), 10, wm.height()), Qt.AlignVCenter | Qt.AlignLeft, "|")
                    x += 8 * sc
        # compass
        if S.get("hud_compass", True):
            cw = r.width() * 0.46 * sc
            cr = QRectF(r.center().x() - cw / 2, r.top() + 40 * sc, cw, 22 * sc)
            p.setPen(Qt.NoPen)
            g = QLinearGradient(cr.topLeft(), cr.topRight())
            g.setColorAt(0, QColor(10, 14, 22, 0))
            g.setColorAt(0.2, QColor(10, 14, 22, 190))
            g.setColorAt(0.8, QColor(10, 14, 22, 190))
            g.setColorAt(1, QColor(10, 14, 22, 0))
            p.setBrush(g)
            p.drawRect(cr)
            heading = (self.t * 9) % 360
            p.save()
            p.setClipRect(cr)
            p.setFont(ui_font(6.8 * sc, QFont.Bold))
            for deg in range(0, 360, 15):
                dd = ((deg - heading + 540) % 360) - 180
                x = cr.center().x() + dd * cw / 160
                if deg % 45 == 0:
                    lab = {0: "N", 45: "NE", 90: "E", 135: "SE", 180: "S", 225: "SW", 270: "W", 315: "NW"}[deg]
                    p.setPen(qc("red") if lab == "N" else qc("white"))
                    p.drawText(QRectF(x - 12, cr.top(), 24, cr.height()), Qt.AlignCenter, lab)
                else:
                    p.setPen(QPen(QColor(255, 255, 255, 120), 1))
                    p.drawLine(QPointF(x, cr.top() + 6), QPointF(x, cr.bottom() - 6))
            p.restore()
            p.setPen(Qt.NoPen)
            p.setBrush(qc("accent2"))
            cx = cr.center().x()
            p.drawPolygon(QPolygonF([QPointF(cx - 4, cr.bottom() + 5), QPointF(cx + 4, cr.bottom() + 5), QPointF(cx, cr.bottom() + 1)]))
        # keybinds
        y_right = r.top() + 76 * sc
        if S.get("hud_keybinds", True):
            rows = [("Aimbot", S.get("aim_key", "RMB"), tr("hold")), ("ESP", S.get("esp_key", "F2"), tr("toggle")),
                    ("Radar", S.get("radar_key", "F3"), tr("toggle"))]
            p.setFont(f_small)
            bw = 136 * sc
            y_right = r.top() + r.height() * 0.58
            kb = QRectF(r.right() - bw - 10, y_right, bw, (22 + 17 * len(rows)) * sc)
            self._panel(p, kb, tr("Keybinds"), sc)
            for i, (n, k, m) in enumerate(rows):
                yy = kb.top() + (24 + i * 17) * sc
                p.setFont(ui_font(7 * sc, QFont.DemiBold))
                p.setPen(qc("white"))
                p.drawText(QRectF(kb.left() + 8, yy, bw, 14 * sc), Qt.AlignVCenter | Qt.AlignLeft, tr(n))
                p.setPen(qc("accent2"))
                p.setFont(mono_font(6.6 * sc))
                p.drawText(QRectF(kb.left(), yy, bw - 8, 14 * sc), Qt.AlignVCenter | Qt.AlignRight, f"[{k}] {m}")
            y_right = kb.bottom() + 8
        if S.get("hud_spectators", False):
            bw = 136 * sc
            if not S.get("hud_keybinds", True):
                y_right = r.top() + r.height() * 0.58
            sp = QRectF(r.right() - bw - 10, y_right, bw, (22 + 17) * sc)
            self._panel(p, sp, tr("Spectators"), sc)
            p.setFont(ui_font(7 * sc, QFont.DemiBold))
            p.setPen(qc("sub"))
            p.drawText(QRectF(sp.left() + 8, sp.top() + 24 * sc, bw, 14 * sc), Qt.AlignVCenter | Qt.AlignLeft, tr("No spectators"))
        # notifications
        if S.get("hud_notifs", True):
            idx = int(self.t / 3.2) % len(self.NOTES)
            ph = (self.t % 3.2) / 3.2
            slide = min(1.0, ph * 8) if ph < 0.85 else max(0.0, 1 - (ph - 0.85) * 7)
            text = tr(self.NOTES[idx])
            p.setFont(ui_font(7.6 * sc, QFont.DemiBold))
            w = p.fontMetrics().horizontalAdvance(text) + 30 * sc
            nr = QRectF(r.left() + 10 - (1 - slide) * (w + 20), r.bottom() - 40 * sc, w, 24 * sc)
            p.setOpacity(S.get("hud_opacity", 92) / 100.0 * slide)
            p.setPen(QPen(qc("line2"), 1))
            p.setBrush(QColor(10, 14, 22, 225))
            p.drawRoundedRect(nr, 6, 6)
            p.setPen(Qt.NoPen)
            p.setBrush(qc("accent"))
            p.drawRoundedRect(QRectF(nr.left(), nr.top(), 3, nr.height()), 1.5, 1.5)
            p.setPen(qc("white"))
            p.drawText(nr.adjusted(12 * sc, 0, 0, 0), Qt.AlignVCenter | Qt.AlignLeft, text)
            p.setOpacity(S.get("hud_opacity", 92) / 100.0)
        # crosshair
        if S.get("hud_crosshair", True):
            col = QColor(S.get("hud_cross_c", "#35D07F"))
            sz = S.get("hud_cross_size", 8) * sc
            c = QPointF(r.center().x(), r.top() + r.height() * 0.5)
            style = S.get("hud_cross_style", "Cross")
            gap = S.get("hud_cross_gap", 3) * sc
            for pass_ in (0, 1):
                pen = QPen(QColor(0, 0, 0, 200), 3.4) if pass_ == 0 else QPen(col, 1.6)
                p.setPen(pen)
                p.setBrush(Qt.NoBrush)
                if style == "Cross":
                    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                        p.drawLine(c + QPointF(dx * gap, dy * gap), c + QPointF(dx * (gap + sz), dy * (gap + sz)))
                elif style == "Circle":
                    p.drawEllipse(c, sz, sz)
                if style in ("Dot", "Circle"):
                    if pass_ == 1:
                        p.setBrush(col)
                    p.drawEllipse(c, 1.8, 1.8)
        p.setOpacity(1.0)
        self.border(p, r)

    @staticmethod
    def _panel(p, rect, title, sc):
        p.setPen(QPen(qc("line2"), 1))
        p.setBrush(QColor(10, 14, 22, 225))
        p.drawRoundedRect(rect, 6, 6)
        p.setPen(Qt.NoPen)
        p.setBrush(qc("accent"))
        p.drawRect(QRectF(rect.left() + 6, rect.top(), rect.width() - 12, 1.6))
        p.setFont(ui_font(7.2 * sc, QFont.Bold))
        p.setPen(qc("white"))
        p.drawText(QRectF(rect.left(), rect.top() + 2, rect.width(), 18 * sc), Qt.AlignCenter, title)




# ───────────────────────────────────────────────────────────── layout ──
def scroll(widget: QWidget) -> QScrollArea:
    sa = QScrollArea()
    sa.setWidgetResizable(True)
    sa.setFrameShape(QFrame.NoFrame)
    sa.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
    sa.setWidget(widget)
    sa.viewport().setAutoFillBackground(False)
    widget.setAutoFillBackground(False)
    return sa


def column(*cards, stretch=True) -> QWidget:
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 4)
    lay.setSpacing(10)
    for c in cards:
        lay.addWidget(c)
    if stretch:
        lay.addStretch(1)
    return w


def two_columns(left, right, scroll_all=True) -> QWidget:
    """Two columns of cards. Each column scrolls independently."""
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(10)
    lay.addWidget(column(*left), 1)
    lay.addWidget(column(*right), 1)
    return scroll(w)


def preview_card(title_key, widget, height=None) -> Card:
    c = Card(title_key)
    c.lay.setContentsMargins(10, 12, 10, 10)
    if height:
        widget.setFixedHeight(height)
    c.add(widget)
    return c


class Page(QWidget):
    title_key = ""
    tabs: list = []

    def __init__(self, parent=None):
        super().__init__(parent)
        self.stack = QStackedWidget()
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.addWidget(self.stack)
        self.seg = None
        if self.tabs:
            self.seg = Segmented(self.tabs, 0)
            self.seg.changed.connect(self.set_tab)

    def set_tab(self, i):
        self.stack.setCurrentIndex(i)
        fade_in(self.stack.currentWidget(), 160, 8)


def fade_in(w: QWidget, ms=220, dy=10):
    if w is None or not S.get("ui_anim", True):
        return
    eff = QGraphicsOpacityEffect(w)
    w.setGraphicsEffect(eff)
    a = QPropertyAnimation(eff, b"opacity", w)
    a.setDuration(ms)
    a.setStartValue(0.0)
    a.setEndValue(1.0)
    a.setEasingCurve(QEasingCurve.OutCubic)

    def done():
        try:
            w.setGraphicsEffect(None)
        except RuntimeError:
            pass
    a.finished.connect(done)
    a.start(QPropertyAnimation.DeleteWhenStopped)
    if dy:
        start = w.pos()
        b = QPropertyAnimation(w, b"pos", w)
        b.setDuration(ms + 60)
        b.setStartValue(start + QPoint(0, dy))
        b.setEndValue(start)
        b.setEasingCurve(QEasingCurve.OutCubic)
        b.start(QPropertyAnimation.DeleteWhenStopped)


# ────────────────────────────────────────────────────────────── pages ──
class AimPage(Page):
    title_key = "Aimbot"
    tabs = ["Aimbot", "Triggerbot"]

    def __init__(self):
        super().__init__()
        g = Card("General")
        g.add(ToggleRow("aim_enabled", "Enabled", True))
        g.add(FieldRow("Aim key", KeyBind("aim_key", "RMB"), "aim_enabled"))
        g.add(FieldRow("Mode", Dropdown("aim_mode", [("Hold", "Hold"), ("Toggle", "Toggle"), ("Always", "Always")], "Hold", depends="aim_enabled"), "aim_enabled"))
        g.add(SliderRow("aim_fov", "Field of view", 1, 180, 90, "°", depends="aim_enabled"))
        g.add(SliderRow("aim_smooth", "Smoothing", 0, 100, 35, "%", depends="aim_enabled"))
        g.add(FieldRow("Targets", Dropdown("aim_targets", [("all", "Everyone"), ("pmc", "PMC only"), ("ai", "Scavs & bosses"), ("boss", "Bosses only")], "all", width=140, depends="aim_enabled"), "aim_enabled"))
        g.add(SliderRow("aim_distance", "Max distance", 10, 400, 250, " m", depends="aim_enabled"))
        bl = Card("Ballistics")
        bl.add(ToggleRow("aim_drop", "Bullet drop compensation", True, depends="aim_enabled"))
        bl.add(ToggleRow("aim_velocity", "Ammo velocity from weapon", True, depends="aim_enabled"))
        bl.add(ToggleRow("aim_armor", "Avoid armored zones", False, depends="aim_enabled"))
        bl.add(FieldRow("Ammo profile", Dropdown("aim_ammo", [("auto", "Auto"), ("m855a1", "5.56 M855A1"), ("bs", "7.62x39 BP"), ("igolnik", "5.45 Igolnik")], "auto", width=140, depends="aim_enabled"), "aim_enabled"))
        ch = Card("Checks")
        ch.add(ToggleRow("aim_visible", "Visible check", True, depends="aim_enabled"))
        ch.add(ToggleRow("aim_team", "Team check", True, depends="aim_enabled"))
        ch.add(ToggleRow("aim_knocked", "Ignore knocked", True, depends="aim_enabled"))
        ch.add(ToggleRow("aim_predict", "Movement prediction", False, depends="aim_enabled"))
        ch.add(ToggleRow("aim_draw_fov", "Draw FOV", True, color=("aim_fov_c", "#8CFF7E"),
                         gear=lambda f: f.add(ToggleRow("aim_fov_fill", "Fill circle", True)), depends="aim_enabled"))
        ch.add(ToggleRow("aim_draw_line", "Target line", True, depends="aim_enabled"))
        hb = Card("Hitboxes")
        hb.add(HitboxPicker())
        hb.add(FieldRow("Priority", Dropdown("aim_bone", [("head", "Head"), ("neck", "Neck"), ("chest", "Chest"), ("pelvis", "Pelvis"), ("closest", "Closest")], "head")))
        self.stack.addWidget(two_columns([g, ch, bl], [preview_card("Live preview", AimPreview(), 262), hb]))

        t = Card("Triggerbot")
        t.add(ToggleRow("trig_enabled", "Enabled", False))
        t.add(FieldRow("Trigger key", KeyBind("trig_key", "MB4"), "trig_enabled"))
        t.add(SliderRow("trig_delay", "Reaction delay", 0, 500, 120, " ms", depends="trig_enabled"))
        t.add(SliderRow("trig_hitchance", "Hit chance", 0, 100, 85, "%", depends="trig_enabled"))
        t.add(ToggleRow("trig_scoped", "Only when scoped", False, depends="trig_enabled"))
        t.add(ToggleRow("trig_burst", "Burst fire", False, depends="trig_enabled"))
        t.add(Note("Triggerbot fires when the aim point settles on a selected hitbox. Hit markers in the preview show each shot."))
        self.stack.addWidget(two_columns([t], [preview_card("Live preview", AimPreview(), 262)]))


ESP_PLAYER_ROWS = [
    ("box", "Box", True, "#FFFFFF", "box"), ("chams", "Chams", False, "#FF6B3D", "chams"),
    ("skeleton", "Skeleton", True, "#FFFFFF", None), ("head", "Head circle", False, "#FFFFFF", None),
    ("name", "Name", True, "#FFFFFF", None), ("clan", "Faction tag", True, None, None),
    ("dist", "Distance", True, None, None), ("weapon", "Weapon", True, "#9FB3D1", None),
    ("role", "Level & side", True, None, None), ("health", "Health bar", True, None, None),
    ("armor", "Armor", True, None, None), ("vehicle", "Gear value", True, None, None),
    ("snap", "Snapline", False, "#FFFFFF", "snap"), ("view", "View direction", False, "#F04D58", None),
    ("offscreen", "Offscreen arrows", True, "#F04D58", None),
]
ESP_NPC_ROWS = ["box", "chams", "skeleton", "head", "name", "dist", "weapon", "role", "health", "snap", "view", "offscreen"]


class VisualsPage(Page):
    title_key = "Visuals"
    tabs = ["PMC", "AI", "Loot"]

    def __init__(self):
        super().__init__()
        self.preview = EspPreview()
        # left column per tab, right column shared
        self.left = QStackedWidget()
        for cards in (self._actor_cards("p", None), self._actor_cards("n", ESP_NPC_ROWS), self._loot_cards()):
            col = column(*cards)
            col.layout().setContentsMargins(0, 0, 8, 4)
            self.left.addWidget(scroll(col))
        right = column(preview_card("Preview", self.preview, 318), self._entities())
        body = QWidget()
        lay = QHBoxLayout(body)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(10)
        lay.addWidget(self.left, 1)
        right.layout().setContentsMargins(0, 0, 8, 4)
        lay.addWidget(scroll(right), 1)
        self.stack.addWidget(body)

    def set_tab(self, i):
        self.left.setCurrentIndex(i)
        self.preview.mode = "pnl"[i]
        fade_in(self.left.currentWidget(), 160, 8)

    def _entities(self):
        c = Card("Nearby entities")
        c.lay.setContentsMargins(10, 12, 10, 8)
        c.add(EntityList())
        return c

    def _actor_cards(self, m, only):
        en = f"esp_{m}_enable"
        card = Card("PMC" if m == "p" else "AI (Scavs, bosses)")
        card.add(ToggleRow(en, "Enable", True))
        defaults_npc = {"box": True, "skeleton": False, "name": True, "dist": True, "health": True, "role": True}
        for key, label, d, color, gear in ESP_PLAYER_ROWS:
            if only and key not in only:
                continue
            if m == "n":
                d = defaults_npc.get(key, False)
                if key == "chams":
                    color = "#F4BE45"
            builder = None
            if gear == "box":
                def builder(f, m=m):
                    f.add(FieldRow("Box style", Dropdown(f"esp_{m}_box_style", [("2D", "2D"), ("Corner", "Corner"), ("3D", "3D")], "Corner", width=110)))
                    f.add(ToggleRow(f"esp_{m}_box_fill", "Filled box", False))
            elif gear == "chams":
                def builder(f, m=m):
                    f.add(FieldRow("Chams style", Dropdown(f"esp_{m}_chams_style", [("Flat", "Flat"), ("Glow", "Glow"), ("Wireframe", "Wireframe")], "Glow", width=118)))
                    f.add(ToggleRow(f"esp_{m}_chams_xqz", "Through walls", True))
            elif gear == "snap":
                def builder(f, m=m):
                    f.add(FieldRow("Snapline from", Dropdown(f"esp_{m}_snap_from", [("Bottom", "Bottom"), ("Center", "Center"), ("Top", "Top")], "Bottom", width=110)))
            card.add(ToggleRow(f"esp_{m}_{key}", label, d,
                               color=(f"esp_{m}_{key}_c", color) if color else None,
                               gear=builder, depends=en))
        flt = Card("Filters")
        if m == "p":
            flt.add(ToggleRow("esp_p_ignore_team", "Ignore teammates", True, depends=en))
            flt.add(ToggleRow("esp_p_ignore_knocked", "Ignore knocked", False, depends=en))
            flt.add(FieldRow("Toggle key", KeyBind("esp_key", "F2"), en))
        else:
            flt.add(ToggleRow("esp_n_civil", "Show Scavs", True, depends=en))
            flt.add(ToggleRow("esp_n_guards", "Show bosses & raiders", True, depends=en))
        flt.add(SliderRow(f"esp_{m}_maxdist", "Max distance", 25, 1000, 500 if m == "p" else 250, " m", step=5, depends=en))
        return [card, flt]

    def _loot_cards(self):
        c = Card("Loot")
        c.add(ToggleRow("esp_l_enable", "Enable", True))
        for key, label, color in (("cash", "Barter items", "#35D07F"), ("gems", "Valuables (LEDX, GPU)", "#3CC8E8"),
                                  ("weapons", "Weapons & boxes", "#FF8B3D"), ("keys", "Keycards", "#F4BE45")):
            c.add(ToggleRow(f"esp_l_{key}", label, True, color=(f"esp_l_{key}_c", color), depends="esp_l_enable"))
        d = Card("Display")
        d.add(ToggleRow("esp_l_box", "Box", True, depends="esp_l_enable"))
        d.add(ToggleRow("esp_l_name", "Name", True, depends="esp_l_enable"))
        d.add(ToggleRow("esp_l_value", "Value", True, depends="esp_l_enable"))
        d.add(ToggleRow("esp_l_dist", "Distance", True, depends="esp_l_enable"))
        d.add(SliderRow("esp_l_maxdist", "Max distance", 10, 300, 150, " m", depends="esp_l_enable"))
        return [c, d]


class RadarPage(Page):
    title_key = "Radar"

    def __init__(self):
        super().__init__()
        a = Card("Radar")
        a.add(ToggleRow("radar_enabled", "Enabled", True))
        a.add(FieldRow("Style", Dropdown("radar_style", [("Circle", "Circle"), ("Square", "Square")], "Circle", depends="radar_enabled"), "radar_enabled"))
        a.add(FieldRow("Toggle key", KeyBind("radar_key", "F3"), "radar_enabled"))
        a.add(SliderRow("radar_size", "Size", 0, 100, 100, "%", depends="radar_enabled"))
        a.add(SliderRow("radar_range", "Range", 50, 500, 250, " m", step=5, depends="radar_enabled"))
        a.add(SliderRow("radar_opacity", "Opacity", 20, 100, 90, "%", depends="radar_enabled"))
        a.add(SliderRow("radar_icon", "Icon size", 60, 180, 100, "%", depends="radar_enabled"))
        d = Card("Display")
        d.add(ToggleRow("radar_sweep", "Sweep animation", True, depends="radar_enabled"))
        d.add(ToggleRow("radar_grid", "Grid", True, depends="radar_enabled"))
        d.add(ToggleRow("radar_rotate", "Rotate with camera", True, depends="radar_enabled"))
        d.add(ToggleRow("radar_cone", "View cone", True, depends="radar_enabled",
                        gear=lambda f: f.add(SliderRow("radar_cone_deg", "Cone angle", 30, 120, 70, "°"))))
        d.add(ToggleRow("radar_names", "Names", True, depends="radar_enabled"))
        d.add(ToggleRow("radar_dist", "Distance", False, depends="radar_enabled"))
        sh = Card("Show")
        for key, label, color in (("radar_players", "PMC & bosses", "#F04D58"), ("radar_team", "Teammates", "#35D07F"),
                                  ("radar_npc", "Scavs", "#F4BE45"), ("radar_vehicles", "Exfils", "#3CC8E8"),
                                  ("radar_loot", "Loot", "#AE7BFF")):
            sh.add(ToggleRow(key, label, True, depends="radar_enabled"))
        self.radar = RadarWidget()
        rc = Card("Live radar")
        rc.lay.setContentsMargins(10, 12, 10, 10)
        self.radar.setFixedHeight(300)
        rc.add(self.radar)
        rc.add(RadarLegend(self.radar))
        self.stack.addWidget(two_columns([a, d], [rc, sh]))


class MapPage(Page):
    title_key = "Map"
    tabs = ["Minimap", "Big map"]

    def __init__(self):
        super().__init__()
        m = Card("Minimap")
        m.add(ToggleRow("map_enabled", "Enabled", True))
        m.add(SliderRow("map_size", "Size", 150, 600, 406, " px", depends="map_enabled"))
        m.add(SliderRow("map_range", "Range", 50, 500, 223, " m", depends="map_enabled"))
        m.add(SliderRow("map_opacity", "Opacity", 10, 100, 100, "%", depends="map_enabled"))
        m.add(ToggleRow("map_round", "Round minimap", False, depends="map_enabled"))
        m.add(SliderRow("map_icon_size", "Icon size", 50, 200, 132, "%", depends="map_enabled"))
        m.add(SliderRow("map_text_size", "Text size", 0, 100, 55, "%", depends="map_enabled"))
        m.add(ToggleRow("map_hide_overlap", "Hide overlapping labels", True, depends="map_enabled"))
        st = Card("Map style")
        st.add(FieldRow("Theme", Dropdown("map_theme", [(k, k) for k in MAP_THEMES], "Tarkov", width=128)))
        st.add(FieldRow("Markers", Dropdown("map_marker", [("Icons", "Icons"), ("Dots", "Dots"), ("Arrows", "Arrows")], "Icons", width=128)))
        st.add(ToggleRow("map_grid", "Grid & coordinates", True))
        st.add(ToggleRow("map_names", "Player names", True))
        st.add(ToggleRow("map_route", "Route to waypoint", True))
        st.add(ToggleRow("map_zones", "Danger zones", False))
        s = Card("Show")
        s.add(ToggleRow("map_players", "PMC", True, color=("map_players_c", "#F04D58")))
        s.add(ToggleRow("map_vehicles", "AI Scavs", True, color=("map_vehicles_c", "#F4BE45")))

        def loot_opts(f):
            f.add(ToggleRow("map_loot_cash", "Cash", True))
            f.add(ToggleRow("map_loot_gems", "Gems & valuables", True))
            f.add(ToggleRow("map_loot_crates", "Weapon crates", True))

        def place_opts(f):
            f.add(ToggleRow("map_places_shops", "Shops", True))
            f.add(ToggleRow("map_places_banks", "Banks & stores", True))
            f.add(ToggleRow("map_places_police", "Police stations", True))
        s.add(ToggleRow("map_loot", "Loot", True, gear=loot_opts))
        s.add(ToggleRow("map_places", "Places", True, gear=place_opts))
        s.add(ToggleRow("map_bases", "Extracts", True))
        s.add(ToggleRow("map_robbery", "Boss spawns", True))
        b = Card("Extract info")
        b.add(ToggleRow("map_base_owner", "Requirements", True, depends="map_bases"))
        b.add(ToggleRow("map_base_defense", "Extract timer", True, depends="map_bases"))
        b.add(ToggleRow("map_base_money", "Only open extracts", False, depends="map_bases"))
        mini = preview_card("Minimap preview", MapView(mini=True), 210)
        self.stack.addWidget(two_columns([m, st], [mini, s, b]))
        big = MapView(mini=False)
        holder = QWidget()
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 0, 6, 4)
        hl.setSpacing(8)
        bar = QHBoxLayout()
        bar.setSpacing(8)
        bar.addWidget(Dropdown("map_theme", [(k, k) for k in MAP_THEMES], "Tarkov", width=120))
        bar.addWidget(Dropdown("map_marker", [("Icons", "Icons"), ("Dots", "Dots"), ("Arrows", "Arrows")], "Icons", width=104))
        for key, lab in (("map_grid", "Grid"), ("map_route", "Route"), ("map_zones", "Zones")):
            tg = Toggle(S.get(key))
            tg.toggled.connect(lambda v, key=key: S.set(key, v))
            watch(key, lambda tg=tg, key=key: tg.setChecked(S.get(key)))
            l = QLabel()
            l.setFont(ui_font(8.6, QFont.DemiBold))
            l.setStyleSheet(f"color:{C['sub']};")
            on_lang(lambda l=l, lab=lab: l.setText(tr(lab)))
            bar.addWidget(tg)
            bar.addWidget(l)
        bar.addStretch(1)
        bz = IconButton("min", 28, 12, "Zoom out")
        bp = IconButton("plus", 28, 12, "Zoom in")
        bz.clicked.connect(lambda: big.zoom_by(1 / 1.25))
        bp.clicked.connect(lambda: big.zoom_by(1.25))
        bar.addWidget(bz)
        bar.addWidget(bp)
        hl.addLayout(bar)
        hl.addWidget(big, 1)
        self.stack.addWidget(holder)


class HudPage(Page):
    title_key = "HUD"

    def __init__(self):
        super().__init__()
        o = Card("Overlay")

        def wm(f):
            f.add(ToggleRow("hud_fps", "FPS counter", True))
            f.add(ToggleRow("hud_time", "Clock", True))
        o.add(ToggleRow("hud_watermark", "Watermark", True, gear=wm))
        o.add(ToggleRow("hud_compass", "Compass", True))
        o.add(ToggleRow("hud_keybinds", "Keybind list", True))
        o.add(ToggleRow("hud_spectators", "Spectator list", False))
        o.add(ToggleRow("hud_notifs", "Notifications", True))
        o.add(SliderRow("hud_scale", "HUD scale", 70, 130, 100, "%"))
        o.add(SliderRow("hud_opacity", "HUD opacity", 30, 100, 92, "%"))
        c = Card("Crosshair")
        c.add(ToggleRow("hud_crosshair", "Custom crosshair", True, color=("hud_cross_c", "#35D07F")))
        c.add(FieldRow("Style", Dropdown("hud_cross_style", [("Cross", "Cross"), ("Dot", "Dot"), ("Circle", "Circle")], "Cross", depends="hud_crosshair"), "hud_crosshair"))
        c.add(SliderRow("hud_cross_size", "Size", 2, 20, 8, " px", depends="hud_crosshair"))
        c.add(SliderRow("hud_cross_gap", "Gap", 0, 10, 3, " px", depends="hud_crosshair"))
        self.stack.addWidget(two_columns([o, c], [preview_card("Preview", HudPreview(), 300)]))


class SessionPanel(QWidget):
    MAIN = ["aim_enabled", "trig_enabled", "esp_p_enable", "esp_n_enable", "esp_l_enable", "radar_enabled",
            "map_enabled", "hud_watermark", "misc_norecoil", "misc_stamina", "loot_items", "w_exfil"]

    def __init__(self, parent=None):
        super().__init__(parent)
        self.start = time.time()
        self.setFixedHeight(140)
        t = QTimer(self)
        t.timeout.connect(self.update)
        t.start(500)
        on_lang(self.update)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        up = int(time.time() - self.start)
        active = sum(1 for k in self.MAIN if S.get(k, False))
        tiles = [("Uptime", f"{up // 3600:02d}:{up // 60 % 60:02d}:{up % 60:02d}", qc("text")),
                 ("Modules", f"{active}/{len(self.MAIN)}", qc("accent2")),
                 ("Config", S.get("active_config", "Default"), qc("text")),
                 ("Status", tr("Active"), qc("green"))]
        w = (self.width() - 8) / 2
        for i, (k, v, col) in enumerate(tiles):
            r = QRectF((i % 2) * (w + 8), (i // 2) * 70, w, 62)
            p.setPen(QPen(qc("line"), 1))
            p.setBrush(qc("field"))
            p.drawRoundedRect(r, 9, 9)
            p.setFont(ui_font(7, QFont.Bold, 0.8))
            p.setPen(qc("muted"))
            p.drawText(r.adjusted(12, 10, -8, 0), Qt.AlignTop | Qt.AlignLeft, tr(k).upper())
            p.setFont(ui_font(12, QFont.Bold))
            p.setPen(col)
            p.drawText(r.adjusted(12, 0, -8, -9), Qt.AlignBottom | Qt.AlignLeft,
                       p.fontMetrics().elidedText(v, Qt.ElideRight, int(r.width() - 20)))
            if k == "Status":
                a = 120 + 120 * abs(math.sin(time.time() * 2))
                p.setPen(Qt.NoPen)
                p.setBrush(qc("green", a))
                p.drawEllipse(QPointF(r.right() - 14, r.top() + 15), 4, 4)


class MiscPage(Page):
    title_key = "Misc"

    def __init__(self):
        super().__init__()
        wp = Card("Weapon")
        wp.add(ToggleRow("misc_norecoil", "No recoil", False, badge=("High", "red")))
        wp.add(SliderRow("misc_recoil_val", "Recoil reduction", 0, 100, 70, "%", depends="misc_norecoil"))
        wp.add(ToggleRow("misc_nosway", "No sway", True, badge=("Medium", "orange")))
        wp.add(ToggleRow("misc_ads", "Instant aim down sights", False, badge=("Medium", "orange")))
        wp.add(ToggleRow("misc_malf", "No malfunctions", True, badge=("Low", "green")))
        wp.add(ToggleRow("misc_reload", "Fast reload & mag check", False, badge=("Medium", "orange")))
        pl = Card("Player")
        pl.add(ToggleRow("misc_stamina", "Infinite stamina", True, badge=("Low", "green")))
        pl.add(ToggleRow("misc_weight", "Ignore overweight", False, badge=("Medium", "orange")))
        pl.add(ToggleRow("misc_search", "Instant search", True, badge=("Medium", "orange")))
        pl.add(ToggleRow("misc_examine", "Instant examine", True, badge=("Low", "green")))
        pl.add(ToggleRow("misc_visor", "No visor overlay", True, badge=("Low", "green")))
        vs = Card("Vision")
        vs.add(ToggleRow("misc_nvg", "Night vision boost", False))
        vs.add(ToggleRow("misc_thermal", "Thermal vision", False))
        vs.add(ToggleRow("misc_fullbright", "Full bright", False))
        vs.add(ToggleRow("misc_nograss", "Remove grass", True))
        vs.add(ToggleRow("misc_streamproof", "Stream proof", True))
        nt = Card("Alerts")
        nt.add(ToggleRow("misc_n_boss", "Boss spawned", True))
        nt.add(ToggleRow("misc_n_pmc", "PMC nearby", True))
        nt.add(ToggleRow("misc_n_nade", "Grenade warning", True))
        nt.add(ToggleRow("misc_sound", "Sound feedback", False))
        se = Card("Session")
        se.add(SessionPanel())
        self.stack.addWidget(two_columns([wp, pl], [se, vs, nt]))


LOOT_DB = [
    ("Red Keycard", 17_000_000, "key"), ("Green Keycard", 12_180_000, "key"), ("T-7 Thermal Goggles", 11_100_000, "gear"),
    ("THICC Items case", 8_800_000, "gear"), ("Dorm room 314 marked key", 7_880_000, "key"), ("RB-BK marked key", 7_000_000, "key"),
    ("Blue Keycard", 6_500_000, "key"), ("THICC Weapon case", 6_200_000, "gear"), ("Black Keycard", 5_600_000, "key"),
    ("RB-VO marked key", 4_890_000, "key"), ("Violet Keycard", 4_670_000, "key"), ("RB-PKPM marked key", 3_500_000, "key"),
    ("Yellow Keycard", 3_200_000, "key"), ("LEDX Skin Transilluminator", 1_240_000, "barter"), ("Graphics card", 780_000, "barter"),
    ("Physical Bitcoin", 452_000, "barter"), ("Intelligence folder", 410_000, "barter"), ("Moonshine", 380_000, "barter"),
    ("Ophthalmoscope", 320_000, "barter"), ("Virtex processor", 290_000, "barter"), ("Bronze lion", 240_000, "barter"),
    ("Tetriz portable game", 210_000, "barter"), ("Military power filter", 185_000, "barter"), ("Golden Rooster", 160_000, "barter"),
    ("Secure Flash drive", 120_000, "quest"), ("Gas analyzer", 95_000, "quest"), ("Golden Zibbo lighter", 70_000, "quest"),
]
LOOT_COL = {"key": "#F04D58", "gear": "#AE7BFF", "barter": "#3CC8E8", "quest": "#F4BE45"}


def rub(v: int) -> str:
    if v >= 1_000_000:
        return f"{v / 1_000_000:.2f}M ₽"
    if v >= 1000:
        return f"{v / 1000:.0f}K ₽"
    return f"{v} ₽"


class LootList(QWidget):
    ROW = 26

    def __init__(self, parent=None):
        super().__init__(parent)
        S.ensure("loot_off", [])
        self.query = ""
        self._hover = -1
        self.items = []
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        watch(["loot_filter", "loot_min_price", "loot_off"], self.refresh)
        on_lang(self.refresh)
        self.refresh()

    def refresh(self):
        flt = S.get("loot_filter", "custom")
        mn = S.get("loot_min_price", 250_000)
        out = []
        for name, price, cat in LOOT_DB:
            if flt == "custom" and price < mn:
                continue
            if flt not in ("all", "custom") and cat != flt:
                continue
            if self.query and self.query.lower() not in name.lower():
                continue
            out.append((name, price, cat))
        self.items = out
        self.setFixedHeight(max(40, len(out) * self.ROW + 6))
        self.update()

    def set_query(self, q):
        self.query = q.strip()
        self.refresh()

    def mouseMoveEvent(self, e):
        i = int((e.position().y() - 3) // self.ROW)
        self._hover = i if 0 <= i < len(self.items) else -1
        self.update()

    def leaveEvent(self, e):
        self._hover = -1
        self.update()

    def mousePressEvent(self, e):
        i = int((e.position().y() - 3) // self.ROW)
        if 0 <= i < len(self.items):
            off = list(S.get("loot_off", []))
            n = self.items[i][0]
            if n in off:
                off.remove(n)
            else:
                off.append(n)
            S.set("loot_off", off)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(qc("line"), 1))
        p.setBrush(qc("field"))
        p.drawRoundedRect(r, rad(8), rad(8))
        if not self.items:
            p.setFont(ui_font(8.6))
            p.setPen(qc("muted"))
            p.drawText(r, Qt.AlignCenter, tr("Nothing found"))
            return
        off = S.get("loot_off", [])
        for i, (name, price, cat) in enumerate(self.items):
            y = 3 + i * self.ROW
            row = QRectF(4, y, r.width() - 8, self.ROW - 2)
            on = name not in off
            if i == self._hover:
                p.setPen(Qt.NoPen)
                p.setBrush(qc("white", 9))
                p.drawRoundedRect(row, rad(6), rad(6))
            if on:
                draw_icon(p, "check", QRectF(row.left() + 6, row.center().y() - 6, 12, 12), qc("accent2"), 1.9)
            else:
                p.setPen(QPen(qc("faint"), 1.2))
                p.setBrush(Qt.NoBrush)
                p.drawRoundedRect(QRectF(row.left() + 7, row.center().y() - 5, 10, 10), 2.5, 2.5)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(LOOT_COL[cat]))
            p.drawEllipse(QPointF(row.left() + 27, row.center().y()), 2.6, 2.6)
            p.setFont(ui_font(8.8, QFont.DemiBold))
            p.setPen(qc("text") if on else qc("muted"))
            p.drawText(QRectF(row.left() + 35, row.top(), row.width() - 120, row.height()), Qt.AlignVCenter | Qt.AlignLeft,
                       p.fontMetrics().elidedText(name, Qt.ElideRight, int(row.width() - 125)))
            p.setFont(mono_font(8.2))
            p.setPen(qc("accent2") if (on and price >= 1_000_000) else (qc("sub") if on else qc("faint")))
            p.drawText(QRectF(row.left(), row.top(), row.width() - 8, row.height()), Qt.AlignVCenter | Qt.AlignRight, rub(price))


class LootPage(Page):
    title_key = "Loot"

    def __init__(self):
        super().__init__()
        f = Card("Item filter")
        f.add(FieldRow("Filter", Dropdown("loot_filter", [("custom", "Custom (price)"), ("all", "All items"), ("key", "Keys & keycards"),
                                                           ("barter", "Barter"), ("gear", "Gear & cases"), ("quest", "Quest items")],
                                          "custom", width=150)))
        lst = LootList()
        search = QLineEdit()
        search.setFixedHeight(30)
        on_lang(lambda: search.setPlaceholderText(tr("Search items…")))
        search.textChanged.connect(lst.set_query)
        f.add(search)
        f.add(lst)
        f.add(SliderRow("loot_min_price", "Minimum price", 0, 2_000_000, 250_000, step=25_000, fmt=lambda v: rub(int(v))))
        m = Card("Main")

        def cont_opts(fl):
            for key, lab, d in (("loot_c_all", "Show all items", True), ("loot_c_dark", "Dark background", True),
                                ("loot_c_title", "Container title", True), ("loot_c_icon", "Container icon", True),
                                ("loot_c_dist", "Distance to container", True), ("loot_c_hide", "Hide contents behind icon", True),
                                ("loot_c_price", "Price under icon", True), ("loot_c_dist2", "Distance under icon", True)):
                fl.add(ToggleRow(key, lab, d))
            fl.add(SliderRow("loot_c_maxd", "Max distance", 10, 1000, 1000, "M"))
        m.add(ToggleRow("loot_items", "Items", True, gear=lambda fl: fl.add(ToggleRow("loot_i_stack", "Stack identical items", True))))
        m.add(ToggleRow("loot_containers", "Containers", True, color=("loot_containers_c", "#E07A7A"), gear=cont_opts))
        m.add(ToggleRow("loot_corpses", "Corpses", True, color=("loot_corpses_c", "#F4A23C")))
        m.add(ToggleRow("loot_quest", "Quest items", True, color=("loot_quest_c", "#F05A3C")))
        m.add(ToggleRow("loot_airdrops", "Airdrops", False, color=("loot_airdrops_c", "#B07A55")))
        d = Card("Display")
        d.add(FieldRow("Price source", Dropdown("loot_price", [("flea", "Flea market"), ("trader", "Best trader"), ("max", "Highest")], "flea", width=140)))
        d.add(ToggleRow("loot_price_slot", "Price per slot", False))
        d.add(ToggleRow("loot_highlight", "Highlight valuable items", True))
        d.add(SliderRow("loot_maxdist", "Max distance", 10, 1000, 350, " m", step=10))
        self.stack.addWidget(two_columns([f], [m, d]))


class WorldPage(Page):
    title_key = "World"

    def __init__(self):
        super().__init__()
        ex = Card("Extracts")
        ex.add(ToggleRow("w_exfil", "Show extracts", True, color=("w_exfil_c", "#3CC8E8")))
        ex.add(ToggleRow("w_exfil_open", "Only available", False, depends="w_exfil"))
        ex.add(ToggleRow("w_exfil_req", "Requirements", True, depends="w_exfil"))
        ex.add(ToggleRow("w_exfil_timer", "Extract timer", True, depends="w_exfil"))
        ex.add(ToggleRow("w_exfil_scav", "Co-op & Scav extracts", False, depends="w_exfil"))
        hz = Card("Hazards")
        hz.add(ToggleRow("w_mines", "Minefields", True, color=("w_mines_c", "#F04D58")))
        hz.add(ToggleRow("w_trip", "Tripwires", True, color=("w_trip_c", "#FF8B3D")))
        hz.add(ToggleRow("w_sniper", "Sniper zones", False, color=("w_sniper_c", "#F4BE45")))
        hz.add(ToggleRow("w_nade", "Grenades", True, color=("w_nade_c", "#F04D58"),
                         gear=lambda f: (f.add(ToggleRow("w_nade_traj", "Trajectory", True)), f.add(ToggleRow("w_nade_timer", "Fuse timer", True)))))
        ob = Card("Objects")
        ob.add(ToggleRow("w_questzones", "Quest zones", True, color=("w_questzones_c", "#F4BE45")))
        ob.add(ToggleRow("w_doors", "Locked doors & keys", True, color=("w_doors_c", "#AE7BFF")))
        ob.add(ToggleRow("w_switch", "Switches & levers", False))
        ob.add(ToggleRow("w_btr", "BTR & vehicles", False))
        en = Card("Environment")
        en.add(ToggleRow("w_day", "Always day", False))
        en.add(ToggleRow("w_fog", "No fog", True))
        en.add(ToggleRow("w_rain", "No rain", False))
        en.add(SliderRow("w_dist", "Draw distance", 50, 1500, 600, " m", step=50))
        self.stack.addWidget(two_columns([ex, hz], [ob, en]))


# ─────────────────────────────────────────────────────────── configs ──
PRESETS = {
    "Legit": ("Legit", {"aim_fov": 35, "aim_smooth": 70, "aim_visible": True, "aim_draw_fov": False,
                        "esp_p_box_style": "Corner", "esp_p_skeleton": False, "esp_p_chams": False,
                        "misc_norecoil": False, "loot_min_price": 400000}),
    "Rage": ("Rage", {"aim_fov": 180, "aim_smooth": 0, "aim_visible": False, "aim_predict": True,
                      "trig_enabled": True, "esp_p_chams": True, "esp_p_snap": True, "esp_p_box_style": "3D",
                      "misc_norecoil": True, "misc_recoil_val": 100, "misc_ads": True}),
    "Visuals": ("Visuals", {"aim_enabled": False, "esp_p_chams": True, "esp_p_chams_style": "Glow",
                            "esp_p_skeleton": True, "esp_p_view": True, "radar_names": True, "map_robbery": True, "w_exfil": True}),
}
TAG_COL = {"Legit": "green", "Rage": "red", "Visuals": "purple", "Custom": "accent"}


def list_configs():
    out = []
    try:
        CONFIG_DIR.mkdir(parents=True, exist_ok=True)
        if not any(CONFIG_DIR.glob("*.json")):
            now = datetime.now().strftime("%d.%m.%Y %H:%M")
            for name, (tag, vals) in PRESETS.items():
                (CONFIG_DIR / f"{name}.json").write_text(json.dumps(
                    {"name": name, "tag": tag, "created": now, "updated": now, "author": USER_NAME, "values": vals},
                    indent=2, ensure_ascii=False), encoding="utf-8")
        for f in sorted(CONFIG_DIR.glob("*.json")):
            try:
                d = json.loads(f.read_text(encoding="utf-8"))
                d["_file"] = f
                out.append(d)
            except Exception:
                pass
    except Exception:
        pass
    return out


class ConfigList(QWidget):
    selected = Signal(int)
    activated = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.items = []
        self.index = 0
        self._hover = -1
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        on_lang(self.update)
        watch("active_config", self.update)

    def set_items(self, items):
        self.items = items
        self.index = min(self.index, max(0, len(items) - 1))
        self.setFixedHeight(max(60, len(items) * 54))
        self.update()

    def _row(self, y):
        i = int(y // 54)
        return i if 0 <= i < len(self.items) else -1

    def mouseMoveEvent(self, e):
        self._hover = self._row(e.position().y())
        self.update()

    def leaveEvent(self, e):
        self._hover = -1
        self.update()

    def mousePressEvent(self, e):
        i = self._row(e.position().y())
        if i >= 0:
            self.index = i
            self.update()
            self.selected.emit(i)

    def mouseDoubleClickEvent(self, e):
        i = self._row(e.position().y())
        if i >= 0:
            self.activated.emit(i)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if not self.items:
            p.setFont(ui_font(9))
            p.setPen(qc("muted"))
            p.drawText(self.rect(), Qt.AlignCenter, tr("No configs yet"))
            return
        active = S.get("active_config", "")
        for i, d in enumerate(self.items):
            r = QRectF(0, i * 54 + 2, self.width(), 50)
            sel = i == self.index
            p.setPen(QPen(qc("accent", 150), 1) if sel else QPen(qc("line"), 1))
            p.setBrush(qc("accent_dim") if sel else (qc("white", 8) if i == self._hover else qc("field")))
            p.drawRoundedRect(r, rad(9), rad(9))
            col = qc(TAG_COL.get(d.get("tag", "Custom"), "accent"))
            ib = QRectF(r.left() + 9, r.top() + 9, 32, 32)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(col.red(), col.green(), col.blue(), 40))
            p.drawRoundedRect(ib, 8, 8)
            draw_icon(p, "folder", ib.adjusted(8, 8, -8, -8), col, 1.5)
            p.setFont(ui_font(9.2, QFont.Bold))
            p.setPen(qc("white"))
            p.drawText(QRectF(r.left() + 50, r.top() + 7, r.width() - 150, 18), Qt.AlignVCenter | Qt.AlignLeft, d.get("name", "?"))
            p.setFont(ui_font(7.6))
            p.setPen(qc("muted"))
            p.drawText(QRectF(r.left() + 50, r.top() + 26, r.width() - 130, 16), Qt.AlignVCenter | Qt.AlignLeft,
                       f"{tr('by')} {d.get('author', USER_NAME)} · {d.get('updated', '')}")
            tag = tr(d.get("tag", "Custom")).upper()
            p.setFont(ui_font(6.8, QFont.Bold, 0.6))
            tw = p.fontMetrics().horizontalAdvance(tag) + 14
            tr_ = QRectF(r.right() - tw - (34 if d.get("name") == active else 10), r.center().y() - 8, tw, 16)
            p.setPen(QPen(QColor(col.red(), col.green(), col.blue(), 100), 1))
            p.setBrush(QColor(col.red(), col.green(), col.blue(), 30))
            p.drawRoundedRect(tr_, 8, 8)
            p.setPen(col)
            p.drawText(tr_, Qt.AlignCenter, tag)
            if d.get("name") == active:
                p.setPen(Qt.NoPen)
                p.setBrush(qc("green"))
                p.drawEllipse(QPointF(r.right() - 17, r.center().y()), 8, 8)
                draw_icon(p, "check", QRectF(r.right() - 23, r.center().y() - 6, 12, 12), qc("bg"), 2)


class ConfigsPage(Page):
    title_key = "Configs"

    def __init__(self):
        super().__init__()
        S.ensure("active_config", "Default")
        lc = Card("Configs")
        self.list = ConfigList()
        lc.add(self.list)
        row = QHBoxLayout()
        row.setSpacing(6)
        row.setContentsMargins(0, 8, 0, 0)
        b_new = Button("New", "primary", "plus")
        b_load = Button("Load", "ghost", "download")
        b_save = Button("Save", "ghost", "save")
        b_del = Button("Delete", "danger", "trash")
        for b in (b_new, b_save):
            row.addWidget(b)
        row.addStretch(1)
        lc.add_layout(row)
        self.details = Card("Details")
        self.d_name = QLabel()
        self.d_name.setFont(ui_font(13, QFont.Bold))
        self.d_name.setStyleSheet(f"color:{C['text']}; padding: 2px 4px;")
        self.d_meta = QLabel()
        self.d_meta.setFont(ui_font(8.4))
        self.d_meta.setWordWrap(True)
        self.d_meta.setStyleSheet(f"color:{C['sub']}; padding: 2px 4px;")
        self.details.add(self.d_name)
        self.details.add(self.d_meta)
        r3 = QHBoxLayout()
        r3.setContentsMargins(0, 8, 0, 0)
        r3.setSpacing(6)
        b_load.kind = "primary"
        r3.addWidget(b_load)
        r3.addWidget(b_del)
        r3.addStretch(1)
        self.details.add_layout(r3)
        sh = Card("Share")
        sh.add(Note("Export copies the selected config to the clipboard as JSON. Import reads it back."))
        r2 = QHBoxLayout()
        r2.setSpacing(6)
        b_exp = Button("Export", "ghost", "upload")
        b_imp = Button("Import", "ghost", "download")
        r2.addWidget(b_exp)
        r2.addWidget(b_imp)
        r2.addStretch(1)
        sh.add_layout(r2)
        self.stack.addWidget(two_columns([lc], [self.details, sh]))
        b_new.clicked.connect(self.new)
        b_load.clicked.connect(self.load)
        b_save.clicked.connect(self.save)
        b_del.clicked.connect(self.delete)
        b_exp.clicked.connect(self.export)
        b_imp.clicked.connect(self.import_)
        self.list.selected.connect(lambda i: self._show())
        self.list.activated.connect(lambda i: self.load())
        on_lang(self._show)
        self.refresh()

    def refresh(self):
        self.list.set_items(list_configs())
        self._show()

    def _cur(self):
        if 0 <= self.list.index < len(self.list.items):
            return self.list.items[self.list.index]
        return None

    def _show(self):
        d = self._cur()
        if not d:
            self.d_name.setText("—")
            self.d_meta.setText(tr("No configs yet"))
            return
        self.d_name.setText(d.get("name", "?"))
        vals = d.get("values", {})
        lines = [f"{tr('Type')}: {tr(d.get('tag', 'Custom'))}", f"{tr('Author')}: {d.get('author', USER_NAME)}",
                 f"{tr('Created')}: {d.get('created', '')}", f"{tr('Updated')}: {d.get('updated', '')}",
                 f"{tr('Settings stored')}: {len(vals)}"]
        self.d_meta.setText("\n".join(lines))

    def _write(self, name, tag, values, created=None):
        now = datetime.now().strftime("%d.%m.%Y %H:%M")
        safe = "".join(ch for ch in name if ch.isalnum() or ch in " _-").strip() or "Config"
        (CONFIG_DIR / f"{safe}.json").write_text(json.dumps(
            {"name": safe, "tag": tag, "created": created or now, "updated": now, "author": USER_NAME, "values": values},
            indent=2, ensure_ascii=False), encoding="utf-8")
        return safe

    def new(self):
        name, ok = QInputDialog.getText(self.window(), tr("New config"), tr("Config name"))
        if ok and name.strip():
            safe = self._write(name.strip(), "Custom", S.snapshot())
            S.set("active_config", safe)
            self.refresh()
            for i, d in enumerate(self.list.items):
                if d["name"] == safe:
                    self.list.index = i
            self._show()
            toast("Config created", "ok", f": {safe}")

    def load(self):
        d = self._cur()
        if d:
            S.apply(d.get("values", {}))
            S.set("active_config", d["name"])
            toast("Config loaded", "ok", f": {d['name']}")

    def save(self):
        d = self._cur()
        if d:
            self._write(d["name"], d.get("tag", "Custom"), S.snapshot(), d.get("created"))
            S.set("active_config", d["name"])
            self.refresh()
            toast("Config saved", "ok", f": {d['name']}")

    def delete(self):
        d = self._cur()
        if not d:
            return
        box = QMessageBox(self.window())
        box.setWindowTitle(tr("Delete"))
        box.setText(tr("Delete this config?") + f"\n{d['name']}")
        yes = box.addButton(tr("Delete"), QMessageBox.DestructiveRole)
        box.addButton(tr("Cancel"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is yes:
            try:
                Path(d["_file"]).unlink()
            except Exception:
                pass
            self.list.index = 0
            self.refresh()
            toast("Config deleted", "info")

    def export(self):
        d = self._cur()
        if d:
            data = {k: v for k, v in d.items() if k != "_file"}
            QGuiApplication.clipboard().setText(json.dumps(data, ensure_ascii=False))
            toast("Copied to clipboard", "ok")

    def import_(self):
        try:
            d = json.loads(QGuiApplication.clipboard().text())
            assert isinstance(d.get("values"), dict)
            safe = self._write(d.get("name", "Imported"), d.get("tag", "Custom"), d["values"])
            self.refresh()
            toast("Config imported", "ok", f": {safe}")
        except Exception:
            toast("Clipboard has no valid config", "err")


# ─────────────────────────────────────────────────────────── settings ──
class ThemePicker(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.names = list(THEMES.keys())
        self.setFixedSize(len(self.names) * 26 + 4, 26)
        self.setCursor(Qt.PointingHandCursor)
        watch("theme", self.update)
        on_lang(lambda: self.setToolTip(", ".join(tr(n) for n in self.names)))

    def mousePressEvent(self, e):
        i = int(e.position().x() // 26)
        if 0 <= i < len(self.names):
            S.set("theme", self.names[i])

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        cur = S.get("theme", "Tarkov")
        for i, n in enumerate(self.names):
            c = QPointF(i * 26 + 13, 13)
            col = QColor(THEMES[n]["accent"])
            if n == cur:
                p.setPen(QPen(col, 1.6))
                p.setBrush(Qt.NoBrush)
                p.drawEllipse(c, 11, 11)
            p.setPen(Qt.NoPen)
            p.setBrush(col)
            p.drawEllipse(c, 7.5, 7.5)


class InfoRows(QWidget):
    def __init__(self, rows, parent=None):
        super().__init__(parent)
        self.rows = rows
        self.setFixedHeight(len(rows) * 26 + 4)
        on_lang(self.update)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        for i, (k, v, col) in enumerate(self.rows):
            y = i * 26
            p.setFont(ui_font(8.8, QFont.Medium))
            p.setPen(qc("muted"))
            p.drawText(QRectF(4, y, 200, 24), Qt.AlignVCenter | Qt.AlignLeft, tr(k))
            p.setFont(ui_font(8.8, QFont.DemiBold))
            p.setPen(qc(col))
            p.drawText(QRectF(0, y, self.width() - 6, 24), Qt.AlignVCenter | Qt.AlignRight, tr(v))
            if i < len(self.rows) - 1:
                p.setPen(QPen(qc("line"), 1))
                p.drawLine(QPointF(4, y + 25), QPointF(self.width() - 4, y + 25))


class AccountHeader(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(58)
        on_lang(self.update)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        av = QRectF(4, 6, 46, 46)
        g = QLinearGradient(av.topLeft(), av.bottomRight())
        g.setColorAt(0, qc("accent2"))
        g.setColorAt(1, qc("accent_dim"))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(av, 12, 12)
        draw_icon(p, "user", av.adjusted(11, 11, -11, -11), qc("white"), 1.8)
        p.setFont(ui_font(12, QFont.Bold))
        p.setPen(qc("white"))
        p.drawText(QRectF(62, 8, 200, 22), Qt.AlignVCenter | Qt.AlignLeft, USER_NAME)
        p.setFont(ui_font(8.2, QFont.DemiBold))
        p.setPen(qc("accent2"))
        p.drawText(QRectF(62, 30, 220, 18), Qt.AlignVCenter | Qt.AlignLeft, tr("Premium · Lifetime license"))


class SettingsPage(Page):
    title_key = "Settings"

    def __init__(self):
        super().__init__()
        ui = Card("Interface")
        lang = Segmented(["EN", "RU"], 0 if S.get("lang", "EN") == "EN" else 1, height=28, compact=True)
        lang.changed.connect(lambda i: S.set("lang", ["EN", "RU"][i]))
        watch("lang", lambda: lang.setIndex(0 if S.get("lang") == "EN" else 1))
        ui.add(FieldRow("Language", lang))
        ui.add(FieldRow("Accent color", ThemePicker()))
        ui.add(FieldRow("Menu key", KeyBind("menu_key", "INSERT")))
        ui.add(ToggleRow("ui_anim", "Animations", True))
        ui.add(ToggleRow("on_top", "Always on top", False))
        ui.add(SliderRow("win_opacity", "Window opacity", 60, 100, 100, "%"))
        ap = Card("Appearance")
        ap.add(FieldRow("Toggle style", Dropdown("ui_toggle", [("Pill", "Pill"), ("Square", "Square"), ("Checkbox", "Checkbox")], "Pill", width=100)))
        ap.add(FieldRow("Button style", Dropdown("ui_btn", [("Gradient", "Gradient"), ("Flat", "Flat"), ("Outline", "Outline")], "Gradient", width=100)))
        ap.add(FieldRow("Background", Dropdown("ui_bg", [("Clean", "Clean"), ("Grid", "Grid"), ("Dots", "Dots"), ("Carbon", "Carbon")], "Clean", width=100)))
        ap.add(SliderRow("ui_round", "Corner roundness", 0, 150, 100, "%", step=5))
        ap.add(ToggleRow("ui_glow", "Accent glow", True))
        acc = Card("Account")
        acc.add(AccountHeader())
        acc.add(InfoRows([("User", USER_NAME, "text"), ("License", "Lifetime", "green"),
                          ("Expires", "Never", "text"), ("Version", f"{VERSION} · build {BUILD}", "text")]))
        ab = Card("About")
        ab.add(Note("Escape from Tarkov Cheat is a visual control panel. This build is an offline demo: it does not connect to games, read game memory or send any data."))
        r = QHBoxLayout()
        r.setContentsMargins(0, 6, 0, 0)
        b_reset = Button("Reset all settings", "danger", "trash")
        b_folder = Button("Open data folder", "ghost", "folder")
        r.addWidget(b_reset)
        r.addWidget(b_folder)
        r.addStretch(1)
        ab.add_layout(r)
        b_reset.clicked.connect(self.reset)
        b_folder.clicked.connect(self.open_folder)
        self.stack.addWidget(two_columns([ui, ab], [ap, acc]))

    def reset(self):
        box = QMessageBox(self.window())
        box.setWindowTitle(tr("Reset all settings"))
        box.setText(tr("Restore every setting to its default value?"))
        yes = box.addButton(tr("Reset"), QMessageBox.DestructiveRole)
        box.addButton(tr("Cancel"), QMessageBox.RejectRole)
        box.exec()
        if box.clickedButton() is yes:
            S.reset()
            toast("Settings reset", "ok")

    def open_folder(self):
        try:
            DATA_DIR.mkdir(parents=True, exist_ok=True)
            if sys.platform.startswith("win"):
                os.startfile(str(DATA_DIR))  # noqa
            else:
                from PySide6.QtGui import QDesktopServices
                from PySide6.QtCore import QUrl
                QDesktopServices.openUrl(QUrl.fromLocalFile(str(DATA_DIR)))
        except Exception:
            toast("Could not open folder", "err")


# ─────────────────────────────────────────────────────────── sidebar ──
NAV = [("aim", "AIMBOT"), ("eye", "VISUALS"), ("box", "LOOT"), ("globe", "WORLD"), ("radar", "RADAR"),
       ("map", "MAP"), ("hud", "HUD"), ("misc", "MISC"), ("folder", "CONFIGS"), ("settings", "SETTINGS")]
ITEM_H = 36
ITEM_GAP = 4


class NavList(QWidget):
    changed = Signal(int)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.index = 0
        self._pos = 0.0
        self._hover = -1
        self.setMouseTracking(True)
        self.setCursor(Qt.PointingHandCursor)
        self.setFixedHeight(len(NAV) * (ITEM_H + ITEM_GAP))
        self.setFont(ui_font(8.6, QFont.Bold, 1.1))
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(260)
        self._anim.setEasingCurve(QEasingCurve.OutCubic)
        self._anim.valueChanged.connect(self._set)
        self._ripple = None
        self._rt = QTimer(self)
        self._rt.timeout.connect(self._rtick)
        on_lang(self.update)

    def _rtick(self):
        if self._ripple and time.perf_counter() - self._ripple[1] > 0.55:
            self._ripple = None
            self._rt.stop()
        self.update()

    def _set(self, v):
        self._pos = float(v)
        self.update()

    def set_index(self, i, emit=True):
        if i == self.index:
            return
        self.index = i
        self._anim.stop()
        if S.get("ui_anim", True):
            self._anim.setStartValue(self._pos)
            self._anim.setEndValue(float(i))
            self._anim.start()
        else:
            self._set(float(i))
        if emit:
            self.changed.emit(i)

    def _row(self, y):
        i = int(y // (ITEM_H + ITEM_GAP))
        return i if 0 <= i < len(NAV) else -1

    def mouseMoveEvent(self, e):
        h = self._row(e.position().y())
        if h != self._hover:
            self._hover = h
            self.update()

    def leaveEvent(self, e):
        self._hover = -1
        self.update()

    def mousePressEvent(self, e):
        i = self._row(e.position().y())
        if i >= 0:
            self.set_index(i)
            self._ripple = [e.position(), time.perf_counter()]
            self._rt.start(16)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        w = self.width()
        hy = self._pos * (ITEM_H + ITEM_GAP)
        hl = QRectF(0, hy, w, ITEM_H)
        glow = QRadialGradient(QPointF(hl.left() + 20, hl.center().y()), w * 0.8)
        glow.setColorAt(0, qc("accent", 60))
        glow.setColorAt(1, qc("accent", 0))
        p.setPen(Qt.NoPen)
        if S.get("ui_glow", True):
            p.setBrush(glow)
            p.drawRoundedRect(hl.adjusted(-4, -4, 4, 4), rad(12), rad(12))
        g = QLinearGradient(hl.topLeft(), hl.bottomRight())
        g.setColorAt(0, qc("accent2"))
        g.setColorAt(1, qc("accent"))
        p.setBrush(g)
        p.drawRoundedRect(hl, rad(10), rad(10))
        p.setPen(QPen(QColor(255, 255, 255, 50), 1))
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(hl.adjusted(0.5, 0.5, -0.5, -0.5), rad(10), rad(10))
        if self._ripple:
            age = (time.perf_counter() - self._ripple[1]) / 0.55
            p.save()
            clip = QPainterPath()
            clip.addRoundedRect(hl, rad(10), rad(10))
            p.setClipPath(clip)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(255, 255, 255, int(80 * max(0.0, 1 - age))))
            p.drawEllipse(QPointF(self._ripple[0].x(), hl.center().y()), w * age, w * age)
            p.restore()
        p.setFont(self.font())
        for i, (icon, label) in enumerate(NAV):
            y = i * (ITEM_H + ITEM_GAP)
            r = QRectF(0, y, w, ITEM_H)
            near = max(0.0, 1.0 - abs(self._pos - i))
            if i == self._hover and i != self.index:
                p.setPen(Qt.NoPen)
                p.setBrush(qc("white", 8))
                p.drawRoundedRect(r, rad(10), rad(10))
            ib = QRectF(r.left() + 6, r.top() + 5, 26, 26)
            p.setPen(Qt.NoPen)
            p.setBrush(mix(qc("field"), QColor(255, 255, 255, 50), near))
            p.drawRoundedRect(ib, rad(8), rad(8))
            col = mix(qc("sub") if i == self._hover else qc("muted"), qc("white"), near)
            draw_icon(p, icon, ib.adjusted(5, 5, -5, -5), col, 1.5)
            p.setPen(mix(qc("sub") if i == self._hover else QColor("#8C97AA"), qc("white"), near))
            p.drawText(r.adjusted(42, 0, -4, 0), Qt.AlignVCenter | Qt.AlignLeft,
                       p.fontMetrics().elidedText(tr(label), Qt.ElideRight, int(w - 48)))


class Brand(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(52)
        self.t = 0.0
        tm = QTimer(self)
        tm.timeout.connect(self._tick)
        tm.start(50)

    def _tick(self):
        self.t += 0.05
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        draw_emblem(p, QRectF(8, 10, 30, 30), self.t)
        p.setFont(ui_font(14.5, QFont.Black, 1.6))
        p.setPen(qc("white"))
        p.drawText(QRectF(48, 8, 160, 22), Qt.AlignVCenter | Qt.AlignLeft, "TARKOV")
        p.setFont(ui_font(6.8, QFont.Bold, 1.3))
        p.setPen(qc("accent2"))
        p.drawText(QRectF(49, 29, 160, 14), Qt.AlignVCenter | Qt.AlignLeft, f"ESCAPE · CHEAT · v{VERSION}")


class UserChip(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(42)
        on_lang(self.update)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        p.setPen(QPen(qc("line"), 1))
        p.setBrush(qc("card"))
        p.drawRoundedRect(r, rad(10), rad(10))
        av = QRectF(r.left() + 7, r.top() + 7, 28, 28)
        g = QLinearGradient(av.topLeft(), av.bottomRight())
        g.setColorAt(0, qc("accent2"))
        g.setColorAt(1, qc("accent_dim"))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(av, 8, 8)
        draw_icon(p, "user", av.adjusted(6, 6, -6, -6), qc("white"), 1.6)
        p.setBrush(qc("green"))
        p.setPen(QPen(qc("card"), 2))
        p.drawEllipse(QPointF(av.right() - 1, av.bottom() - 1), 4, 4)
        p.setFont(ui_font(9, QFont.Bold))
        p.setPen(qc("white"))
        p.drawText(QRectF(av.right() + 9, r.top() + 5, 120, 17), Qt.AlignVCenter | Qt.AlignLeft, USER_NAME)
        p.setFont(ui_font(7.2, QFont.DemiBold))
        p.setPen(qc("green"))
        p.drawText(QRectF(av.right() + 9, r.top() + 21, 120, 15), Qt.AlignVCenter | Qt.AlignLeft, tr("Lifetime · Online"))


class Sidebar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedWidth(196)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(0)
        lay.addWidget(Brand())
        lay.addSpacing(10)
        self.nav = NavList()
        lay.addWidget(self.nav)
        lay.addStretch(1)
        lay.addWidget(UserChip())
        lay.addSpacing(8)
        self.lang = Segmented(["EN", "RU"], 0 if S.get("lang", "EN") == "EN" else 1, height=30, compact=True, width=176)
        self.lang.changed.connect(lambda i: S.set("lang", ["EN", "RU"][i]))
        watch("lang", lambda: self.lang.setIndex(0 if S.get("lang") == "EN" else 1))
        lay.addWidget(self.lang)

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, qc("card2"))
        g.setColorAt(1, qc("side"))
        p.setPen(QPen(qc("line"), 1))
        p.setBrush(g)
        p.drawRoundedRect(r, rad(14), rad(14))


# ───────────────────────────────────────────────────────────── window ──
def build_qss() -> str:
    return f"""
    QWidget {{ color: {C['text']}; background: transparent; }}
    QToolTip {{ background: {C['card2']}; color: {C['text']}; border: 1px solid {C['line2']};
                padding: 5px 8px; border-radius: 6px; }}
    QScrollArea {{ background: transparent; border: none; }}
    QScrollArea > QWidget > QWidget {{ background: transparent; }}
    QScrollBar:vertical {{ background: transparent; width: 5px; margin: 4px 0 4px 0; }}
    QScrollBar::handle:vertical {{ background: {C['line2']}; border-radius: 2px; min-height: 30px; }}
    QScrollBar::handle:vertical:hover {{ background: {C['accent']}; }}
    QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical {{ height: 0; }}
    QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical {{ background: transparent; }}
    QScrollBar:horizontal {{ height: 0; }}
    QMenu {{ background: {C['card2']}; border: 1px solid {C['line2']}; border-radius: 8px; padding: 5px; }}
    QMenu::item {{ padding: 6px 18px 6px 10px; border-radius: 5px; color: {C['text']}; }}
    QMenu::item:selected {{ background: {C['accent_dim']}; color: white; }}
    QDialog, QMessageBox, QInputDialog, QColorDialog {{ background: {C['card']}; }}
    QLineEdit, QSpinBox {{ background: {C['field']}; border: 1px solid {C['line2']}; border-radius: 6px;
                padding: 5px 8px; color: {C['text']}; selection-background-color: {C['accent']}; }}
    QLineEdit:focus {{ border-color: {C['accent']}; }}
    QPushButton {{ background: {C['field']}; border: 1px solid {C['line2']}; border-radius: 7px;
                   padding: 6px 14px; color: {C['text']}; }}
    QPushButton:hover {{ border-color: {C['accent']}; }}
    QLabel {{ background: transparent; }}
    """


class Shell(QWidget):
    """Rounded window body; empty areas drag the window."""

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        R = rad(18)
        p.setPen(QPen(qc("line2"), 1))
        p.setBrush(qc("bg"))
        p.drawRoundedRect(r, R, R)
        clip = QPainterPath()
        clip.addRoundedRect(r, R, R)
        p.setClipPath(clip)
        pat = S.get("ui_bg", "Clean")
        if pat == "Grid":
            p.setPen(QPen(qc("white", 9), 1))
            x = r.left()
            while x < r.right():
                p.drawLine(QPointF(x, r.top()), QPointF(x, r.bottom()))
                x += 22
            y = r.top()
            while y < r.bottom():
                p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
                y += 22
        elif pat == "Dots":
            p.setPen(Qt.NoPen)
            p.setBrush(qc("white", 16))
            y = r.top() + 8
            while y < r.bottom():
                x = r.left() + 8
                while x < r.right():
                    p.drawEllipse(QPointF(x, y), 0.9, 0.9)
                    x += 14
                y += 14
        elif pat == "Carbon":
            p.setPen(QPen(qc("white", 7), 1))
            y = r.top()
            while y < r.bottom():
                x = r.left() + (int(y) % 6)
                while x < r.right():
                    p.drawLine(QPointF(x, y), QPointF(x + 3, y + 3))
                    x += 6
                y += 3
        g = QRadialGradient(QPointF(r.right() - 80, r.top()), 420)
        g.setColorAt(0, qc("accent", 22 if S.get("ui_glow", True) else 8))
        g.setColorAt(1, qc("accent", 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, R, R)

    def mousePressEvent(self, e):
        if e.button() == Qt.LeftButton:
            h = self.window().windowHandle()
            if h is not None:
                h.startSystemMove()


class MainWindow(QWidget):
    def __init__(self):
        super().__init__()
        self.setWindowTitle(APP_TITLE)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.resize(WIN_W + 24, WIN_H + 24)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 12, 12, 12)
        self.shell = Shell()
        sh = QGraphicsDropShadowEffect(self.shell)
        sh.setBlurRadius(28)
        sh.setOffset(0, 6)
        sh.setColor(QColor(0, 0, 0, 160))
        self.shell.setGraphicsEffect(sh)
        outer.addWidget(self.shell)

        root = QHBoxLayout(self.shell)
        root.setContentsMargins(10, 10, 10, 10)
        root.setSpacing(14)
        self.sidebar = Sidebar()
        root.addWidget(self.sidebar)

        content = QVBoxLayout()
        content.setContentsMargins(0, 4, 2, 0)
        content.setSpacing(10)
        head = QHBoxLayout()
        head.setSpacing(10)
        self.title = QLabel()
        self.title.setFont(ui_font(19, QFont.Bold))
        self.title.setStyleSheet(f"color:{C['white']};")
        head.addWidget(self.title)
        head.addStretch(1)
        self.seg_holder = QHBoxLayout()
        self.seg_holder.setSpacing(0)
        head.addLayout(self.seg_holder)
        head.addSpacing(6)
        self.b_min = IconButton("min", 28, 13, "Minimize")
        self.b_close = IconButton("close", 28, 13, "Close", danger=True)
        self.b_min.clicked.connect(self.showMinimized)
        self.b_close.clicked.connect(self.close)
        head.addWidget(self.b_min)
        head.addWidget(self.b_close)
        content.addLayout(head)

        self.pages = [AimPage(), VisualsPage(), LootPage(), WorldPage(), RadarPage(), MapPage(), HudPage(), MiscPage(),
                      ConfigsPage(), SettingsPage()]
        self.stack = QStackedWidget()
        for pg in self.pages:
            self.stack.addWidget(pg)
            if pg.seg:
                pg.seg.hide()
                self.seg_holder.addWidget(pg.seg)
        content.addWidget(self.stack, 1)
        root.addLayout(content, 1)

        self.toast = Toast(self.shell)
        self.sidebar.nav.changed.connect(self.go)
        start = S.ensure("last_page", 0)
        start = start if isinstance(start, int) and 0 <= start < len(self.pages) else 0
        self.sidebar.nav.index = start
        self.sidebar.nav._pos = float(start)
        self.go(start, animate=False)
        on_lang(self._retitle)

        S.ensure("on_top", False)
        S.ensure("win_opacity", 100)
        watch("theme", self._theme)
        watch(["ui_toggle", "ui_round", "ui_glow", "ui_bg", "ui_btn"],
              lambda: [w.update() for w in QApplication.instance().allWidgets()])
        watch("lang", lambda: I18N.set_lang(S.get("lang")))
        watch("on_top", self._on_top)
        watch("win_opacity", lambda: self.setWindowOpacity(S.get("win_opacity", 100) / 100.0))
        if S.get("on_top", False):
            self.setWindowFlag(Qt.WindowStaysOnTopHint, True)

    def _retitle(self):
        self.title.setText(tr(self.pages[self.stack.currentIndex()].title_key))

    def go(self, i, animate=True):
        self.stack.setCurrentIndex(i)
        for j, pg in enumerate(self.pages):
            if pg.seg:
                pg.seg.setVisible(j == i)
        S.set("last_page", i)
        self._retitle()
        if animate:
            fade_in(self.stack.currentWidget(), 230, 12)
            fade_in(self.title, 230, 0)

    def _theme(self):
        apply_theme_colors(S.get("theme", "Tarkov"))
        QApplication.instance().setStyleSheet(build_qss())
        for w in QApplication.instance().allWidgets():
            w.update()
        toast("Theme applied", "ok", f": {tr(S.get('theme'))}")

    def _on_top(self):
        pos = self.pos()
        self.setWindowFlag(Qt.WindowStaysOnTopHint, bool(S.get("on_top")))
        self.move(pos)
        self.show()

    def closeEvent(self, e):
        S.save()
        super().closeEvent(e)


class Splash(QWidget):
    done = Signal()
    STEPS = ["Authorizing operator…", "Checking license…", "Loading modules…", "Preparing interface…", "Ready"]

    def __init__(self):
        super().__init__()
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Window | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(400, 250)
        self.t = 0.0
        self.prog = 0.0
        tm = QTimer(self)
        tm.timeout.connect(self._tick)
        tm.start(16)
        self._tm = tm

    def _tick(self):
        if not hasattr(self, "_t0"):
            self._t0 = time.perf_counter()
        self.t = time.perf_counter() - self._t0
        x = min(1.0, self.t / 1.8)
        self.prog = x + 0.04 * math.sin(x * math.pi * 3) * (1 - x)
        self.prog = max(0.0, min(1.0, self.prog))
        self.update()
        if self.t > 2.05:
            self._tm.stop()
            self.done.emit()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(10, 10, -10, -10)
        p.setPen(QPen(qc("line2"), 1))
        p.setBrush(qc("bg"))
        p.drawRoundedRect(r, 18, 18)
        g = QRadialGradient(QPointF(r.center().x(), r.top()), 300)
        g.setColorAt(0, qc("accent", 50))
        g.setColorAt(1, qc("accent", 0))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, 18, 18)
        draw_emblem(p, QRectF(r.center().x() - 24, r.top() + 30, 48, 48), self.t)
        p.setFont(ui_font(20, QFont.Black, 3))
        p.setPen(qc("white"))
        p.drawText(QRectF(r.left(), r.top() + 88, r.width(), 32), Qt.AlignCenter, "TARKOV")
        p.setFont(ui_font(7.5, QFont.Bold, 3))
        p.setPen(qc("accent2"))
        p.drawText(QRectF(r.left(), r.top() + 118, r.width(), 16), Qt.AlignCenter, f"ESCAPE FROM TARKOV  ·  CHEAT v{VERSION}")
        bar = QRectF(r.left() + 50, r.bottom() - 52, r.width() - 100, 5)
        p.setBrush(qc("track"))
        p.drawRoundedRect(bar, 2.5, 2.5)
        fg = QLinearGradient(bar.topLeft(), bar.topRight())
        fg.setColorAt(0, qc("accent"))
        fg.setColorAt(1, qc("accent2"))
        p.setBrush(fg)
        p.drawRoundedRect(QRectF(bar.left(), bar.top(), bar.width() * self.prog, bar.height()), 2.5, 2.5)
        step = self.STEPS[min(len(self.STEPS) - 1, int(self.prog * (len(self.STEPS) - 1) + 0.0001))]
        p.setFont(ui_font(8, QFont.DemiBold))
        p.setPen(qc("sub"))
        p.drawText(QRectF(bar.left(), bar.bottom() + 8, bar.width() * 0.75, 18), Qt.AlignLeft | Qt.AlignVCenter, tr(step))
        p.setFont(mono_font(8))
        p.setPen(qc("accent2"))
        p.drawText(QRectF(bar.left(), bar.bottom() + 8, bar.width(), 18), Qt.AlignRight | Qt.AlignVCenter, f"{int(self.prog * 100)}%")


def make_app_icon() -> QIcon:
    icon = QIcon()
    for size in (16, 24, 32, 48, 64, 128, 256):
        pm = QPixmap(size, size)
        pm.fill(Qt.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        p.setBrush(qc("bg"))
        p.drawRoundedRect(QRectF(0, 0, size, size), size * 0.22, size * 0.22)
        m = size * 0.2
        draw_emblem(p, QRectF(m, m, size - 2 * m, size - 2 * m), 0.0)
        p.end()
        icon.addPixmap(pm)
    return icon


def write_crash_log(exc_text: str):
    try:
        DATA_DIR.mkdir(parents=True, exist_ok=True)
        (DATA_DIR / "startup_error.log").write_text(exc_text, encoding="utf-8")
    except Exception:
        pass


def main():
    global S
    try:
        QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    except Exception:
        pass
    app = QApplication(sys.argv)
    app.setApplicationName(APP_TITLE)
    app.setFont(ui_font(9.5))
    S = Store()
    globals()["S"] = S
    S.ensure("map_theme", "Tarkov")
    S.ensure("aim_fov_c", "#8CFF7E")
    apply_theme_colors(S.ensure("theme", "Tarkov"))
    S.ensure("ui_anim", True)
    I18N.set_lang(S.ensure("lang", "EN"))
    app.setStyleSheet(build_qss())
    app.setWindowIcon(make_app_icon())
    win = MainWindow()
    app.setProperty("main_window", win)
    win.setWindowOpacity(0.0)
    screen = app.primaryScreen().availableGeometry()
    win.move(screen.center() - win.rect().center())

    def reveal():
        win.show()
        a = QPropertyAnimation(win, b"windowOpacity", win)
        a.setDuration(320)
        a.setStartValue(0.0)
        a.setEndValue(S.get("win_opacity", 100) / 100.0)
        a.setEasingCurve(QEasingCurve.OutCubic)
        a.start(QPropertyAnimation.DeleteWhenStopped)
        win.toast.show_msg(tr("Welcome back,") + f" {USER_NAME}", "ok")

    if "--no-splash" in sys.argv:
        reveal()
    else:
        sp = Splash()
        sp.move(screen.center() - sp.rect().center())
        sp.show()

        def finish():
            sp.close()
            reveal()
        sp.done.connect(finish)
    code = app.exec()
    S.save()
    return code


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        txt = traceback.format_exc()
        write_crash_log(txt)
        print(txt, flush=True)
        try:
            app = QApplication.instance() or QApplication(sys.argv)
            QMessageBox.critical(None, APP_TITLE, "The program could not start / Программа не запустилась:\n\n" + txt[-1500:])
        except Exception:
            pass
        sys.exit(1)
