"""Exportador de tablas periódicas a medida (PDF vectorial, PNG, SVG).

Uso desde la UI:

    from mendeleev_app.export import open_export_dialog
    open_export_dialog(parent)

El diseño (`TableDesign`) es un dataclass serializable a JSON y el motor de
render (`renderer.render`) es independiente del diálogo.
"""
from __future__ import annotations


def open_export_dialog(parent=None, design=None) -> int:
    """Abre el diálogo "Exportar tabla periódica" (import perezoso)."""
    from .dialog import open_export_dialog as _open

    return _open(parent, design)


__all__ = ["open_export_dialog"]
