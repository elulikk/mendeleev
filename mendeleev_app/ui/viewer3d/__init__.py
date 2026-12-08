"""Vistas 3D de Mendeleev (hoy: la muestra del elemento; después, átomo y cristal).

Este módulo no importa nada pesado: Qt OpenGL, el shader y los widgets se cargan recién
cuando se abre la primera vista (doble clic en un elemento). `materials` es Python puro.
"""
from __future__ import annotations

_dialog = None


def open_viewer(parent=None, z: int = 1, t_k: float | None = None):
    """Abre (o reutiliza) la ventana 3D y muestra el elemento `z`.

    `t_k`: temperatura en kelvin; si es None se usa 25 °C, o la que ya tenía la ventana.
    """
    global _dialog
    if _dialog is None:
        from .dialog import Viewer3DDialog
        _dialog = Viewer3DDialog(parent)
        _dialog.closed.connect(_forget)
    _dialog.show_element(z, t_k)
    _dialog.show()
    _dialog.raise_()
    _dialog.activateWindow()
    return _dialog


def _forget() -> None:
    global _dialog
    d, _dialog = _dialog, None
    if d is not None:
        d.deleteLater()
