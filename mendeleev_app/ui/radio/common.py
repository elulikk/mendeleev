"""Piezas compartidas de la ventana de radiactividad: colores, trébol, ejes y sonido."""
from __future__ import annotations

import math
import os
import random
import struct
import tempfile
import wave

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen

from ...core import decay as dk
from .. import theme as th

# Radiaciones: α coral, β azul, γ violeta. Nada de amarillo (regla del proyecto).
RAD_COLORS = {"alpha": "#e5484d", "beta": "#2f80ed", "gamma": "#9b5de5"}
RAD_GLYPH = {"alpha": "α", "beta": "β", "gamma": "γ"}
RAD_NAME = {"alpha": "Alfa (α)", "beta": "Beta (β)", "gamma": "Gamma (γ)"}
TREFOIL = "#b4530f"     # trébol de radiación: ámbar oscuro (no amarillo)

# Colores de los miembros de una cadena (el padre primero). Sin amarillos.
SERIES = ("#8b5cf6", "#2f80ed", "#0e9f9a", "#3fa34d", "#e8742a", "#d14b8f", "#a0522d", "#5b6ee1",
          "#c2410c", "#0e7490", "#7c3aed", "#be123c", "#15803d", "#b45309", "#4f46e5", "#db2777")
STABLE = "#6b7a8f"


def member_color(i: int, nuc: dk.Nuclide) -> QColor:
    if not nuc.radioactive:
        return QColor(STABLE)
    return QColor(SERIES[i % len(SERIES)])


def rad_color(kind: str) -> QColor:
    return QColor(RAD_COLORS.get(kind, "#888888"))


def ui_font(pt: float, bold: bool = False) -> QFont:
    f = QFont()
    f.setPointSizeF(pt * th.text_scale())
    f.setBold(bold)
    return f


def draw_trefoil(p: QPainter, c: QPointF, r: float, color: QColor | None = None) -> None:
    """Trébol de radiación (tres aspas y un centro)."""
    col = color or QColor(TREFOIL)
    p.save()
    p.setPen(Qt.NoPen)
    p.setBrush(col)
    p.drawEllipse(c, r * 0.18, r * 0.18)
    rect = QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r)
    inner = QRectF(c.x() - r * 0.3, c.y() - r * 0.3, r * 0.6, r * 0.6)
    for k in range(3):
        start = 90 + k * 120 - 30
        path = QPainterPath()
        path.arcMoveTo(rect, start)
        path.arcTo(rect, start, 60)
        path.arcTo(inner, start + 60, -60)
        path.closeSubpath()
        p.drawPath(path)
    p.restore()


def nice_ticks_log(lo: float, hi: float) -> list[float]:
    """Marcas en potencias de 10 (salteando para que no se amontonen)."""
    a, b = math.floor(math.log10(lo)), math.ceil(math.log10(hi))
    step = max(1, (b - a) // 8)
    return [10.0 ** e for e in range(a, b + 1, step) if lo <= 10.0 ** e <= hi]


def human_ticks(lo: float, hi: float) -> list[tuple[float, str]]:
    """Marcas de tiempo «humanas» (1 s, 1 min, 1 h, 1 día, 1 año, 1.000 años…) dentro de [lo, hi]."""
    Y = dk.YEAR
    cands = [(1e-9, "1 ns"), (1e-6, "1 µs"), (1e-3, "1 ms"), (1, "1 s"), (60, "1 min"), (3600, "1 h"),
             (86400, "1 día"), (Y, "1 año"), (1e3 * Y, "mil años"), (1e6 * Y, "1 millón"),
             (1e9 * Y, "mil millones"), (1e12 * Y, "1 billón de años")]
    out = [(v, s) for v, s in cands if lo <= v <= hi]
    if len(out) < 3:
        out = [(v, dk.format_duration(v)) for v in nice_ticks_log(lo, hi)]
    return out


# ---------------------------------------------------------------- sonido
_click_path: str | None = None


def _click_file() -> str:
    """Un clic de Geiger corto (WAV generado una vez en la carpeta temporal)."""
    global _click_path
    if _click_path and os.path.exists(_click_path):
        return _click_path
    rate = 22050
    n = int(rate * 0.012)
    rnd = random.Random(7)
    frames = bytearray()
    for i in range(n):
        env = math.exp(-i / (rate * 0.0018))
        v = int(26000 * env * (rnd.random() * 2 - 1))
        frames += struct.pack("<h", v)
    path = os.path.join(tempfile.gettempdir(), "mendeleev_geiger.wav")
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(frames))
    _click_path = path
    return path


def play_click() -> None:
    """Clic sonoro (solo Windows, con `winsound`; en otro sistema no hace nada)."""
    try:
        import winsound

        winsound.PlaySound(_click_file(), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except Exception:   # sin audio: el contador sigue siendo visual
        pass


def panel_qss(t: th.Theme) -> str:
    display = f"font-family: '{t.display_family}';" if t.display_family else "font-weight: 700;"
    return f"""
QDialog#RadioWindow {{ background: {t.window}; }}
QLabel#RadioTitle {{ font-size: 24pt; color: {t.text}; {display} }}
QFrame#RadioPanel {{ background: {t.surface}; border: 1px solid {t.border}; border-radius: 12px; }}
QLabel#RadioCaption {{ color: {t.accent}; font-weight: 700; font-size: 9pt; letter-spacing: 1.5px; }}
QLabel#RadioBig {{ font-size: 15pt; font-weight: 700; color: {t.text}; }}
QLabel#RadioValue {{ font-size: 10.5pt; font-weight: 600; color: {t.text}; }}
QLabel#RadioIso {{ font-size: 17pt; font-weight: 700; color: {t.text}; }}
QTabWidget#RadioTabs::pane {{ border: 1px solid {t.border}; border-radius: 10px; background: {t.surface};
    top: -1px; }}
QTabWidget#RadioTabs > QTabBar::tab {{ background: {t.surface_alt}; color: {t.text_muted}; padding: 7px 18px;
    margin-right: 3px; border: 1px solid {t.border}; border-bottom: none; border-top-left-radius: 8px;
    border-top-right-radius: 8px; font-size: 10.5pt; font-weight: 600; }}
QTabWidget#RadioTabs > QTabBar::tab:hover {{ color: {t.text}; }}
QTabWidget#RadioTabs > QTabBar::tab:selected {{ background: {t.surface}; color: {t.accent};
    border-bottom: 2px solid {t.accent}; }}
QTextBrowser#RadioText {{ background: transparent; border: none; }}
QToolButton#RadioStep {{ padding: 0; min-width: 22px; max-width: 22px; min-height: 22px; font-weight: 700; }}
QDoubleSpinBox {{ min-width: 80px; padding: 3px 8px; }}
"""


def plain_spin(spin):
    """Caja numérica sin flechas (con estilo salen como cajas vacías): se usa con rueda y teclado."""
    from PySide6.QtWidgets import QAbstractSpinBox

    spin.setButtonSymbols(QAbstractSpinBox.NoButtons)
    tip = spin.toolTip()
    spin.setToolTip(f"{tip} · rueda del mouse o flechas para cambiar" if tip else
                    "Rueda del mouse o flechas para cambiar")
    return spin
