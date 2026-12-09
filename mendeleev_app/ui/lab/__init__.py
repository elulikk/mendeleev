"""Laboratorio: mezclar elementos y compuestos y ver qué reacción pasa.

Se carga recién al abrirlo (Ctrl+L o la pestaña Laboratorio): no suma al arranque.
"""
from __future__ import annotations

_win = None


def open_lab(main=None):
    """Abre (o trae al frente) la ventana del laboratorio."""
    global _win
    if _win is None:
        from .window import LabWindow

        _win = LabWindow(main)
        _win.closed.connect(_forget)
        if main is not None:
            main.table.drag_enabled = True
            main.table.elementSelected.connect(_win.update_selected)
            _win.update_selected(main.table.selected())
    _win.show()
    _win.raise_()
    _win.activateWindow()
    return _win


def is_open() -> bool:
    return _win is not None


def _forget() -> None:
    global _win
    w, _win = _win, None
    if w is None:
        return
    main = w.main
    if main is not None:
        from .. import radio

        main.table.drag_enabled = radio.is_open()   # la ventana de radiactividad también recibe casillas
        try:
            main.table.elementSelected.disconnect(w.update_selected)
        except (RuntimeError, TypeError):
            pass
    w.deleteLater()
