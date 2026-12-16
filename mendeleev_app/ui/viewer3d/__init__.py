"""Vistas 3D de Mendeleev (hoy: la muestra del elemento y el átomo; después, el cristal).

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
    created = _dialog is None
    if created:
        from PySide6.QtCore import Qt

        from .dialog import Viewer3DDialog
        # Sin widget padre a propósito: si la ventana principal es padre de una ventana con OpenGL,
        # Qt la destruye y la vuelve a crear (desaparece unos segundos la primera vez).
        _dialog = Viewer3DDialog(None)
        _dialog.setAttribute(Qt.WA_QuitOnClose, False)   # cerrar la principal cierra la app igual
        _dialog.closed.connect(_forget)
    _dialog.show_element(z, t_k)
    _dialog.show()
    if created and parent is not None and parent.window().windowHandle() is not None:
        # dueña sin ser padre: el 3D queda delante de la principal, sin recrearla
        _dialog.windowHandle().setTransientParent(parent.window().windowHandle())
        parent.window().destroyed.connect(_dialog.close)
    _dialog.raise_()
    _dialog.activateWindow()
    return _dialog


def _forget() -> None:
    global _dialog
    d, _dialog = _dialog, None
    if d is not None:
        d.deleteLater()
