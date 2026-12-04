"""Temas de la interfaz: colores, gradiente de mapas de calor y QSS global.

Regla del proyecto: nada de amarillo (ni azul + amarillo). Los colores de las
categorías vienen de `core/palette.py`; acá solo se ajustan al fondo del tema.
"""
from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QColor

from ..core.palette import CATEGORY_COLORS


@dataclass(frozen=True, slots=True)
class Theme:
    name: str
    dark: bool
    window: str        # fondo general (zona más profunda)
    surface: str       # paneles (tarjeta, barra)
    surface_alt: str   # campos, filas alternas
    titlebar: str
    border: str
    text: str
    text_muted: str
    text_faint: str
    accent: str
    accent_text: str
    cell_mix: float    # cuánto del color de categoría entra en la casilla (0-1)
    cell_base: str     # color con que se mezcla la categoría
    cell_text: str
    missing: str       # casilla sin dato en mapa de calor
    danger: str


DARK = Theme(
    name="oscuro", dark=True,
    window="#0d0f14", surface="#161a22", surface_alt="#1e2330", titlebar="#090b0f",
    border="#2a3040", text="#eef1f7", text_muted="#9aa3b5", text_faint="#5f687a",
    accent="#8b7cf6", accent_text="#ffffff",
    cell_mix=0.62, cell_base="#141821", cell_text="#f4f6fb",
    missing="#232834", danger="#e5484d",
)

LIGHT = Theme(
    name="claro", dark=False,
    window="#e9ecf2", surface="#ffffff", surface_alt="#f2f4f8", titlebar="#d9dde6",
    border="#cfd5e0", text="#141821", text_muted="#5a6375", text_faint="#9aa2b2",
    accent="#6d5ce8", accent_text="#ffffff",
    cell_mix=0.42, cell_base="#ffffff", cell_text="#141821",
    missing="#dde1e8", danger="#d13438",
)

THEMES = {"oscuro": DARK, "claro": LIGHT}

# Gradiente del mapa de calor: índigo → violeta → magenta → coral → naranja.
# Sin amarillo a propósito (regla del proyecto).
HEAT_STOPS: tuple[tuple[float, QColor], ...] = (
    (0.00, QColor("#23265e")),
    (0.25, QColor("#5b3a9e")),
    (0.50, QColor("#b2449a")),
    (0.75, QColor("#ec5f5a")),
    (1.00, QColor("#ff9a4d")),
)


# Estados de la materia (modo Temperatura). Sólido gris azulado, líquido azul, gas naranja: sin amarillo.
PHASE_COLORS = {"solid": "#7e8fa3", "liquid": "#2f80ed", "gas": "#e8742a"}


def heat_color(t: float) -> QColor:
    t = 0.0 if t < 0 else 1.0 if t > 1 else t
    for (t0, c0), (t1, c1) in zip(HEAT_STOPS, HEAT_STOPS[1:]):
        if t <= t1:
            f = (t - t0) / (t1 - t0) if t1 > t0 else 0.0
            return mix(c0, c1, f)
    return QColor(HEAT_STOPS[-1][1])


def mix(a: QColor, b: QColor, f: float) -> QColor:
    """Interpola de `a` (f=0) a `b` (f=1)."""
    return QColor(
        round(a.red() + (b.red() - a.red()) * f),
        round(a.green() + (b.green() - a.green()) * f),
        round(a.blue() + (b.blue() - a.blue()) * f),
    )


def luminance(c: QColor) -> float:
    return 0.2126 * c.redF() + 0.7152 * c.greenF() + 0.0722 * c.blueF()


def readable_text(bg: QColor) -> QColor:
    return QColor("#101318") if luminance(bg) > 0.55 else QColor("#f6f7fb")


class ThemeManager(QObject):
    changed = Signal(object)  # Theme

    def __init__(self) -> None:
        super().__init__()
        self._theme = DARK
        self._cat_cache: dict[str, QColor] = {}

    @property
    def theme(self) -> Theme:
        return self._theme

    def set_theme(self, name: str) -> None:
        theme = THEMES.get(name, DARK)
        if theme is self._theme and self._cat_cache:
            return
        self._theme = theme
        self._cat_cache.clear()
        self.changed.emit(theme)

    def category_color(self, key: str | None) -> QColor:
        """Color puro de la categoría (para acentos, chips, cabeceras)."""
        return QColor(CATEGORY_COLORS.get(key or "unknown", CATEGORY_COLORS["unknown"]))

    def cell_color(self, key: str | None) -> QColor:
        """Color de la casilla, ya mezclado con el fondo del tema."""
        k = key or "unknown"
        c = self._cat_cache.get(k)
        if c is None:
            c = mix(QColor(self._theme.cell_base), self.category_color(k), self._theme.cell_mix)
            self._cat_cache[k] = c
        return c

    def phase_color(self, key: str) -> QColor:
        """Color puro del estado ('solid' | 'liquid' | 'gas'); 'unknown' = casilla sin dato."""
        if key in PHASE_COLORS:
            return QColor(PHASE_COLORS[key])
        return QColor(self._theme.missing)

    def phase_cell_color(self, key: str) -> QColor:
        """Color de la casilla para un estado, mezclado con el fondo igual que las categorías."""
        if key not in PHASE_COLORS:
            return QColor(self._theme.missing)
        k = "phase:" + key
        c = self._cat_cache.get(k)
        if c is None:
            c = mix(QColor(self._theme.cell_base), self.phase_color(key), min(0.85, self._theme.cell_mix + 0.12))
            self._cat_cache[k] = c
        return c


_manager: ThemeManager | None = None


def manager() -> ThemeManager:
    global _manager
    if _manager is None:
        _manager = ThemeManager()
    return _manager


def current() -> Theme:
    return manager().theme


_ICON_DIR: str | None = None


def _icons() -> tuple[str, str]:
    """Íconos SVG de los checkboxes (QSS necesita archivos). Se escriben una sola vez."""
    global _ICON_DIR
    if _ICON_DIR is None:
        import tempfile
        from pathlib import Path

        d = Path(tempfile.gettempdir()) / "mendeleev-ui-icons"
        d.mkdir(exist_ok=True)
        files = {
            "check.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M3.5 8.5l3 3 6-7" '
                         'fill="none" stroke="#ffffff" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
            "dash.svg": '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 16 16"><path d="M4 8h8" '
                        'stroke="#ffffff" stroke-width="2" stroke-linecap="round"/></svg>',
        }
        for name, svg in files.items():
            f = d / name
            if not f.exists() or f.read_text(encoding="utf-8") != svg:
                f.write_text(svg, encoding="utf-8")
        _ICON_DIR = d.as_posix()
    return f"{_ICON_DIR}/check.svg", f"{_ICON_DIR}/dash.svg"


def stylesheet(t: Theme) -> str:
    """QSS global. Se recalcula solo al cambiar de tema."""
    check, dash = _icons()
    return f"""
* {{ outline: none; }}
QWidget {{ color: {t.text}; font-size: 10pt; }}
QWidget#Root {{ background: {t.window}; border: 1px solid {t.border}; }}
QWidget#Central, QWidget#TablePane {{ background: {t.window}; }}
QWidget#TitleBar {{ background: {t.titlebar}; }}
QLabel#TitleText {{ color: {t.text_muted}; font-weight: 600; letter-spacing: 0.5px; }}
QToolButton#WinBtn {{ background: transparent; border: none; border-radius: 0; padding: 0; }}
QToolButton#WinBtn:hover {{ background: {t.surface_alt}; }}
QToolButton#WinClose:hover {{ background: {t.danger}; }}

QWidget#ToolBar {{ background: {t.surface}; border-bottom: 1px solid {t.border}; }}
QWidget#TempBar {{ background: transparent; }}
QWidget#Ribbon {{ background: {t.surface}; border-bottom: 1px solid {t.border}; }}
QWidget#RibbonHead {{ background: {t.surface}; }}
QWidget#RibbonBody {{ background: {t.surface_alt}; border-top: 1px solid {t.border}; }}
QWidget#RibbonBody > QWidget {{ background: transparent; }}
QTabBar#RibbonTabs::tab {{ padding: 6px 16px; margin-right: 2px; color: {t.text_muted}; font-weight: 600;
    border: 1px solid transparent; border-bottom: none; border-top-left-radius: 7px; border-top-right-radius: 7px; }}
QTabBar#RibbonTabs::tab:hover {{ color: {t.text}; }}
QTabBar#RibbonTabs::tab:selected {{ color: {t.text}; background: {t.surface_alt}; border-color: {t.border}; }}
QWidget#RibbonGroup {{ background: transparent; border-right: 1px solid {t.border}; }}
QLabel#RibbonCaption {{ color: {t.text_faint}; font-size: 8pt; letter-spacing: 0.5px; }}
QToolButton#RibbonBig, QToolButton#RibbonBigAccent {{ padding: 6px 10px; min-height: 52px; font-size: 9pt; }}
QToolButton#RibbonBigAccent {{ background: {t.accent}; color: {t.accent_text}; border-color: {t.accent}; font-weight: 700; }}
QToolButton#RibbonBigAccent:hover {{ border-color: {t.text}; }}
QPushButton#TempPreset {{ padding: 3px 9px; font-size: 9pt; color: {t.text_muted}; }}
QPushButton#TempPreset:hover {{ color: {t.text}; }}
QSlider::groove:horizontal {{ height: 6px; border-radius: 3px; background: {t.border}; }}
QSlider::sub-page:horizontal {{ border-radius: 3px; background: {t.accent}; }}
QSlider::handle:horizontal {{ width: 18px; height: 18px; margin: -6px 0; border-radius: 9px;
    background: {t.text}; border: 3px solid {t.accent}; }}
QDoubleSpinBox {{ background: {t.surface}; border: 1px solid {t.border}; border-radius: 7px; padding: 3px 8px;
    font-weight: 600; }}
QDoubleSpinBox:focus {{ border-color: {t.accent}; }}
QWidget#CardPanel {{ background: {t.surface}; border-left: 1px solid {t.border}; }}
QWidget#CardBody, QWidget#CompareBody {{ background: {t.surface}; }}
QLabel#Muted {{ color: {t.text_muted}; }}
QLabel#Faint {{ color: {t.text_faint}; }}
QLabel#GroupTitle {{ color: {t.accent}; font-weight: 700; font-size: 9pt;
    letter-spacing: 1px; padding-top: 10px; }}
QLabel#PropLabel {{ color: {t.text_muted}; }}
QLabel#PropValue {{ color: {t.text}; font-weight: 600; }}
QLabel#CompareBest {{ color: {t.accent}; font-weight: 700; }}

QPushButton, QToolButton {{
    background: {t.surface_alt}; border: 1px solid {t.border}; border-radius: 7px;
    padding: 5px 11px; color: {t.text};
}}
QPushButton:hover, QToolButton:hover {{ border-color: {t.accent}; }}
QPushButton:pressed, QToolButton:pressed {{ background: {t.border}; }}
QPushButton:checked, QToolButton:checked {{ background: {t.accent}; color: {t.accent_text}; border-color: {t.accent}; }}
QPushButton#Primary {{ background: {t.accent}; color: {t.accent_text}; border-color: {t.accent}; font-weight: 600; }}
QPushButton#SearchBtn {{ color: {t.text_muted}; text-align: left; padding-left: 12px; min-width: 190px; }}
QPushButton#Segment {{ border-radius: 0; margin: 0; }}
QPushButton#SegLeft {{ border-top-right-radius: 0; border-bottom-right-radius: 0; }}
QPushButton#SegRight {{ border-top-left-radius: 0; border-bottom-left-radius: 0; border-left: none; }}

QComboBox, QLineEdit {{
    background: {t.surface_alt}; border: 1px solid {t.border}; border-radius: 7px;
    padding: 4px 9px; selection-background-color: {t.accent}; selection-color: {t.accent_text};
}}
QComboBox:hover, QLineEdit:focus {{ border-color: {t.accent}; }}
QComboBox::drop-down {{ border: none; width: 20px; }}
QComboBox QAbstractItemView {{
    background: {t.surface}; border: 1px solid {t.border}; selection-background-color: {t.accent};
    selection-color: {t.accent_text}; outline: none; padding: 4px;
}}
QCheckBox {{ spacing: 7px; }}
QCheckBox::indicator, QTreeView::indicator {{
    width: 14px; height: 14px; border: 1px solid {t.text_faint}; border-radius: 4px; background: {t.surface_alt};
}}
QCheckBox::indicator:hover, QTreeView::indicator:hover {{ border-color: {t.accent}; }}
QCheckBox::indicator:checked, QTreeView::indicator:checked {{
    background: {t.accent}; border-color: {t.accent}; image: url({check});
}}
QTreeView::indicator:indeterminate {{ background: {t.accent}; border-color: {t.accent}; image: url({dash}); }}

QTreeWidget, QListWidget {{
    background: {t.surface}; border: 1px solid {t.border}; border-radius: 8px; padding: 4px;
}}
QTreeWidget::item, QListWidget::item {{ padding: 4px 2px; border-radius: 5px; }}
QTreeWidget::item:hover, QListWidget::item:hover {{ background: {t.surface_alt}; }}
QTreeWidget::item:selected, QListWidget::item:selected {{ background: {t.accent}; color: {t.accent_text}; }}

QScrollArea {{ background: transparent; border: none; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t.border}; border-radius: 3px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {t.text_faint}; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: {t.border}; border-radius: 3px; min-width: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ width: 0; height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}

QSplitter::handle {{ background: {t.border}; }}
QToolTip {{ background: {t.surface}; color: {t.text}; border: 1px solid {t.border}; padding: 5px; }}
QMenu {{ background: {t.surface}; border: 1px solid {t.border}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 5px; }}
QMenu::item:selected {{ background: {t.accent}; color: {t.accent_text}; }}

QDialog, QWidget#Popup {{ background: {t.surface}; }}
QFrame#PaletteFrame {{ background: {t.surface}; border: 1px solid {t.accent}; border-radius: 12px; }}
QLineEdit#PaletteInput {{ font-size: 13pt; padding: 9px 12px; border-radius: 9px; }}
QListWidget#PaletteList {{ border: none; }}
QLabel#Toast {{ background: {t.accent}; color: {t.accent_text}; border-radius: 8px; padding: 7px 14px; font-weight: 600; }}
"""
