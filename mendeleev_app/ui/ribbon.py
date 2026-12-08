"""Ribbon: pestañas arriba, grupos con título abajo (estilo Office), para llegar a todo desde un lugar."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, Qt, Signal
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
GLYPH_ICONS = {"⌕": "icono_lupa.png", "🧊": "icono_atomo.png", "🖨": "icono_pluma.png", "▤": "icono_rollo.png",
               "☀": "icono_sol.png", "☾": "icono_luna.png", "📜": "icono_rollo.png",
               "⚗": "icono_matraz.png"}


def big_button(glyph: str, text: str, tip: str = "", *, accent: bool = False) -> QToolButton:
    """Botón grande: glifo (o ícono a pluma) arriba y texto abajo."""
    b = QToolButton()
    b.setObjectName("RibbonBigAccent" if accent else "RibbonBig")
    set_glyph(b, glyph, text, accent=accent)
    b.setToolTip(tip)
    b.setFocusPolicy(Qt.NoFocus)
    b.setMinimumWidth(78)
    return b


def set_glyph(b: QToolButton, glyph: str, text: str, *, accent: bool = False) -> None:
    """Cambia el ícono y el texto de un botón grande (usa el dibujo a pluma si lo hay)."""
    from PySide6.QtCore import QSize
    from PySide6.QtGui import QIcon

    from . import theme as th

    pm = th.asset(GLYPH_ICONS[glyph]) if glyph in GLYPH_ICONS else None
    if pm is not None and not pm.isNull():
        if accent:   # sobre el botón rojo, el ícono va en tinta clara para que se vea
            from PySide6.QtGui import QColor, QPainter, QPixmap

            light = QPixmap(pm.size())
            light.fill(Qt.transparent)
            p = QPainter(light)
            p.drawPixmap(0, 0, pm)
            p.setCompositionMode(QPainter.CompositionMode_SourceIn)
            p.fillRect(light.rect(), QColor("#f6ecd8"))
            p.end()
            pm = light
        b.setIcon(QIcon(pm))
        b.setIconSize(QSize(28, 28))
        b.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
        b.setText(text)
    else:
        b.setIcon(QIcon())
        b.setToolButtonStyle(Qt.ToolButtonTextOnly)
        b.setText(f"{glyph}\n{text}")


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
        self.tabs.tabBarClicked.connect(self._on_tab_clicked)
        self.tabs.tabBarDoubleClicked.connect(lambda _i: self.set_collapsed(not self._collapsed))
        self._head.addWidget(self.tabs)
        self.pin_btn = QToolButton()
        self.pin_btn.setObjectName("RibbonPin")
        self.pin_btn.setFocusPolicy(Qt.NoFocus)
        self.pin_btn.setCursor(Qt.PointingHandCursor)
        self.pin_btn.clicked.connect(lambda: self.set_collapsed(not self._collapsed))
        self._head.addWidget(self.pin_btn, 0, Qt.AlignVCenter)
        self._head.addStretch(1)
        root.addWidget(head)
        self._headw = head

        self.pages = QStackedWidget()
        self.pages.setObjectName("RibbonBody")
        self.pages.setAttribute(Qt.WA_StyledBackground, True)
        root.addWidget(self.pages)
        self._root = root

        # Colapsada (por defecto): solo las pestañas; un clic despliega la cinta encima de la tabla
        from . import settings as st

        self._collapsed = False
        self._popup = False
        self.set_collapsed(st.get_bool("ui/ribbon_collapsed", True), save=False)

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

    # ------------------------------------------------------------ colapsada
    def is_collapsed(self) -> bool:
        return self._collapsed

    def set_collapsed(self, on: bool, *, save: bool = True) -> None:
        """Colapsada: la cinta ocupa solo la fila de pestañas y la tabla gana ese lugar."""
        self._hide_popup()
        self._collapsed = on
        if on:
            self._root.removeWidget(self.pages)
            self.pages.hide()
        elif self._root.indexOf(self.pages) < 0:
            self.pages.setParent(self)
            self.pages.setWindowFlags(Qt.Widget)
            self._root.addWidget(self.pages)
            self.pages.show()
        self.pin_btn.setText("⌄" if on else "⌃")
        self.pin_btn.setToolTip("Fijar la cinta abierta (o doble clic en una pestaña)" if on
                                else "Colapsar la cinta y ganar lugar para la tabla (o doble clic en una pestaña)")
        if save:
            from . import settings as st

            st.put("ui/ribbon_collapsed", on)

    def _on_tab_clicked(self, i: int) -> None:
        if not self._collapsed or i < 0:
            return
        if self._popup and i == self.tabs.currentIndex():
            self._hide_popup()
        else:
            self.set_current(i)
            self._show_popup()

    def _show_popup(self) -> None:
        win = self.window()
        if self.pages.parent() is not win:
            self.pages.setParent(win)
        top_left = self.mapTo(win, QPoint(0, self._headw.height()))
        h = self.pages.sizeHint().height()
        self.pages.setGeometry(top_left.x(), top_left.y(), self.width(), max(h, 96))
        self.pages.show()
        self.pages.raise_()
        if not self._popup:
            from PySide6.QtWidgets import QApplication

            QApplication.instance().installEventFilter(self)
        self._popup = True

    def _hide_popup(self) -> None:
        if not self._popup:
            return
        from PySide6.QtWidgets import QApplication

        QApplication.instance().removeEventFilter(self)
        self._popup = False
        self.pages.hide()

    def eventFilter(self, obj, ev) -> bool:
        """Con la cinta desplegada encima: clic afuera o Esc la vuelven a cerrar."""
        t = ev.type()
        if self._popup and t == QEvent.MouseButtonPress and isinstance(obj, QWidget) and obj.isWindow() is False:
            gp = ev.globalPosition().toPoint()
            inside = any(w.isVisible() and w.rect().contains(w.mapFromGlobal(gp))
                         for w in (self.pages, self.tabs))
            if not inside and obj.window() is self.window():
                self._hide_popup()
        elif self._popup and t == QEvent.KeyPress and ev.key() == Qt.Key_Escape:
            self._hide_popup()
            return True
        elif self._popup and t == QEvent.Resize and obj is self.window():
            self._hide_popup()
        return False
