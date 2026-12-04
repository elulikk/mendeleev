"""Material de la muestra de cada elemento, derivado de los datos (sin Qt, sin GL).

Esto NO es color de interfaz: es el aspecto físico de la muestra (el cobre es cobrizo, el
oro es dorado, el azufre es amarillo), así que acá sí pueden aparecer tonos cálidos.

Cómo se arma, para los 118 elementos:
  1. Estado a la temperatura pedida: `core.temperature.state_at` (cae a `phase` si no hay datos).
  2. Color base: palabra de `color` → RGB (`COLOR_WORDS`); si no hay, según la categoría.
  3. Metalicidad / rugosidad / transparencia: de la categoría, el tipo eléctrico y el estado.
  4. `OVERRIDES`: un diccionario chico por símbolo donde el dato no alcanza.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

from ...core import repository as repo
from ...core import temperature as temp

ROOM_K = 298.15

# Forma (clave estable; las etiquetas viven en shapes.py)
SPHERE, CUBE, ROCK, INGOT, BEAKER, FLASK, JAR = "sphere", "cube", "rock", "ingot", "beaker", "flask", "jar"
CONTAINERS = (BEAKER, FLASK, JAR)

# Qué hay dentro del recipiente
C_NONE, C_LIQUID, C_GAS, C_GRAINS = 0, 1, 2, 3

RGB = tuple[float, float, float]


def _hex(h: str) -> RGB:
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))  # type: ignore[return-value]


# Palabra del dataset (`color`) → color del material en sRGB.
COLOR_WORDS: dict[str, RGB] = {
    "Plateado": _hex("#b3b9c3"),
    "Gris": _hex("#8d9199"),
    "Grisáceo": _hex("#a4a8b0"),
    "Negro": _hex("#26272b"),
    "Blanco": _hex("#ecebe6"),
    "Amarillo pálido": _hex("#d9d28c"),
    "Amarillo": _hex("#e6c617"),
    "Amarillo verdoso": _hex("#b5c43a"),
    "Cobrizo": _hex("#c9703f"),
    "Rojo pardo": _hex("#7a2412"),
    "Dorado": _hex("#e0b04a"),
    "Incoloro": _hex("#f4f7fb"),
}

# Color por categoría cuando el dataset no trae `color` (sintéticos: casi todo «plateado oscuro»).
CATEGORY_FALLBACK: dict[str, RGB] = {
    "alkali": _hex("#c4c8cf"), "alkaline_earth": _hex("#b9bdc4"), "transition": _hex("#a7acb4"),
    "post_transition": _hex("#b4b8c0"), "lanthanide": _hex("#b8bcc3"), "actinide": _hex("#a9adb5"),
    "metalloid": _hex("#7d8088"), "nonmetal": _hex("#d5d8dc"), "halogen": _hex("#c8d0a0"),
    "noble_gas": _hex("#eef1f6"), "unknown": _hex("#8f939b"),
}

METAL_CATEGORIES = {"alkali", "alkaline_earth", "transition", "post_transition", "lanthanide", "actinide"}
REACTIVE = {"alkali", "alkaline_earth"}  # se empañan al aire: brillo apagado


@dataclass(frozen=True, slots=True)
class Material:
    """Parámetros que consume el shader. Todo en 0–1 salvo donde se indica."""

    z: int
    symbol: str
    state: str                       # solid | liquid | gas | unknown
    base: RGB                        # albedo / tinte del metal (lineal-ish sRGB)
    metal: float = 0.0               # 0 dieléctrico … 1 metal
    rough: float = 0.5               # 0 espejo … 1 mate
    transp: float = 0.0              # 0 opaco … 1 transparente (líquidos y gases)
    tint: RGB = (1.0, 1.0, 1.0)      # color de la luz que atraviesa el medio (líquidos/gases)
    absorb: float = 2.0              # intensidad de la absorción (más = más oscuro con el espesor)
    ior: float = 1.33                # índice de refracción del medio
    grain: float = 0.5               # relieve/ruido de la superficie (rocas picadas, pulido…)
    sparkle: float = 0.0             # destellos cristalinos (azufre, pirita, minerales)
    gas_amount: float = 0.0          # cuántas partículas se dibujan (0–1)
    gas_speed: float = 1.0           # agitación (∝ 1/√masa molar)
    gas_size: float = 1.0
    default_shape: str = ROCK
    shapes: tuple[str, ...] = ()
    notes: tuple[str, ...] = field(default=(), compare=False)  # cómo se derivó cada cosa (depuración)

    @property
    def estimated(self) -> bool:
        """True si el aspecto se completó sin datos propios (superpesados, sin color ni estado)."""
        return self.state == "unknown" or "aspecto estimado" in self.notes or "color por categoría" in self.notes

    @property
    def content(self) -> int:
        return {"liquid": C_LIQUID, "gas": C_GAS}.get(self.state, C_GRAINS)


# Formas disponibles por estado (la primera es la de por defecto).
SHAPES_BY_STATE: dict[str, tuple[str, ...]] = {
    "solid": (ROCK, CUBE, SPHERE, INGOT, BEAKER),
    "unknown": (ROCK, CUBE, SPHERE, INGOT, BEAKER),
    "liquid": (BEAKER, FLASK, SPHERE),     # SPHERE = gota
    "gas": (FLASK, JAR),
}

# Dónde el dato no alcanza. Claves = campos de Material (más `shape`: forma por defecto).
OVERRIDES: dict[str, dict] = {
    # --- prototipo
    "H": {"tint": _hex("#e9f2ff"), "gas_amount": 0.55, "gas_speed": 1.7, "gas_size": 0.7},
    "He": {"tint": _hex("#fff0f6"), "gas_amount": 0.4, "gas_speed": 1.5, "gas_size": 0.8},
    "O": {"tint": _hex("#dff0ff"), "gas_amount": 0.5, "gas_size": 1.0},
    "Cl": {"base": _hex("#a8cf3f"), "tint": _hex("#b6d84a"), "absorb": 2.4, "gas_amount": 0.55},
    "Fe": {"base": _hex("#686a71"), "metal": 1.0, "rough": 0.46, "grain": 0.9},
    "Cu": {"base": _hex("#d4764a"), "metal": 1.0, "rough": 0.24, "grain": 0.6},
    "Au": {"base": _hex("#f0b848"), "metal": 1.0, "rough": 0.14, "grain": 0.55},
    "S": {"base": _hex("#ead11c"), "metal": 0.0, "rough": 0.5, "sparkle": 0.9, "grain": 0.85},
    "Hg": {"base": _hex("#dfe3ea"), "metal": 1.0, "rough": 0.02, "transp": 0.0},
    "Br": {"base": _hex("#5a1a0d"), "tint": _hex("#c0431c"), "absorb": 1.7, "transp": 0.7, "ior": 1.57, "rough": 0.0},
    "Ga": {"base": _hex("#cfd8e4"), "metal": 1.0, "rough": 0.12, "grain": 0.6},
    # --- otros que se ven mal con la regla genérica
    "C": {"base": _hex("#2c2d31"), "metal": 0.45, "rough": 0.38, "sparkle": 0.25},    # grafito
    "Si": {"base": _hex("#767a86"), "metal": 0.85, "rough": 0.25, "sparkle": 0.3},
    "P": {"base": _hex("#d8d4c0"), "rough": 0.55},
    "I": {"base": _hex("#3b3552"), "metal": 0.35, "rough": 0.3, "sparkle": 0.5},
    "Se": {"base": _hex("#56565c"), "metal": 0.4, "rough": 0.35},
    "Te": {"base": _hex("#9ba0aa"), "metal": 0.8, "rough": 0.3},
    "Na": {"base": _hex("#c6c9cf"), "metal": 1.0, "rough": 0.38},
    "Ag": {"base": _hex("#f2f3f5"), "metal": 1.0, "rough": 0.1},
    "Pt": {"base": _hex("#d9dbe0"), "metal": 1.0, "rough": 0.16},
    "Zn": {"base": _hex("#a9b3be"), "metal": 1.0, "rough": 0.3, "sparkle": 0.2},
    "Ni": {"base": _hex("#a9a89c"), "metal": 1.0, "rough": 0.26},
    "Co": {"base": _hex("#8b91a0"), "metal": 1.0, "rough": 0.3},
    "W": {"base": _hex("#7d8089"), "metal": 1.0, "rough": 0.3},
    "Pb": {"base": _hex("#686c78"), "metal": 1.0, "rough": 0.42},
    "Bi": {"base": _hex("#c9a8b8"), "metal": 1.0, "rough": 0.18, "sparkle": 0.5},   # iridiscente
    "Ti": {"base": _hex("#9b9ea6"), "metal": 1.0, "rough": 0.34},
    "Cs": {"base": _hex("#e1c27a"), "metal": 1.0, "rough": 0.12},                     # dorado pálido
    "Ar": {"tint": _hex("#f3eaff"), "gas_amount": 0.4},
    "Ne": {"tint": _hex("#ffe3d5"), "gas_amount": 0.45, "gas_speed": 1.3},
    "N": {"tint": _hex("#e7f0ff"), "gas_amount": 0.5},
    "F": {"base": _hex("#d5e6a0"), "tint": _hex("#dfeaa8"), "absorb": 1.2, "gas_amount": 0.7},
    "Rn": {"tint": _hex("#f2f2ff"), "gas_amount": 0.4},
}


def _lerp(a: RGB, b: RGB, t: float) -> RGB:
    return tuple(x + (y - x) * t for x, y in zip(a, b))  # type: ignore[return-value]


def state_for(z: int, t_k: float) -> str:
    """Estado a `t_k`; si faltan los puntos de fusión/ebullición, usa `phase` (25 °C)."""
    s = temp.state_at(z, t_k)
    if s != temp.UNKNOWN:
        return s
    phase = repo.by_z(z).get("phase")
    return {"Sólido": "solid", "Líquido": "liquid", "Gas": "gas"}.get(phase, "unknown")


def derive(z: int, t_k: float = ROOM_K) -> Material:
    """Material de la muestra del elemento `z` a la temperatura `t_k` (kelvin)."""
    e = repo.by_z(z)
    sym, cat = e["symbol"], e.get("category") or "unknown"
    state = state_for(z, t_k)
    notes: list[str] = []

    # 1) color
    word = e.get("color")
    base = COLOR_WORDS.get(word) if word else None
    if base is None:
        base = CATEGORY_FALLBACK.get(cat, CATEGORY_FALLBACK["unknown"])
        notes.append("color por categoría")

    # 2) metalicidad: conductor + categoría metálica
    conductor = e.get("electrical_type") == "Conductor"
    metal = 1.0 if (cat in METAL_CATEGORIES and state != "gas") else (0.5 if conductor and cat == "metalloid" else 0.0)
    if cat in METAL_CATEGORIES and e.get("electrical_type") is None and state == "solid":
        metal = 0.85  # sintéticos: se asumen metálicos
        notes.append("metal asumido")

    # 3) rugosidad: metales pulidos pero los reactivos se empañan; no metales, más mates
    rough = 0.28 if metal > 0.9 else 0.5
    if cat in REACTIVE:
        rough = 0.42
    if cat in ("lanthanide", "actinide"):
        rough = 0.38
    density = e.get("density") or 0.0
    if state == "liquid":
        rough = 0.03
    # metales muy densos: más pulidos al ojo
    if metal > 0.9 and density > 15:
        rough = min(rough, 0.2)

    # 4) transparencia y absorción
    transp, tint, absorb, ior = 0.0, (1.0, 1.0, 1.0), 2.0, 1.33
    gas_amount = gas_speed = gas_size = 0.0
    gas_speed = gas_size = 1.0
    if state == "gas":
        transp = 1.0
        mass = e.get("atomic_weight") or 20.0
        gas_speed = max(0.35, min(2.0, math.sqrt(30.0 / mass)))
        gas_size = 0.7 + min(0.7, mass / 120.0)
        gas_amount = 0.5
        # gas coloreado: sólo si el color del dataset no es incoloro
        if word not in (None, "Incoloro"):
            tint = _lerp((1, 1, 1), base, 0.85)
            absorb = 2.0
        else:
            tint = (0.93, 0.96, 1.0)
        base = tint
    elif state == "liquid":
        if metal < 0.5:  # líquido no metálico (Br): translúcido y coloreado
            transp = 0.7
            tint = base
            absorb = 4.0
            ior = 1.4
        else:
            metal = 1.0
    if cat == "unknown" and state in ("solid", "unknown"):
        metal = 0.6  # superpesados: sin datos, se asumen metálicos
        notes.append("aspecto estimado")
    grain = 0.5 if state == "solid" else 0.2
    sparkle = 0.3 if cat == "metalloid" else 0.0

    mat = Material(
        z=z, symbol=sym, state=state, base=base, metal=metal, rough=rough, transp=transp, tint=tint,
        absorb=absorb, ior=ior, grain=grain, sparkle=sparkle, gas_amount=gas_amount,
        gas_speed=gas_speed, gas_size=gas_size, notes=tuple(notes),
    )
    ov = OVERRIDES.get(sym)
    if ov:
        # Un override de color de un gas o líquido incoloro debe poder pisar `tint`/`base`.
        ov = {k: v for k, v in ov.items() if k in Material.__dataclass_fields__}
        # El override es del material «típico» del elemento: si el estado pedido es otro
        # (p. ej. Hg sólido), se conserva sólo el color.
        keep = ov if state == _typical_state(sym, z) else {k: v for k, v in ov.items() if k in ("base", "metal", "rough")}
        mat = replace(mat, **keep, notes=mat.notes + ("override",))

    if mat.state == "liquid" and mat.transp < 0.1:
        mat = replace(mat, rough=min(mat.rough, 0.04), metal=1.0)  # metal líquido = espejo
    shapes = SHAPES_BY_STATE[mat.state]
    return replace(mat, shapes=shapes, default_shape=shapes[0])


def _typical_state(sym: str, z: int) -> str:
    return {"Gas": "gas", "Líquido": "liquid"}.get(repo.by_z(z).get("phase"), "solid") if sym else "solid"


def shape_for(mat: Material, wanted: str | None) -> str:
    """Forma pedida si el estado la admite; si no, la de por defecto."""
    return wanted if wanted in mat.shapes else mat.default_shape
