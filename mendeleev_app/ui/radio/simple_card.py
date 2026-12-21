"""Tarjeta de arriba de cada pestaña: la explicación simple y el desplegable «Ver la física»."""
from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, Signal
from PySide6.QtWidgets import QFrame, QLabel, QScrollArea, QSizePolicy, QVBoxLayout, QWidget

from ...core.explain_radio import RadioText
from .. import settings as st
from .. import theme as th
from .common import RAD_COLORS

PHYS_KEY = "radio/ver_fisica"     # recuerda si abriste el desplegable (vale para todas las pestañas)


class SimpleCard(QFrame):
    toggled = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("RadioPanel")
        self._text: RadioText | None = None
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 8, 14, 9)
        self.label = QLabel()
        self.label.setTextFormat(Qt.RichText)
        self.label.setWordWrap(True)
        self.label.linkActivated.connect(self._on_link)
        lay.addWidget(self.label)
        self.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)

    def set_text(self, text: RadioText) -> None:
        self._text = text
        self.refresh()

    def refresh(self) -> None:
        if self._text is None:
            return
        t = th.current()
        open_ = st.get_bool(PHYS_KEY, False)
        css = "".join(f".{k} {{ color: {c}; }}" for k, c in RAD_COLORS.items())
        arrow = "▾ Ocultar la física" if open_ else "▸ Ver la física"
        parts = [f"<style>{css}</style><p style='margin:0; font-size:{11 * th.text_scale():.1f}pt'>{self._text.simple}</p>",
                 f"<p style='margin:5px 0 0 0'><a href='toggle:fisica' style='color:{t.accent}; "
                 f"text-decoration:none; font-weight:700'>{arrow}</a>"
                 + ("" if open_ else f" <span style='color:{t.text_faint}'>· {self._text.teaser}</span>") + "</p>"]
        if open_:
            parts.append(f"<p style='margin:4px 0 0 0; color:{t.text_muted}'>{self._text.science}</p>")
        self.label.setText("".join(parts))

    def _on_link(self, _url: str) -> None:
        st.put(PHYS_KEY, not st.get_bool(PHYS_KEY, False))
        self.toggled.emit()


class _Page(QScrollArea):
    """Página que se desplaza si no entra a lo alto (ventana baja o física abierta).

    El alto mínimo se calcula para el ancho real: el `widgetResizable` de Qt lo estima con los textos
    angostos y mostraría la barra aunque todo entre.
    """

    def __init__(self, body: QWidget) -> None:
        super().__init__()
        self.setObjectName("RadioPage")
        self.setFrameShape(QFrame.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setStyleSheet("QScrollArea#RadioPage { background: transparent; }")
        self.setWidget(body)
        self.viewport().setAutoFillBackground(False)
        body.setAutoFillBackground(False)
        body.installEventFilter(self)

    def _need(self, width: int) -> int:
        return self.widget().layout().totalMinimumHeightForWidth(width)

    def _fit(self) -> None:
        view = self.maximumViewportSize()
        width = view.width()
        if self._need(width) > view.height():
            width -= self.verticalScrollBar().sizeHint().width()
        self.widget().resize(width, max(view.height(), self._need(width)))

    def resizeEvent(self, ev) -> None:
        super().resizeEvent(ev)
        self._fit()

    def eventFilter(self, obj, ev) -> bool:
        if obj is self.widget() and ev.type() == QEvent.LayoutRequest:
            self._fit()
        return super().eventFilter(obj, ev)


def with_card(card: SimpleCard, page: QWidget) -> QWidget:
    """La tarjeta arriba y la pestaña de siempre abajo, alineadas con sus márgenes."""
    w = QWidget()
    lay = QVBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(0)
    top = QVBoxLayout()
    top.setContentsMargins(12, 12, 12, 0)
    top.addWidget(card)
    lay.addLayout(top)
    lay.addWidget(page, 1)
    return _Page(w)
