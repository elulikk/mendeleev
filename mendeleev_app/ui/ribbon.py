"""Ribbon: pestañas arriba, grupos con título abajo (estilo Office), para llegar a todo desde un lugar."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QHBoxLayout, QLabel, QSizePolicy, QStackedWidget, QTabBar, QToolButton, QVBoxLayout, QWidget,
)


class RibbonGroup(QWidget):
    """Una caja de controles con su título debajo. `last=True` quita el separador derecho."""

    def __init__(self, title: str, *widgets: QWidget | QHBoxLayout | QVBoxLayout, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("RibbonGroup")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Expanding)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(12, 6, 12, 3)
        outer.setSpacing(3)
        self.body = QHBoxLayout()
        self.body.setSpacing(8)
        outer.addLayout(self.body, 1)
        cap = QLabel(title)
        cap.setObjectName("RibbonCaption")
        cap.setAlignment(Qt.AlignHCenter)
        outer.addWidget(cap)
        for w in widgets:
            self.add(w)

    def add(self, item) -> None:
        if isinstance(item, QWidget):
            self.body.addWidget(item, 0, Qt.AlignVCenter)
        else:
            self.body.addLayout(item)


# glifos que tienen ícono dibujado a pluma (imágenes del tema pergamino)
GLYPH_ICONS = {"⌕": "icono_lupa.png", "🧊": "icono_atomo.png", "🖨": "icono_pluma.png", "▤": "icono_rollo.png"}


def big_button(glyph: str, text: str, tip: str = "", *, accent: bool = False) -> QToolButton:
    """Botón grande: glifo (o ícono a pluma) arriba y texto abajo."""
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QIcon

    from . import theme as th

    b = QToolButton()
    b.setObjectName("RibbonBigAccent" if accent else "RibbonBig")
    pm = th.asset(GLYPH_ICONS[glyph]) if glyph in GLYPH_ICONS else None
    if pm is not None and not pm.isNull():
        b.setIcon(QIcon(pm))
        b.setIconSize(QSize(28, 28))
        b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        b.setText(text)
    else:
        b.setText(f"{glyph}\n{text}")
    b.setToolTip(tip)
    b.setFocusPolicy(Qt.NoFocus)
    b.setMinimumWidth(78)
    return b


class Ribbon(QWidget):
    currentChanged = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Ribbon")
        self.setAttribute(Qt.WA_StyledBackground, True)
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)

        head = QWidget()
        head.setObjectName("RibbonHead")
        head.setAttribute(Qt.WA_StyledBackground, True)
        self._head = QHBoxLayout(head)
        self._head.setContentsMargins(10, 4, 12, 0)
        self._head.setSpacing(8)
        self.tabs = QTabBar()
        self.tabs.setObjectName("RibbonTabs")
        self.tabs.setDrawBase(False)
        self.tabs.setExpanding(False)
        self.tabs.setFocusPolicy(Qt.NoFocus)
        self.tabs.currentChanged.connect(self._on_tab)
        self._head.addWidget(self.tabs)
        self._head.addStretch(1)
        root.addWidget(head)

        self.pages = QStackedWidget()
        self.pages.setObjectName("RibbonBody")
        self.pages.setAttribute(Qt.WA_StyledBackground, True)
        root.addWidget(self.pages)

    def add_tab(self, title: str, *groups: QWidget) -> int:
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setContentsMargins(6, 0, 6, 0)
        lay.setSpacing(0)
        for g in groups:
            lay.addWidget(g, 0)
        lay.addStretch(1)
        self.pages.addWidget(page)
        return self.tabs.addTab(title)

    def add_head_widget(self, w: QWidget) -> None:
        """Controles siempre visibles a la derecha de las pestañas (búsqueda, 3D, tema…)."""
        self._head.addWidget(w, 0, Qt.AlignVCenter)

    def set_current(self, i: int, *, silent: bool = False) -> None:
        """Cambia de pestaña; con `silent` no emite `currentChanged`."""
        if silent:
            self.tabs.blockSignals(True)
            self.tabs.setCurrentIndex(i)
            self.tabs.blockSignals(False)
            self.pages.setCurrentIndex(i)
        else:
            self.tabs.setCurrentIndex(i)

    def current(self) -> int:
        return self.tabs.currentIndex()

    def _on_tab(self, i: int) -> None:
        self.pages.setCurrentIndex(i)
        self.currentChanged.emit(i)
