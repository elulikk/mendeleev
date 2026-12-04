"""Estado de la materia de cada elemento a una temperatura dada (presión de 1 atm).

Se calcula a partir de los puntos de fusión y ebullición del dataset. Donde el dataset no
trae el dato pero la literatura sí, `_FALTANTES` lo completa (en °C). Es una tabla chica y
explícita: no toca `elements.json`, que se regenera con `tools/build_dataset.py`.
"""
from __future__ import annotations

from functools import lru_cache

from . import repository as repo

ZERO_C = 273.15
T_MIN = 0.0
T_MAX = 6500.0  # K: por encima de la ebullición del renio (5.863 K), el más alto del dataset

SOLID, LIQUID, GAS = "solid", "liquid", "gas"
STATE_LABEL = {SOLID: "Sólido", LIQUID: "Líquido", GAS: "Gas"}
STATE_LABEL_PL = {SOLID: "sólidos", LIQUID: "líquidos", GAS: "gases"}
UNKNOWN = "unknown"

# Valores de referencia que el dataset no trae (°C). Los marcados «est.» son estimaciones.
_FALTANTES: dict[str, dict[str, float]] = {
    "P": {"mp": 44.15, "bp": 280.5},      # fósforo blanco
    "S": {"mp": 115.21},
    "Se": {"mp": 221.0},
    "Sn": {"mp": 231.93},
    "Fr": {"bp": 677.0},                  # est.
    "Ra": {"bp": 1737.0},
    "At": {"bp": 337.0},                  # est.
    "Pm": {"bp": 3000.0},                 # est.
    "Pa": {"bp": 4027.0},                 # est.
    "Np": {"bp": 3902.0},
    "Am": {"bp": 2011.0},
}


@lru_cache(maxsize=1)
def _points() -> dict[int, tuple[float | None, float | None, bool]]:
    """z -> (fusión K, ebullición K, es_gas_a_25°C)."""
    out = {}
    for e in repo.load():
        extra = _FALTANTES.get(e["symbol"], {})
        mp = e.get("melting_point")
        bp = e.get("boiling_point")
        mp = mp if isinstance(mp, (int, float)) else extra.get("mp")
        bp = bp if isinstance(bp, (int, float)) else extra.get("bp")
        out[e["z"]] = (
            None if mp is None else mp + ZERO_C,
            None if bp is None else bp + ZERO_C,
            e.get("phase") == "Gas",
        )
    return out


def state_at(z: int, t_k: float) -> str:
    """'solid' | 'liquid' | 'gas' | 'unknown' para el elemento Z a `t_k` kelvin."""
    mp, bp, is_gas = _points()[z]
    if mp is None and bp is None:
        return UNKNOWN
    if mp is None:
        # Sin punto de fusión a 1 atm: el helio nunca solidifica; el carbono sublima.
        if is_gas:
            return LIQUID if t_k < bp else GAS
        return SOLID if t_k < bp else GAS
    if t_k < mp:
        return SOLID
    if bp is None:
        return UNKNOWN  # fundido, pero sin dato de ebullición
    return LIQUID if t_k < bp else GAS


def states_at(t_k: float) -> dict[int, str]:
    return {z: state_at(z, t_k) for z in _points()}


def counts(states: dict[int, str]) -> dict[str, int]:
    c = {SOLID: 0, LIQUID: 0, GAS: 0, UNKNOWN: 0}
    for s in states.values():
        c[s] += 1
    return c


def transitions(z: int) -> tuple[float | None, float | None]:
    """(fusión, ebullición) en kelvin, ya completados con `_FALTANTES`."""
    mp, bp, _ = _points()[z]
    return mp, bp


def to_celsius(k: float) -> float:
    return k - ZERO_C


def to_kelvin(c: float) -> float:
    return c + ZERO_C
