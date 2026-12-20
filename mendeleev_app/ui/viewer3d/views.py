"""Registro de vistas 3D. Hoy hay tres («Muestra», «Átomo» y «Escena»); la estructura cristalina
se suma registrando otra `ViewSpec` sin tocar el diálogo ni la tabla.

Una vista es un QWidget que implementa:
    set_element(e: dict, t_k: float) -> None     # el elemento (dict de elements.json) y la temperatura
    set_theme(theme) -> None                      # opcional: repintar con los colores del tema
    shutdown() -> None                            # opcional: frenar timers al cerrar
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from PySide6.QtWidgets import QWidget


@dataclass(frozen=True, slots=True)
class ViewSpec:
    key: str
    label: str
    factory: Callable[[], QWidget]   # se llama recién cuando se muestra la vista (lazy)


_REGISTRY: dict[str, ViewSpec] = {}


def register(spec: ViewSpec) -> None:
    _REGISTRY[spec.key] = spec


def specs() -> list[ViewSpec]:
    if not _REGISTRY:
        _register_builtin()
    return list(_REGISTRY.values())


def _register_builtin() -> None:
    def sample() -> QWidget:
        from .sample_view import SampleView
        return SampleView()

    def atom() -> QWidget:
        from .atom_view import AtomView
        return AtomView()

    register(ViewSpec("sample", "Muestra", sample))
    def scene() -> QWidget:
        from .scene_view import SceneView
        return SceneView()

    register(ViewSpec("atom", "Átomo", atom))
    register(ViewSpec("scene", "Escena", scene))
    # Próxima: register(ViewSpec("crystal", "Cristal", ...))
