"""Carga y acceso a los elementos. Un solo JSON, cargado una vez (lazy)."""
from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

from .schema import PROP_BY_KEY, Kind

DATA_FILE = Path(__file__).resolve().parent.parent / "data" / "elements.json"

Element = dict  # dict plano según core/schema.py


@lru_cache(maxsize=1)
def load() -> tuple[Element, ...]:
    with DATA_FILE.open(encoding="utf-8") as fh:
        payload = json.load(fh)
    return tuple(payload["elements"])


def by_z(z: int) -> Element:
    return load()[z - 1]


def by_symbol(symbol: str) -> Element | None:
    s = symbol.strip().lower()
    return next((e for e in load() if e["symbol"].lower() == s), None)


def table_position(z: int) -> tuple[int, int]:
    """(columna 1-18, fila 1-10). Filas 9 y 10 = lantánidos/actínidos."""
    e = by_z(z)
    return e["xpos"], e["ypos"]


def numeric_range(key: str) -> tuple[float, float] | None:
    """Mín/máx de una propiedad numérica (para mapas de calor)."""
    vals = [v for e in load() if isinstance(v := e.get(key), (int, float)) and not isinstance(v, bool)]
    return (min(vals), max(vals)) if vals else None


def format_value(key: str, value, *, with_unit: bool = True) -> str:
    """Texto listo para mostrar. Devuelve '—' si falta el dato."""
    if value is None or value == "" or value == []:
        return "—"
    prop = PROP_BY_KEY.get(key)
    if prop is None:
        return str(value)
    if prop.kind is Kind.BOOL:
        return "Sí" if value else "No"
    if prop.kind is Kind.LIST:
        text = ", ".join(_fmt_num(v, prop.decimals) if isinstance(v, (int, float)) else str(v) for v in value)
    elif prop.kind is Kind.NUM and isinstance(value, (int, float)):
        text = _fmt_num(value, prop.decimals)
    else:
        text = str(value)
    if with_unit and prop.unit and prop.kind in (Kind.NUM, Kind.LIST):
        text = f"{text} {prop.unit}"
    return text


def format_number(v: float, decimals: int | None = None) -> str:
    """Número suelto (no de una propiedad) con formato argentino."""
    return _fmt_num(v, decimals)


def _fmt_num(v: float, decimals: int | None) -> str:
    if isinstance(v, int) or decimals == 0:
        s = f"{round(v):,}".replace(",", ".")
        return s
    if decimals is not None and v != 0 and abs(v) < 10 ** -decimals:
        decimals = None  # valores muy chicos (densidad de gases): notación científica
    if decimals is None:
        if v != 0 and (abs(v) < 1e-3 or abs(v) >= 1e6):
            exp = int(math.floor(math.log10(abs(v))))
            return f"{v / 10 ** exp:.3g} × 10^{exp}".replace(".", ",")
        decimals = 4 if abs(v) < 1 else 2
    s = f"{v:,.{decimals}f}"
    # formato argentino: miles con punto, decimales con coma
    s = s.replace(",", "_").replace(".", ",").replace("_", ".")
    if "," in s:
        s = s.rstrip("0").rstrip(",")
    return s
