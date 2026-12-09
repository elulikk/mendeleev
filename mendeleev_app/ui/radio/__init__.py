"""Radiactividad: decaimiento, cadenas, blindaje, datación y Rutherford.

Se carga recién al abrirlo (Ctrl+R o la pestaña Radiactividad): no suma al arranque.
"""
from __future__ import annotations

_win = None


def open_radio(main=None):
    """Abre (o trae al frente) la ventana de radiactividad."""
    global _win
    if _win is None:
        from .window import RadioWindow

        _win = RadioWindow(main)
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
        from .. import lab

        main.table.drag_enabled = lab.is_open()   # el laboratorio también recibe casillas
        try:
            main.table.elementSelected.disconnect(w.update_selected)
        except (RuntimeError, TypeError):
            pass
    w.shutdown()
    w.deleteLater()
