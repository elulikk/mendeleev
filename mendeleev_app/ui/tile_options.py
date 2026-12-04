"""Popup «Casilla»: qué datos se ven en cada casilla de la tabla principal.

Mismas ranuras que el exportador: un dato arriba a la derecha y hasta cuatro
renglones debajo del nombre. Se guarda en QSettings.
"""
from __future__ import annotations

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import QComboBox, QFormLayout, QFrame, QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from ..core.schema import GROUPS, PROPERTIES
from . import settings as st
from .periodic_table import DEFAULT_TILE_LINES, DEFAULT_TILE_TR, MAX_TILE_LINES

_FIXED = ("z", "symbol", "name")  # siempre se ven


def _prop_combo() -> QComboBox:
    cb = QComboBox()
    cb.setMaxVisibleItems(24)
    cb.setMinimumWidth(240)
    cb.addItem("— Nada —", "")
    for gkey, glabel in GROUPS.items():
        props = [p for p in PROPERTIES if p.group == gkey and p.key not in _FIXED]
        if not props:
            continue
        cb.insertSeparator(cb.count())
        cb.addItem(glabel.upper(), None)
        cb.model().item(cb.count() - 1).setEnabled(False)
        for p in props:
            cb.addItem(f"   {p.label}" + (f"  ({p.unit})" if p.unit else ""), p.key)
    return cb


def load_tile() -> tuple[str, list[str]]:
    tr = st.get_str("table/tile_tr", DEFAULT_TILE_TR)
    lines = st.get_list("table/tile_lines")
    if lines is None:
        lines = list(DEFAULT_TILE_LINES)
    return tr, lines[:MAX_TILE_LINES]


def save_tile(tr: str, lines: list[str]) -> None:
    st.put("table/tile_tr", tr)
    st.put_list("table/tile_lines", lines)


class TileOptions(QFrame):
    changed = Signal(str, list)  # arriba a la derecha, renglones

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.Popup)
        self.setObjectName("Popup")
        self.setFrameShape(QFrame.StyledPanel)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(16, 14, 16, 14)
        lay.setSpacing(10)
        title = QLabel("DATOS EN CADA CASILLA")
        title.setObjectName("GroupTitle")
        lay.addWidget(title)
        hint = QLabel("Z, símbolo y nombre se ven siempre. Si la ventana es chica,\n"
                      "se muestran los renglones que entren, en este orden.")
        hint.setObjectName("Muted")
        lay.addWidget(hint)
        form = QFormLayout()
        form.setHorizontalSpacing(12)
        form.setVerticalSpacing(6)
        self.tr_combo = _prop_combo()
        form.addRow("Arriba a la derecha", self.tr_combo)
        self.line_combos = [_prop_combo() for _ in range(MAX_TILE_LINES)]
        for i, cb in enumerate(self.line_combos, 1):
            form.addRow(f"Renglón {i}", cb)
        lay.addLayout(form)
        row = QHBoxLayout()
        row.addStretch(1)
        reset = QPushButton("Volver a los clásicos")
        reset.setToolTip("Electronegatividad arriba; masa, fusión, ebullición y densidad abajo")
        reset.clicked.connect(self.reset)
        row.addWidget(reset)
        lay.addLayout(row)
        for cb in (self.tr_combo, *self.line_combos):
            cb.currentIndexChanged.connect(self._emit)

    def set_values(self, tr: str, lines: list[str]) -> None:
        for cb, key in zip((self.tr_combo, *self.line_combos), (tr, *lines, *[""] * MAX_TILE_LINES)):
            cb.blockSignals(True)
            cb.setCurrentIndex(max(0, cb.findData(key)))
            cb.blockSignals(False)

    def values(self) -> tuple[str, list[str]]:
        lines = [cb.currentData() for cb in self.line_combos]
        return self.tr_combo.currentData() or "", [k for k in lines if k]

    def reset(self) -> None:
        self.set_values(DEFAULT_TILE_TR, list(DEFAULT_TILE_LINES))
        self._emit()

    def _emit(self, *_a) -> None:
        tr, lines = self.values()
        save_tile(tr, lines)
        self.changed.emit(tr, lines)

    def popup_under(self, w: QWidget) -> None:
        self.adjustSize()
        pos = w.mapToGlobal(QPoint(0, w.height() + 4))
        self.move(pos)
        self.show()
