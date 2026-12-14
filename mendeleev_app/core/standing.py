"""Dónde cae un valor entre todos los elementos: posición en la escala y puesto.

Python puro: lo usan la comparación (barritas) y el mapa de calor (elección de escala).
"""
from __future__ import annotations

import math
from functools import lru_cache

from . import repository as repo
from .schema import PROP_BY_KEY, Kind


def is_number(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool)


def comparable(key: str) -> bool:
    """¿Tiene sentido decir que un elemento tiene «más» de esto que otro? (Z, grupo y período no)."""
    prop = PROP_BY_KEY[key]
    return prop.kind is Kind.NUM and (prop.group != "id" or key == "atomic_weight")


def suggest_log(key: str) -> bool:
    """Escala logarítmica si todo es positivo y hay más de tres órdenes de magnitud."""
    r = repo.numeric_range(key)
    return bool(r and r[0] > 0 and r[1] / r[0] > 1000)


@lru_cache(maxsize=None)
def _values(key: str) -> tuple[float, ...]:
    return tuple(sorted((v for e in repo.load() if is_number(v := e.get(key))), reverse=True))


def position(key: str, value) -> float | None:
    """Lugar del valor entre el mínimo (0) y el máximo (1) de la tabla; None si no hay dato."""
    vals = _values(key)
    if not is_number(value) or not vals:
        return None
    hi, lo = vals[0], vals[-1]
    if hi == lo:
        return 0.5
    if suggest_log(key) and value > 0:
        hi, lo, value = math.log10(hi), math.log10(lo), math.log10(value)
    return max(0.0, min(1.0, (value - lo) / (hi - lo)))


def value_at(key: str, t: float, log: bool) -> float | None:
    """Inversa de la escala: qué valor cae en el lugar t (0 = mínimo, 1 = máximo)."""
    r = repo.numeric_range(key)
    if r is None:
        return None
    lo, hi = r
    if t <= 0 or t >= 1:      # las puntas, exactas
        return lo if t <= 0 else hi
    if log and lo > 0:
        return 10 ** (math.log10(lo) + t * (math.log10(hi) - math.log10(lo)))
    return lo + t * (hi - lo)


def rank(key: str, value) -> tuple[int, int] | None:
    """(puesto de mayor a menor, cantidad de elementos con dato). Los empates comparten puesto."""
    if not is_number(value):
        return None
    vals = _values(key)
    return 1 + sum(v > value for v in vals), len(vals)


def differs(key: str, elements) -> bool:
    """¿Los elementos se distinguen en esta propiedad? (todos iguales o todos sin dato: no)."""
    return len({repo.format_value(key, e.get(key)) for e in elements}) > 1
