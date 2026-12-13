"""Comparar 2 a 4 elementos en columnas, lado a lado."""
from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QLinearGradient, QPainter
from PySide6.QtWidgets import (
    QCheckBox, QGridLayout, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QVBoxLayout, QWidget,
)

from ..core import repository as repo
from ..core import standing
from ..core.schema import GROUPS, PROP_BY_KEY
from . import settings as st
from . import theme as th
from .element_card import ElementCard

MAX_COMPARE = 4
COL_W = 150     # ancho cómodo por elemento
LABEL_W = 140


class MiniTile(QWidget):
    """Cabecera de columna: casilla con Z, símbolo y masa, y el nombre abajo."""

    def __init__(self, e: dict, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._e = e
        self.setFixedHeight(112)
        self.setMinimumWidth(96)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

    def sizeHint(self) -> QSize:
        return QSize(th.px(COL_W), 112)

    def paintEvent(self, ev) -> None:
        e = self._e
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        cat = th.manager().category_color(e.get("category"))
        side = min(84.0, self.width() - 4.0)
        r = QRectF((self.width() - side) / 2, 0, side, side)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, cat.lighter(115))
        g.setColorAt(1, cat.darker(135))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(r, side * 0.14, side * 0.14)
        fam = self.font().family()

        def font(px, w=QFont.Normal):
            f = QFont(fam)
            f.setPixelSize(round(px))
            f.setWeight(w)
            return f

        p.setPen(th.readable_text(cat))
        p.setFont(font(side * 0.15, QFont.DemiBold))
        p.drawText(r.adjusted(side * 0.08, side * 0.05, 0, 0), Qt.AlignLeft | Qt.AlignTop, str(e["z"]))
        p.setFont(font(side * 0.42, QFont.Bold))
        p.drawText(r, Qt.AlignCenter, e["symbol"])
        p.setFont(font(side * 0.12))
        p.drawText(r.adjusted(0, 0, 0, -side * 0.05), Qt.AlignHCenter | Qt.AlignBottom,
                   repo.format_value("atomic_weight", e.get("atomic_weight"), with_unit=False))
        nf = font(14, QFont.DemiBold)
        p.setFont(nf)
        p.setPen(QColor(th.current().text))
        nr = QRectF(0, r.bottom() + 4, self.width(), 22)
        p.drawText(nr, Qt.AlignCenter, QFontMetricsF(nf).elidedText(e["name"], Qt.ElideRight, nr.width()))
        p.end()


class ScaleBar(QWidget):
    """Barrita que ubica un valor entre el más bajo y el más alto de toda la tabla."""

    def __init__(self, frac: float, best: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._frac = frac
        self._best = best
        self.setFixedSize(th.px(88), 5)

    def paintEvent(self, ev) -> None:
        t = th.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.setPen(Qt.NoPen)
        r = QRectF(self.rect())
        rad = r.height() / 2
        track = QColor(t.border)
        track.setAlpha(110)
        p.setBrush(track)
        p.drawRoundedRect(r, rad, rad)
        # nunca más corta que un punto: el más bajo de la tabla también se tiene que ver
        p.setBrush(QColor(t.accent if self._best else t.text_muted))
        p.drawRoundedRect(QRectF(0, 0, max(r.height(), r.width() * self._frac), r.height()), rad, rad)
        p.end()


class CompareView(QWidget):
    closed = Signal()
    removeRequested = Signal(int)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._zs: list[int] = []
        self._keys: list[str] = []
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)

        top = QWidget()
        tl = QHBoxLayout(top)
        tl.setContentsMargins(16, 12, 16, 8)
        title = QLabel("Comparar")
        title.setObjectName("CompareTitle")
        tl.addWidget(title)
        self.hint = QLabel()
        self.hint.setObjectName("Muted")
        tl.addWidget(self.hint, 1)
        close = QPushButton("Salir de comparar")
        close.setToolTip("Esc")
        close.clicked.connect(self.closed)
        tl.addWidget(close)
        lay.addWidget(top)

        opts = QWidget()
        ol = QHBoxLayout(opts)
        ol.setContentsMargins(16, 0, 16, 8)
        ol.setSpacing(14)
        self.only_diff = QCheckBox("Solo diferencias")
        self.only_diff.setToolTip("Escondé las propiedades en las que todos son iguales o no hay datos")
        self.only_diff.setChecked(st.get_bool("compare/only_diff"))
        self.only_diff.toggled.connect(self._on_only_diff)
        ol.addWidget(self.only_diff)
        self.note = QLabel()
        self.note.setObjectName("Muted")
        ol.addWidget(self.note, 1)
        lay.addWidget(opts)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.body = QWidget()
        self.body.setObjectName("CompareBody")
        self.scroll.setWidget(self.body)
        lay.addWidget(self.scroll, 1)

    @staticmethod
    def preferred_width(n: int) -> int:
        return 16 * 2 + th.px(LABEL_W) + n * (th.px(COL_W) + 12) + 14

    def set_data(self, zs: list[int], keys: list[str]) -> None:
        self._zs, self._keys = list(zs), list(keys)
        n = len(zs)
        self.hint.setText(f"  {n} elementos · Ctrl+clic en la tabla para sumar o quitar (máx. {MAX_COMPARE})")
        self._rebuild()

    def _on_only_diff(self, on: bool) -> None:
        st.put("compare/only_diff", on)
        self._rebuild()

    @staticmethod
    def _value_cell(key: str, value, best: bool) -> QWidget:
        """Valor y, si es una magnitud, su barrita con el puesto entre todos los elementos."""
        val = QLabel(ElementCard._display(key, value))
        val.setObjectName("CompareBest" if best else "PropValue")
        val.setWordWrap(True)
        val.setTextInteractionFlags(Qt.TextSelectableByMouse)
        val.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
        frac = standing.position(key, value) if standing.comparable(key) else None
        if frac is None:
            return val
        place, total = standing.rank(key, value)
        puesto = "El valor más alto" if place == 1 else f"{place}.º valor más alto"
        tip = f"{puesto} de los {total} elementos con dato"
        if best:
            tip = f"El más alto de esta comparación\n{tip}"
        if standing.suggest_log(key):
            tip += "\nBarra en escala logarítmica"
        box = QWidget()
        box.setToolTip(tip)
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 3)
        bl.setSpacing(2)
        bl.addWidget(val)
        bl.addWidget(ScaleBar(frac, best), 0, Qt.AlignHCenter)
        return box

    def _rebuild(self) -> None:
        old = self.body.layout()
        if old is not None:
            QWidget().setLayout(old)
        grid = QGridLayout(self.body)
        grid.setContentsMargins(16, 4, 16, 16)
        grid.setHorizontalSpacing(12)
        grid.setVerticalSpacing(5)
        els = [repo.by_z(z) for z in self._zs]
        grid.setColumnStretch(0, 0)
        for c, e in enumerate(els, start=1):
            grid.setColumnStretch(c, 1)
            box = QWidget()
            bl = QVBoxLayout(box)
            bl.setContentsMargins(0, 0, 0, 0)
            bl.setSpacing(2)
            bl.addWidget(MiniTile(e))
            rm = QPushButton("Quitar")
            rm.setToolTip(f"Quitar {e['name']} de la comparación")
            rm.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
            rm.clicked.connect(lambda _=False, z=e["z"]: self.removeRequested.emit(z))
            bl.addWidget(rm, 0, Qt.AlignHCenter)
            grid.addWidget(box, 0, c)

        row = 1
        shown = [k for k in self._keys if not self.only_diff.isChecked() or standing.differs(k, els)]
        hidden = len(self._keys) - len(shown)
        if hidden:
            self.note.setText(f"{hidden} {'propiedad' if hidden == 1 else 'propiedades'} sin diferencias, sin mostrar")
        else:
            self.note.setText("Barra: lugar entre todos los elementos")
        by_group: dict[str, list[str]] = {}
        for k in shown:
            by_group.setdefault(PROP_BY_KEY[k].group, []).append(k)
        for gk, glabel in GROUPS.items():
            keys = by_group.get(gk)
            if not keys:
                continue
            t = QLabel(glabel.upper())
            t.setObjectName("GroupTitle")
            grid.addWidget(t, row, 0, 1, len(els) + 1)
            row += 1
            for k in keys:
                lab = QLabel(PROP_BY_KEY[k].label)
                lab.setObjectName("PropLabel")
                lab.setWordWrap(True)
                lab.setFixedWidth(th.px(LABEL_W))
                grid.addWidget(lab, row, 0, Qt.AlignTop)
                vals = [e.get(k) for e in els]
                best = None
                nums = [v for v in vals if standing.is_number(v)]
                if standing.comparable(k) and len(nums) >= 2 and max(nums) != min(nums):
                    best = max(nums)
                for c, v in enumerate(vals, start=1):
                    grid.addWidget(self._value_cell(k, v, best is not None and v == best), row, c, Qt.AlignTop)
                row += 1
        grid.setRowStretch(row, 1)
