"""Temas de la interfaz: colores, gradiente de mapas de calor y QSS global.

Regla del proyecto: nada de amarillo (ni azul + amarillo). Los colores de las
categorías vienen de `core/palette.py`; acá solo se ajustan al fondo del tema.
"""
from __future__ import annotations

import re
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
    paper: bool = False        # fondo con textura de pergamino (ver paper_texture)
    font_family: str = ""      # familias para QSS ("" = la fuente de la app)
    display_family: str = ""   # letra caligráfica para títulos (pergamino)


DARK = Theme(
    name="oscuro", dark=True,
    window="#0d0f14", surface="#161a22", surface_alt="#1e2330", titlebar="#090b0f",
    border="#2a3040", text="#eef1f7", text_muted="#9aa3b5", text_faint="#8993a5",
    accent="#8b7cf6", accent_text="#ffffff",
    cell_mix=0.62, cell_base="#141821", cell_text="#f4f6fb",
    missing="#232834", danger="#e5484d",
)

LIGHT = Theme(
    name="claro", dark=False,
    window="#e9ecf2", surface="#ffffff", surface_alt="#f2f4f8", titlebar="#d9dde6",
    border="#cfd5e0", text="#141821", text_muted="#5a6375", text_faint="#6b7280",
    accent="#6d5ce8", accent_text="#ffffff",
    cell_mix=0.42, cell_base="#ffffff", cell_text="#141821",
    missing="#dde1e8", danger="#d13438",
)

# Pergamino de alquimista: papel envejecido, tinta ferrogálica y lacre. Beige apagado,
# nada de amarillo; el acento es rojo lacre y los tonos cálidos van a sepia / ámbar oscuro.
PARCHMENT = Theme(
    name="pergamino", dark=False,
    window="#e3d5b8", surface="#ece0c6", surface_alt="#ddcca9", titlebar="#cdb68c",
    border="#b29a72", text="#2e2117", text_muted="#6b5540", text_faint="#705d45",
    accent="#8c2f23", accent_text="#f6ecd8",
    cell_mix=0.5, cell_base="#efe3c8", cell_text="#2b1f15",
    missing="#d6c7a5", danger="#a8322a",
    paper=True,
    font_family='"Palatino Linotype", "Book Antiqua", "Constantia", serif',
    display_family="Monotype Corsiva",
)

THEMES = {"pergamino": PARCHMENT, "oscuro": DARK, "claro": LIGHT}
THEME_ORDER = ("pergamino", "oscuro", "claro")
THEME_LABELS = {"pergamino": "Pergamino", "oscuro": "Oscuro", "claro": "Claro"}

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
        self._theme = PARCHMENT
        self._cat_cache: dict[str, QColor] = {}

    @property
    def theme(self) -> Theme:
        return self._theme

    def set_theme(self, name: str) -> None:
        theme = THEMES.get(name, PARCHMENT)
        if theme is self._theme and self._cat_cache:
            return
        self._theme = theme
        self._cat_cache.clear()
        self.changed.emit(theme)

    def category_color(self, key: str | None) -> QColor:
        """Color puro de la categoría (para acentos, chips, cabeceras).
        En pergamino se apaga hacia la sepia, como tinta vieja sobre papel."""
        base = QColor(CATEGORY_COLORS.get(key or "unknown", CATEGORY_COLORS["unknown"]))
        if not self._theme.paper:
            return base
        k = "ink:" + (key or "unknown")
        c = self._cat_cache.get(k)
        if c is None:
            c = mix(base, QColor("#6e4f33"), 0.3)
            self._cat_cache[k] = c
        return QColor(c)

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


# ------------------------------------------------------------ tamaño del texto
# Escala única para toda la letra de la interfaz (QSS en pt y fuentes pintadas en px).
# «Grande» es el punto de partida: pensado para leer cómodo en un monitor de 22" a 1080p.
TEXT_SCALES = {"normal": 1.0, "grande": 1.2, "muy_grande": 1.4}
TEXT_SCALE_LABELS = {"normal": "Normal", "grande": "Grande", "muy_grande": "Muy grande"}
TEXT_SCALE_DEFAULT = "grande"
_text_key = TEXT_SCALE_DEFAULT
_FONT_SIZE_RE = re.compile(r"font-size:\s*([\d.]+)(pt|px)")


def text_scale_key() -> str:
    return _text_key


def text_scale() -> float:
    return TEXT_SCALES[_text_key]


def set_text_scale(key: str, notify: bool = True) -> None:
    """Cambia la escala; con notify todo lo que escucha el tema se vuelve a estilar."""
    global _text_key
    key = key if key in TEXT_SCALES else TEXT_SCALE_DEFAULT
    if key == _text_key:
        return
    _text_key = key
    if notify:
        manager().changed.emit(current())


def px(v: float) -> int:
    """Tamaño en píxeles ya escalado (para fuentes y alturas de widgets pintados)."""
    return round(v * text_scale())


def qss(text: str) -> str:
    """Escala todos los `font-size: Npt|px` de un QSS."""
    k = text_scale()
    if k == 1.0:
        return text
    def scaled(m: re.Match) -> str:
        v = float(m.group(1)) * k
        return f"font-size: {round(v)}px" if m.group(2) == "px" else f"font-size: {v:.3g}pt"

    return _FONT_SIZE_RE.sub(scaled, text)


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


_PAPER: dict[str, object] = {}
_ASSETS: dict[str, object] = {}


def asset_path(name: str) -> str:
    """Ruta de una imagen del tema pergamino (también dentro del .exe de PyInstaller)."""
    import sys
    from pathlib import Path

    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parents[2]))
    return (base / "mendeleev_app" / "ui" / "assets" / "pergamino" / name).as_posix()


def asset(name: str):
    """QPixmap de una imagen del tema, cargada una sola vez (nula si falta el archivo)."""
    if name not in _ASSETS:
        from PySide6.QtGui import QPixmap

        pm = QPixmap(asset_path(name))
        if pm.isNull() and name.endswith(".png"):
            pm = _split_asset(name[:-4])
        _ASSETS[name] = pm
    return _ASSETS[name]


def _split_asset(stem: str):
    """Imagen guardada en dos partes livianas: `<stem>.jpg` (color) + `<stem>_alfa.png` (alfa en gris)."""
    from pathlib import Path

    from PySide6.QtGui import QImage, QPixmap

    color, alpha = asset_path(f"{stem}.jpg"), asset_path(f"{stem}_alfa.png")
    if not (Path(color).exists() and Path(alpha).exists()):
        return QPixmap()
    im = QImage(color).convertToFormat(QImage.Format_ARGB32)
    mask = QImage(alpha).convertToFormat(QImage.Format_Grayscale8)
    if im.isNull() or mask.size() != im.size():
        return QPixmap()
    im.setAlphaChannel(mask)
    return QPixmap.fromImage(im)


def paper_texture(base: str = "#e3d5b8", size: int = 256):
    """Textura de pergamino que se repite sin costuras (manchas suaves + grano + fibras).

    Se genera una sola vez por color y se guarda en el temporal (QSS necesita archivo).
    Devuelve (QPixmap, ruta_png).
    """
    key = f"{base}-{size}"
    if key in _PAPER:
        return _PAPER[key]
    import random
    import tempfile
    from pathlib import Path

    from PySide6.QtCore import QPointF, Qt
    from PySide6.QtGui import QImage, QPainter, QPen, QPixmap

    path = Path(tempfile.gettempdir()) / "mendeleev-ui-icons" / f"pergamino-{base.lstrip('#')}-{size}-v3.jpg"
    path.parent.mkdir(exist_ok=True)
    img = QImage()
    detail = QImage(asset_path("textura_detalle.jpg"))   # tile de 1024 sin costura
    if detail.isNull():
        detail = QImage(asset_path("textura_detalle.png"))
    if not (path.exists() and img.load(str(path))) and not detail.isNull():
        # papel de verdad: el color del tema y encima las manchas de la imagen (gris 128 = sin cambio)
        img = QImage(detail.size(), QImage.Format_RGB32)
        img.fill(QColor(base))
        p = QPainter(img)
        p.setCompositionMode(QPainter.CompositionMode_Overlay)
        p.drawImage(0, 0, detail)
        p.end()
        img.save(str(path), quality=92)
    elif not (path.exists() and img.load(str(path))):
        rnd = random.Random(1869)   # el año de la tabla de Mendeléiev: siempre la misma textura
        b = QColor(base)
        # manchas: grilla chica aleatoria, repetida 3×3 y agrandada suave → periódica
        n = 9
        small = QImage(n * 3, n * 3, QImage.Format_RGB32)
        cells = [[rnd.uniform(-1, 1) for _ in range(n)] for _ in range(n)]
        for y in range(n * 3):
            for x in range(n * 3):
                v = cells[y % n][x % n]
                small.setPixelColor(x, y, QColor(128 + round(v * 60), 0, 0))
        big = small.scaled(size * 3, size * 3, Qt.IgnoreAspectRatio, Qt.SmoothTransformation)
        big = big.copy(size, size, size, size)
        img = QImage(size, size, QImage.Format_RGB32)
        br, bg_, bb = b.red(), b.green(), b.blue()
        for y in range(size):
            for x in range(size):
                m = (QColor(big.pixel(x, y)).red() - 128) / 60.0          # -1..1, manchas
                g = rnd.uniform(-1, 1)                                     # grano
                d = m * 9 + g * 4
                # las manchas tiran a sepia (más rojo que azul), nunca a amarillo
                img.setPixelColor(x, y, QColor(max(0, min(255, round(br + d))),
                                               max(0, min(255, round(bg_ + d * 0.95))),
                                               max(0, min(255, round(bb + d * 0.85)))))
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        for _ in range(70):   # fibras del papel, con vuelta para que la textura empalme
            x0, y0 = rnd.uniform(0, size), rnd.uniform(0, size)
            ln, ang = rnd.uniform(6, 22), rnd.uniform(0, 3.1416)
            import math
            dx, dy = math.cos(ang) * ln, math.sin(ang) * ln
            col = QColor(90, 62, 36, rnd.randint(10, 26)) if rnd.random() < 0.7 else QColor(255, 250, 238, 30)
            p.setPen(QPen(col, rnd.uniform(0.6, 1.2)))
            for ox in (-size, 0, size):
                for oy in (-size, 0, size):
                    p.drawLine(QPointF(x0 + ox, y0 + oy), QPointF(x0 + dx + ox, y0 + dy + oy))
        p.end()
        img.save(str(path))
    pm = QPixmap.fromImage(img)
    _PAPER[key] = (pm, path.as_posix())
    return _PAPER[key]


def stylesheet(t: Theme) -> str:
    """QSS global, ya escalado al tamaño de texto elegido. Se recalcula al cambiar de tema o de escala."""
    return qss(_stylesheet(t))


def _stylesheet(t: Theme) -> str:
    check, dash = _icons()
    if t.paper:
        _pm, tex = paper_texture(t.window)
        _pm2, tex2 = paper_texture(t.surface)
        paper_bg = f"background-color: {t.window}; background-image: url({tex});"
        paper_surface = f"background-color: {t.surface}; background-image: url({tex2});"
    else:
        paper_bg = f"background: {t.window};"
        paper_surface = f"background: {t.surface};"
    font = f"font-family: {t.font_family};" if t.font_family else ""
    paper_btn = ""
    if t.paper and not asset("boton.png").isNull():
        # botones grandes de la cinta: un trozo de papel con bordes rasgados (estirado en 9 partes)
        btn = asset_path("boton.png")
        paper_btn = (f"QToolButton#RibbonBig {{ border-image: url({btn}) 22 22 22 22 stretch; border-width: 7px; "
                     f"background: transparent; border-radius: 0; }}\n"
                     f"QToolButton#RibbonBig:hover {{ color: {t.accent}; "
                     f"border-image: url({asset_path('boton_hover.png')}) 22 22 22 22 stretch; }}\n"
                     f"QToolButton#RibbonBig:pressed, QToolButton#RibbonBig:checked {{ color: {t.accent}; "
                     f"border-image: url({asset_path('boton_apretado.png')}) 22 22 22 22 stretch; "
                     f"padding-top: 8px; padding-bottom: 4px; }}\n"
                     # los presets de temperatura: el mismo papel en chico
                     f"QPushButton#TempPreset {{ border-image: url({btn}) 22 22 22 22 stretch; border-width: 4px; "
                     f"background: transparent; border-radius: 0; padding: 1px 6px; color: {t.text}; }}\n"
                     f"QPushButton#TempPreset:hover {{ color: {t.accent}; "
                     f"border-image: url({asset_path('boton_hover.png')}) 22 22 22 22 stretch; }}\n"
                     f"QPushButton#TempPreset:pressed {{ color: {t.accent}; "
                     f"border-image: url({asset_path('boton_apretado.png')}) 22 22 22 22 stretch; }}\n")
    if t.paper and not asset("marco.png").isNull():
        # la búsqueda Ctrl+K va enmarcada con la filigrana a pluma
        paper_btn += (f"QFrame#PaletteFrame {{ border-image: url({asset_path('marco.png')}) 64 64 64 64 stretch; "
                      f"border-width: 24px; border-radius: 0; background: {t.surface}; }}\n")
    paper_btn += (f"QLabel#PaletteTitle {{ color: {t.text_muted}; font-size: 9pt; letter-spacing: 0.5px; }}\n"
                  f"QWidget#PaletteHead {{ background: transparent; }}\n")
    return f"""
* {{ outline: none; }}
QWidget {{ color: {t.text}; font-size: 10pt; {font} }}
QWidget#Root {{ {paper_bg} border: 1px solid {t.border}; }}
QWidget#Central, QWidget#TablePane {{ {paper_bg} }}
QWidget#TitleBar {{ background: {t.titlebar}; }}
QLabel#TitleText {{ color: {t.text_muted}; font-weight: 600; letter-spacing: 0.5px; }}
QToolButton#WinBtn {{ background: transparent; border: none; border-radius: 0; padding: 0; }}
QToolButton#WinBtn:hover {{ background: {t.surface_alt}; }}
QToolButton#WinClose:hover {{ background: {t.danger}; }}

QWidget#ToolBar {{ background: {t.surface}; border-bottom: 1px solid {t.border}; }}
QWidget#TempBar {{ background: transparent; }}
QWidget#Ribbon {{ {paper_surface} border-bottom: 1px solid {t.border}; }}
QWidget#RibbonHead {{ background: transparent; }}
QWidget#RibbonBody {{ background: {t.surface_alt}; border-top: 1px solid {t.border}; border-bottom: 1px solid {t.border}; }}
QToolButton#RibbonPin {{ background: transparent; border: none; color: {t.text_muted}; font-size: 12pt; padding: 0 6px; }}
QToolButton#RibbonPin:hover {{ color: {t.accent}; }}
QWidget#RibbonBody > QWidget {{ background: transparent; }}
QTabBar#RibbonTabs::tab {{ padding: 5px 14px; margin-right: 3px; color: {t.text_muted}; font-weight: 600;
    border: 1px solid transparent; border-bottom: none; border-top-left-radius: 7px; border-top-right-radius: 7px; }}
QTabBar#RibbonTabs::tab:hover {{ color: {t.text}; }}
QTabBar#RibbonTabs::tab:selected {{ color: {t.accent}; background: {t.surface_alt}; border-color: {t.border};
    border-bottom: 2px solid {t.accent}; }}
QWidget#RibbonGroup {{ background: transparent; border-right: 1px solid {t.border}; }}
QLabel#RibbonCaption {{ color: {t.text_faint}; font-size: 9pt; letter-spacing: 0.5px; }}
QToolButton#RibbonBig, QToolButton#RibbonBigAccent {{ padding: 6px 10px; min-height: 52px; font-size: 9.5pt; }}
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
QWidget#CardPanel {{ {paper_surface} border-left: 1px solid {t.border}; }}
QWidget#CardBody, QWidget#CompareBody {{ background: transparent; }}
QLabel#Muted {{ color: {t.text_muted}; }}
QLabel#Faint {{ color: {t.text_faint}; }}
QLabel#GroupTitle {{ color: {t.accent}; font-weight: 700; font-size: 9.5pt;
    letter-spacing: 1px; padding-top: 6px; }}
QLabel#PropLabel {{ color: {t.text_muted}; }}
QLabel#PropValue {{ color: {t.text}; font-weight: 600; }}
QLabel#CompareBest {{ color: {t.accent}; font-weight: 700; }}
QLabel#CompareTitle {{ font-size: 15pt; font-weight: 700; }}
QLabel#SelectorTitle {{ font-size: 11pt; font-weight: 700; }}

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
QTabWidget::pane {{ border: 1px solid {t.border}; border-radius: 8px; background: {t.surface}; top: -1px; }}
QTabBar::tab {{ background: {t.surface_alt}; color: {t.text_muted}; padding: 6px 13px; margin-right: 3px;
    border: 1px solid {t.border}; border-bottom: none; border-top-left-radius: 7px; border-top-right-radius: 7px; }}
QTabBar::tab:hover {{ color: {t.text}; }}
QTabBar::tab:selected {{ background: {t.surface}; color: {t.accent}; border-bottom: 2px solid {t.accent}; }}
QToolTip {{ background: {t.surface}; color: {t.text}; border: 1px solid {t.border}; padding: 5px; }}
QMenu {{ background: {t.surface}; border: 1px solid {t.border}; padding: 4px; }}
QMenu::item {{ padding: 6px 18px; border-radius: 5px; }}
QMenu::item:selected {{ background: {t.accent}; color: {t.accent_text}; }}

QDialog, QWidget#Popup {{ background: {t.surface}; }}
QFrame#PaletteFrame {{ background: {t.surface}; border: 1px solid {t.accent}; border-radius: 12px; }}
QLineEdit#PaletteInput {{ font-size: 13pt; padding: 9px 12px; border-radius: 9px; }}
QListWidget#PaletteList {{ border: none; }}
QLabel#Toast {{ background: {t.accent}; color: {t.accent_text}; border-radius: 8px; padding: 7px 14px; font-weight: 600; }}
""" + paper_btn
