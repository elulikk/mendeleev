"""Buscador Ctrl+K: paleta flotante por nombre, símbolo, Z o datos del elemento (sin importar tildes)."""
from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem, QVBoxLayout, QWidget,
)

from ..core.finder import find
from ..core.schema import CATEGORIES
from . import settings as st
from . import theme as th


# ejemplos que se ofrecen con la búsqueda vacía (un clic los escribe)
EXAMPLES = ("aurum", "gas noble", "líquido", "Marie Curie", "grupo 17", "1898")


def _swatch(cat: str) -> QIcon:
    pm = QPixmap(14, 14)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(th.manager().category_color(cat))
    p.drawRoundedRect(1, 1, 12, 12, 3, 3)
    p.end()
    return QIcon(pm)


POS_KEY = "search/pos"


class SearchPalette(QWidget):
    """Capa sobre la ventana principal (no es una ventana aparte: no roba el foco del SO)."""

    chosen = Signal(int)

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent)
        pos = st.get_point(POS_KEY)   # dónde la dejó el usuario la última vez
        self._manual: QPoint | None = QPoint(*pos) if pos else None
        self._drag_from: QPoint | None = None
        self.head = None
        self.hide()
        self.frame = QFrame(self)
        self.frame.setObjectName("PaletteFrame")
        lay = QVBoxLayout(self.frame)
        lay.setContentsMargins(10, 10, 10, 10)
        lay.setSpacing(6)
        # barra de arriba: se arrastra para mover la búsqueda; el lacre con ✕ la cierra
        from .scroll import SealButton

        self.head = QWidget()
        self.head.setObjectName("PaletteHead")
        self.head.setCursor(Qt.OpenHandCursor)
        self.head.setToolTip("Arrastrá para mover · doble clic para volver al centro")
        self.head.installEventFilter(self)
        hl = QHBoxLayout(self.head)
        hl.setContentsMargins(4, 0, 0, 0)
        title = QLabel("Buscar elemento")
        title.setObjectName("PaletteTitle")
        hl.addWidget(title)
        hl.addStretch(1)
        self.close_btn = SealButton()
        self.close_btn.setFixedSize(30, 30)
        self.close_btn.setToolTip("Cerrar (Esc)")
        self.close_btn.setCursor(Qt.PointingHandCursor)
        self.close_btn.setFocusPolicy(Qt.NoFocus)
        self.close_btn.clicked.connect(self.close_palette)
        hl.addWidget(self.close_btn)
        lay.addWidget(self.head)
        self.input = QLineEdit(placeholderText="Nombre, símbolo, categoría, año…")
        self.input.setObjectName("PaletteInput")
        self.input.textChanged.connect(self._refresh)
        self.input.installEventFilter(self)
        lay.addWidget(self.input)
        self.list = QListWidget()
        self.list.setObjectName("PaletteList")
        self.list.setIconSize(QSize(14, 14))
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.list.setTextElideMode(Qt.ElideRight)
        self.list.itemActivated.connect(self._activate)
        self.list.itemClicked.connect(self._activate)
        lay.addWidget(self.list)
        self.empty = QLabel("Sin resultados")
        self.empty.setObjectName("Muted")
        self.empty.setAlignment(Qt.AlignCenter)
        lay.addWidget(self.empty)
        self.examples = QLabel()
        self.examples.setObjectName("Muted")
        self.examples.setWordWrap(True)
        self.examples.setFocusPolicy(Qt.NoFocus)
        self.examples.linkActivated.connect(self._try_example)
        lay.addWidget(self.examples)
        self.tip = QLabel(alignment=Qt.AlignCenter)
        self.tip.setObjectName("Faint")
        lay.addWidget(self.tip)

    def open(self) -> None:
        self.setGeometry(self.parentWidget().rect())
        self.input.clear()
        accent = th.current().accent
        self.examples.setText("Probá con: " + " · ".join(
            f'<a href="{x}" style="color:{accent}; text-decoration:none;">{x}</a>' for x in EXAMPLES))
        self._refresh("")
        self.show()
        self.raise_()
        self.input.setFocus()

    def close_palette(self) -> None:
        self.hide()
        self.parentWidget().setFocus()

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        c = QColor(0, 0, 0, 110 if th.current().dark else 70)
        p.fillRect(self.rect(), c)

    def resizeEvent(self, ev) -> None:
        w = min(560, self.width() - 40)
        self.frame.setFixedWidth(w)
        self.frame.adjustSize()
        if self._manual is not None:   # la movió el usuario: queda ahí (dentro de la ventana)
            x = max(0, min(self._manual.x(), self.width() - w))
            y = max(0, min(self._manual.y(), self.height() - self.frame.height()))
            self.frame.move(x, y)
        else:
            self.frame.move((self.width() - w) // 2, max(40, self.height() // 7))

    def mousePressEvent(self, ev) -> None:
        if not self.frame.geometry().contains(ev.position().toPoint()):
            self.close_palette()

    def _refresh(self, text: str) -> None:
        self.list.clear()
        results = find(text)
        for e, why in results:
            cat = e.get("category") or "unknown"
            it = QListWidgetItem(_swatch(cat), f"{e['z']:>3}   {e['symbol']:<3}  {e['name']}   ·   {CATEGORIES.get(cat, '')}"
                                 + (f"   ·   {why}" if why else ""))
            it.setData(Qt.UserRole, e["z"])
            self.list.addItem(it)
        if results:
            self.list.setCurrentRow(0)
        self.list.setVisible(bool(results))
        self.empty.setVisible(bool(text.strip()) and not results)
        self.examples.setVisible(not text.strip())
        n = len(results)
        self.tip.setText((f"{n} elementos · " if n > 1 else "") + "↑ ↓ para moverte · Enter para ir · Esc para cerrar")
        row_h = self.list.sizeHintForRow(0) if results else 0
        self.list.setFixedHeight(min(9, len(results)) * (row_h + 2) + 12)
        self.frame.adjustSize()

    def _try_example(self, text: str) -> None:
        self.input.setText(text)
        self.input.setFocus()

    def _activate(self, item: QListWidgetItem) -> None:
        z = item.data(Qt.UserRole)
        self.close_palette()
        self.chosen.emit(int(z))

    def eventFilter(self, obj, ev) -> bool:
        if self.head is not None and obj is self.head:
            t = ev.type()
            if t == QEvent.MouseButtonPress and ev.button() == Qt.LeftButton:
                self._drag_from = ev.globalPosition().toPoint() - self.frame.pos()
                self.head.setCursor(Qt.ClosedHandCursor)
                return True
            if t == QEvent.MouseMove and self._drag_from is not None:
                self._manual = ev.globalPosition().toPoint() - self._drag_from
                self.resizeEvent(None)
                return True
            if t == QEvent.MouseButtonRelease and self._drag_from is not None:
                self._drag_from = None
                self.head.setCursor(Qt.OpenHandCursor)
                st.put_point(POS_KEY, (self._manual.x(), self._manual.y()) if self._manual else None)
                self.input.setFocus()
                return True
            if t == QEvent.MouseButtonDblClick:
                self._manual = None
                st.put_point(POS_KEY, None)
                self.resizeEvent(None)
                return True
        if obj is getattr(self, "input", None) and ev.type() == QEvent.KeyPress:
            k = ev.key()
            if k == Qt.Key_Escape:
                self.close_palette()
                return True
            if k in (Qt.Key_Down, Qt.Key_Up):
                n = self.list.count()
                if n:
                    step = 1 if k == Qt.Key_Down else -1
                    self.list.setCurrentRow((self.list.currentRow() + step) % n)
                return True
            if k in (Qt.Key_Return, Qt.Key_Enter):
                item = self.list.currentItem()
                if item:
                    self._activate(item)
                return True
        return super().eventFilter(obj, ev)
