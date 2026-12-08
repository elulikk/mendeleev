"""Modelo del diseño de una tabla exportable (`TableDesign`), paletas y presets.

Todo es serializable a JSON con `to_dict()` / `from_dict()`. `from_dict` es
tolerante: ignora claves desconocidas y completa las que falten con los valores
por defecto, así los diseños viejos siguen abriendo.
"""
from __future__ import annotations

import copy
import json
from dataclasses import asdict, dataclass, field, fields
from pathlib import Path

from ..core.palette import CATEGORY_COLORS
from ..core.schema import CATEGORIES, PROP_BY_KEY, Kind

# --------------------------------------------------------------------------- hoja
PAGE_SIZES_MM: dict[str, tuple[float, float]] = {
    "A4": (210.0, 297.0),
    "A3": (297.0, 420.0),
    "Carta": (215.9, 279.4),
}

COLOR_MODES = {
    "category": "Por categoría",
    "heatmap": "Mapa de calor",
    "block": "Por bloque s/p/d/f",
    "phase": "Por estado a 25 °C",
    "none": "Sin color",
}

FILL_STYLES = {
    "solid": "Relleno sólido",
    "soft": "Relleno suave + borde de color",
    "outline": "Solo contorno de color",
}

LEGEND_POSITIONS = {
    "inset": "En el hueco de la tabla",
    "bottom": "Abajo",
    "right": "A la derecha",
}

# --------------------------------------------------------------------------- paletas
# Regla del proyecto: ninguna paleta lleva amarillo.
CATEGORY_PALETTES: dict[str, dict[str, str]] = {
    "Mendeleev": dict(CATEGORY_COLORS),
    "Pastel": {
        "alkali": "#f4a6a1",
        "alkaline_earth": "#f7c3a1",
        "transition": "#a9c4f5",
        "post_transition": "#a3d9d3",
        "lanthanide": "#e1b5e6",
        "actinide": "#f2b6cf",
        "metalloid": "#cfbdb6",
        "nonmetal": "#b2dcb4",
        "halogen": "#9fe2ec",
        "noble_gas": "#c7b8e6",
        "unknown": "#c3cdd2",
    },
    "Alto contraste": {
        "alkali": "#c62828",
        "alkaline_earth": "#d84315",
        "transition": "#1565c0",
        "post_transition": "#00796b",
        "lanthanide": "#8e24aa",
        "actinide": "#ad1457",
        "metalloid": "#5d4037",
        "nonmetal": "#2e7d32",
        "halogen": "#00838f",
        "noble_gas": "#4527a0",
        "unknown": "#455a64",
    },
    "Monocromo para imprimir": {
        "alkali": "#dfe7f0",
        "alkaline_earth": "#c9d6e4",
        "transition": "#f4f7fa",
        "post_transition": "#b3c5d7",
        "lanthanide": "#e9eef4",
        "actinide": "#d4dfea",
        "metalloid": "#9fb4ca",
        "nonmetal": "#8aa4bf",
        "halogen": "#7593b3",
        "noble_gas": "#5f82a6",
        "unknown": "#ffffff",
    },
    "Escala de grises": {
        "alkali": "#8c8c8c",
        "alkaline_earth": "#a3a3a3",
        "transition": "#d6d6d6",
        "post_transition": "#b8b8b8",
        "lanthanide": "#c7c7c7",
        "actinide": "#adadad",
        "metalloid": "#999999",
        "nonmetal": "#e6e6e6",
        "halogen": "#7a7a7a",
        "noble_gas": "#666666",
        "unknown": "#f2f2f2",
    },
}

HEAT_GRADIENTS: dict[str, list[str]] = {
    "Frío → cálido": ["#3b4cc0", "#f2efec", "#b40426"],
    "Océano": ["#e8f4f8", "#2b8cbe", "#08306b"],
    "Violeta → naranja": ["#5e3c99", "#f7f7f7", "#e66101"],
    "Bosque": ["#f0f7ec", "#74c476", "#00441b"],
    "Magma": ["#1b0c41", "#b5367a", "#fb8761"],
    "Grises": ["#fafafa", "#9e9e9e", "#212121"],
}

BLOCK_COLORS = {"s": "#e8615a", "p": "#4db6ac", "d": "#5b8def", "f": "#c779d0"}
PHASE_COLORS = {"Sólido": "#7e8fa3", "Líquido": "#2f80ed", "Gas": "#e67e22", "Desconocido": "#cfd6dd"}
BLOCK_LABELS = {"s": "Bloque s", "p": "Bloque p", "d": "Bloque d", "f": "Bloque f"}


def numeric_props() -> list[str]:
    return [p.key for p in PROP_BY_KEY.values() if p.kind is Kind.NUM]


# --------------------------------------------------------------------------- modelo
@dataclass
class Slot:
    prop: str = ""          # clave del schema; "" = ranura vacía
    unit: bool = True       # mostrar la unidad
    scale: float = 1.0      # tamaño relativo de letra (1 = normal)
    bold: bool = False
    label: bool = False     # mostrar el nombre corto de la propiedad (solo en las líneas)


MAX_LINES = 60              # tope práctico de líneas por casilla


SLOT_NAMES = {
    "tl": "Arriba a la izquierda",
    "tr": "Arriba a la derecha",
    "center": "Centro (grande)",
    "under": "Debajo del centro",
}


@dataclass
class TableDesign:
    name: str = "Mi tabla"
    # Hoja
    page_size: str = "A4"
    landscape: bool = True
    margin_mm: float = 8.0
    title: str = "Tabla periódica de los elementos"
    subtitle: str = ""
    footer: str = ""
    f_block: str = "below"              # "below" | "inline" (32 columnas)
    show_group_numbers: bool = True
    show_period_numbers: bool = True
    show_placeholders: bool = True
    page_color: str = "#ffffff"
    title_color: str = "#1d232b"
    ornament: bool = False              # marco ornamental a pluma alrededor de la hoja
    # Casilla
    tl: Slot = field(default_factory=lambda: Slot("z", scale=1.0, bold=True))
    tr: Slot = field(default_factory=lambda: Slot("electronegativity"))
    center: Slot = field(default_factory=lambda: Slot("symbol", bold=True))
    under: Slot = field(default_factory=lambda: Slot("name"))
    lines: list[Slot] = field(default_factory=lambda: [Slot("atomic_weight", unit=False)])
    auto_size: bool = False             # las líneas se reparten el alto que queda en la casilla
    fit_text: bool = False              # nunca recorta: achica el texto hasta que entre
    corner_radius: float = 0.08         # fracción del ancho de la casilla
    border_width_mm: float = 0.25
    border_mode: str = "auto"           # "auto" | "color" | "none"
    border_color: str = "#2b333d"
    spacing: float = 0.06               # separación, fracción del ancho
    cell_aspect: float = 1.12           # alto / ancho
    font_family: str = "Segoe UI"
    fill_style: str = "solid"
    # Color
    color_mode: str = "category"
    palette_name: str = "Mendeleev"
    category_colors: dict[str, str] = field(default_factory=lambda: dict(CATEGORY_COLORS))
    heat_prop: str = "electronegativity"
    heat_colors: list[str] = field(default_factory=lambda: list(HEAT_GRADIENTS["Frío → cálido"]))
    heat_three: bool = True
    heat_log: bool = False
    missing_color: str = "#ffffff"
    block_colors: dict[str, str] = field(default_factory=lambda: dict(BLOCK_COLORS))
    phase_colors: dict[str, str] = field(default_factory=lambda: dict(PHASE_COLORS))
    text_auto: bool = True
    text_color: str = "#1d232b"
    # Leyenda
    show_legend: bool = True
    legend_position: str = "inset"
    show_sample: bool = True
    sample_z: int = 26

    # ------------------------------------------------------------------ JSON
    def to_dict(self) -> dict:
        return asdict(self)

    def to_json(self) -> str:
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=2)

    @classmethod
    def from_dict(cls, data: dict) -> "TableDesign":
        d = cls()
        valid = {f.name for f in fields(cls)}
        for key, value in (data or {}).items():
            if key not in valid:
                continue
            if key in SLOT_NAMES:
                value = _slot_from(value)
            elif key == "lines":
                value = [_slot_from(v) for v in (value or [])][:MAX_LINES]
            elif key in ("category_colors", "block_colors", "phase_colors"):
                merged = dict(getattr(d, key))
                merged.update({k: v for k, v in (value or {}).items() if isinstance(v, str)})
                value = merged
            setattr(d, key, value)
        if d.page_size not in PAGE_SIZES_MM:
            d.page_size = "A4"
        if len(d.heat_colors) < 3:
            d.heat_colors = (list(d.heat_colors) + list(HEAT_GRADIENTS["Frío → cálido"]))[:3]
        return d

    @classmethod
    def from_json(cls, text: str) -> "TableDesign":
        return cls.from_dict(json.loads(text))

    def save(self, path: str | Path) -> None:
        Path(path).write_text(self.to_json(), encoding="utf-8")

    @classmethod
    def load(cls, path: str | Path) -> "TableDesign":
        return cls.from_json(Path(path).read_text(encoding="utf-8"))

    def copy(self) -> "TableDesign":
        return copy.deepcopy(self)

    def page_mm(self) -> tuple[float, float]:
        w, h = PAGE_SIZES_MM.get(self.page_size, PAGE_SIZES_MM["A4"])
        return (h, w) if self.landscape else (w, h)


def _slot_from(value) -> Slot:
    if isinstance(value, Slot):
        return value
    s = Slot()
    if isinstance(value, dict):
        s.prop = str(value.get("prop", "") or "")
        if s.prop and s.prop not in PROP_BY_KEY:
            s.prop = ""
        s.unit = bool(value.get("unit", True))
        s.scale = float(value.get("scale", 1.0) or 1.0)
        s.bold = bool(value.get("bold", False))
        s.label = bool(value.get("label", False))
    return s


# --------------------------------------------------------------------------- presets
def _preset_clasica() -> TableDesign:
    d = TableDesign(name="Clásica A4")
    d.subtitle = "Número atómico · electronegatividad · nombre · masa atómica · configuración electrónica"
    d.lines = [Slot("atomic_weight", unit=False), Slot("electron_config", scale=0.95)]
    return d


def _preset_electronegatividad() -> TableDesign:
    d = TableDesign(name="Electronegatividad")
    d.title = "Electronegatividad de Pauling"
    d.subtitle = "Mapa de calor: de menos (azul) a más electronegativo (rojo). Casillas punteadas: sin dato."
    d.tl = Slot("z", bold=True)
    d.tr = Slot("")
    d.center = Slot("symbol", bold=True)
    d.under = Slot("name", scale=0.95)
    d.lines = [Slot("electronegativity", scale=1.35, bold=True)]
    d.color_mode = "heatmap"
    d.heat_prop = "electronegativity"
    d.heat_colors = list(HEAT_GRADIENTS["Frío → cálido"])
    d.corner_radius = 0.12
    return d


def _preset_imprimir() -> TableDesign:
    d = TableDesign(name="Impresión en blanco y negro")
    d.subtitle = "Pensada para impresoras láser: tinta mínima, contornos nítidos."
    d.palette_name = "Escala de grises"
    d.category_colors = dict(CATEGORY_PALETTES["Escala de grises"])
    d.fill_style = "soft"
    d.corner_radius = 0.0
    d.border_width_mm = 0.3
    d.tr = Slot("oxidation_states", scale=0.85)
    d.lines = [Slot("atomic_weight", unit=False), Slot("electron_config", scale=0.95)]
    return d


def _preset_bloques() -> TableDesign:
    d = TableDesign(name="Bloques s/p/d/f · 32 columnas")
    d.page_size = "A3"
    d.f_block = "inline"
    d.title = "Tabla periódica extendida (32 columnas)"
    d.subtitle = "Colores por bloque de la configuración electrónica."
    d.color_mode = "block"
    d.fill_style = "soft"
    d.cell_aspect = 1.6
    d.tr = Slot("")
    d.lines = [Slot("atomic_weight", unit=False), Slot("electron_config", scale=0.9)]
    return d


def _preset_estado() -> TableDesign:
    d = TableDesign(name="Estado y puntos de fusión")
    d.title = "Estado de los elementos a 25 °C"
    d.color_mode = "phase"
    d.fill_style = "soft"
    d.tr = Slot("density", unit=False, scale=0.9)
    d.lines = [Slot("melting_point", scale=0.95), Slot("boiling_point", scale=0.95)]
    return d


def _preset_ficha_completa() -> TableDesign:
    d = TableDesign(name="Ficha completa · A3")
    d.page_size = "A3"
    d.title = "Tabla periódica — ficha completa"
    d.subtitle = "Cada casilla trae los datos esenciales del elemento; pensada para imprimir en A3."
    d.margin_mm = 6.0
    d.spacing = 0.04
    d.cell_aspect = 1.3
    d.corner_radius = 0.05
    d.fill_style = "soft"
    d.tl = Slot("z", scale=0.8, bold=True)
    d.tr = Slot("")
    d.center = Slot("symbol", bold=True, scale=0.5)
    d.under = Slot("name", scale=0.75)
    d.lines = line_preset("Ficha completa")
    d.auto_size = True
    d.fit_text = True
    return d


def _preset_pergamino() -> TableDesign:
    d = TableDesign(name="Pergamino")
    d.subtitle = "Con el marco a pluma del tema pergamino."
    d.margin_mm = 7.0
    d.page_color = "#f4ead5"
    d.title_color = "#4a2f1d"
    d.ornament = True
    d.palette_name = "Pastel"
    d.category_colors = dict(CATEGORY_PALETTES["Pastel"])
    d.fill_style = "soft"
    d.font_family = "Georgia"
    d.lines = [Slot("atomic_weight", unit=False), Slot("electron_config", scale=0.95)]
    return d


# Listas de líneas para rellenar la casilla de un golpe (ver el diálogo de exportación).
LINE_PRESETS: dict[str, list[tuple[str, bool, bool]]] = {   # (propiedad, unidad, etiqueta)
    "Solo lo esencial": [
        ("atomic_weight", False, False), ("electronegativity", False, False),
    ],
    "Básico": [
        ("atomic_weight", False, False), ("electron_config", False, False),
        ("oxidation_states", False, False),
    ],
    "Ficha completa": [
        ("atomic_weight", False, False), ("electron_config", False, False),
        ("oxidation_states", False, True), ("electronegativity", False, True),
        ("atomic_radius", True, True), ("ionization_energy", True, True),
        ("phase", False, True), ("density", True, True), ("melting_point", True, True),
        ("boiling_point", True, True), ("electrical_conductivity", True, True),
        ("magnetic_type", False, True), ("young_modulus", True, True),
        ("crystal_structure", False, True),
        ("discovery_year", False, True), ("abundance_crust", True, True),
    ],
}


def line_preset(name: str) -> list[Slot]:
    return [Slot(k, unit=u, scale=0.9 if lab else 1.0, label=lab)
            for k, u, lab in LINE_PRESETS[name] if k in PROP_BY_KEY]


PRESETS: dict[str, callable] = {
    "Clásica A4": _preset_clasica,
    "Electronegatividad": _preset_electronegatividad,
    "Impresión en blanco y negro": _preset_imprimir,
    "Bloques s/p/d/f · 32 columnas": _preset_bloques,
    "Estado y puntos de fusión": _preset_estado,
    "Ficha completa · A3": _preset_ficha_completa,
    "Pergamino": _preset_pergamino,
}


def preset(name: str) -> TableDesign:
    return PRESETS[name]()


__all__ = [
    "TableDesign", "Slot", "SLOT_NAMES", "MAX_LINES", "LINE_PRESETS", "line_preset", "PAGE_SIZES_MM", "COLOR_MODES", "FILL_STYLES",
    "LEGEND_POSITIONS", "CATEGORY_PALETTES", "HEAT_GRADIENTS", "BLOCK_LABELS", "PRESETS",
    "preset", "numeric_props", "CATEGORIES",
]
