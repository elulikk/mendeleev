"""Preferencias persistentes (QSettings) con tipos sanos."""
from __future__ import annotations

from PySide6.QtCore import QSettings

from ..identity import APP, ORG, settings as _settings  # noqa: F401  (identidad propia)


def store() -> QSettings:
    return _settings()


def get_str(key: str, default: str = "") -> str:
    v = store().value(key, default)
    return v if isinstance(v, str) else default


def get_int(key: str, default: int = 0) -> int:
    try:
        return int(store().value(key, default))
    except (TypeError, ValueError):
        return default


def get_bool(key: str, default: bool = False) -> bool:
    v = store().value(key, default)
    if isinstance(v, str):
        return v.lower() in ("1", "true", "yes")
    return bool(v)


def get_list(key: str) -> list[str] | None:
    v = store().value(key)
    if not isinstance(v, str):
        return None
    return [x for x in v.split(",") if x]


def put_list(key: str, values) -> None:
    store().setValue(key, ",".join(values))


def put(key: str, value) -> None:
    store().setValue(key, value)


def get_point(key: str) -> tuple[int, int] | None:
    """Posición guardada como «x,y» (None si no hay o está rota)."""
    v = store().value(key)
    if not isinstance(v, str):
        return None
    try:
        x, y = (int(n) for n in v.split(","))
    except ValueError:
        return None
    return x, y


def put_point(key: str, pos: tuple[int, int] | None) -> None:
    """Guarda la posición; con None la borra (vuelve al lugar automático)."""
    if pos is None:
        store().remove(key)
    else:
        store().setValue(key, f"{int(pos[0])},{int(pos[1])}")
