"""Pestaña Cadenas: la cadena de decaimiento dibujada sobre la carta de nucleidos (N–Z)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPainterPath, QPen, QPolygonF
from PySide6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QTextBrowser, QVBoxLayout, QWidget,
)

from ...core import decay as dk
from .. import theme as th
from .common import member_color, rad_color, ui_font

PRESETS = (
    ("92-238", "Serie del uranio", "²³⁸U → ²⁰⁶Pb"),
    ("92-235", "Serie del actinio", "²³⁵U → ²⁰⁷Pb"),
    ("90-232", "Serie del torio", "²³²Th → ²⁰⁸Pb"),
    ("93-237", "Serie del neptunio", "²³⁷Np → ²⁰⁵Tl"),
    ("86-222", "Radón", "²²²Rn → ²⁰⁶Pb"),
    ("6-14", "Carbono-14", "¹⁴C → ¹⁴N"),
)


class NuclideChart(QWidget):
    """Carta de nucleidos recortada a la cadena: N en horizontal, Z en vertical.
    Las flechas muestran cada decaimiento (α en diagonal hacia abajo, β⁻ hacia arriba a la izquierda)."""

    picked = Signal(str)        # clave «Z-A» del nucleido cliqueado
    hovered = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(420, 360)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.setMouseTracking(True)
        self.chain: dk.Chain | None = None
        self._bg: dict[tuple[int, int], dk.Nuclide] = {}
        self._hover: str | None = None
        self._cells: dict[str, QRectF] = {}

    def set_chain(self, chain: dk.Chain) -> None:
        self.chain = chain
        ns = [m.n for m in chain.members]
        zs = [m.z for m in chain.members]
        self.nmin, self.nmax = min(ns) - 1, max(ns) + 1
        self.zmin, self.zmax = min(zs) - 1, max(zs) + 1
        self._bg = {(n.n, n.z): n for n in dk.all_nuclides()
                    if self.nmin <= n.n <= self.nmax and self.zmin <= n.z <= self.zmax}
        self.update()

    def _geom(self):
        cols = self.nmax - self.nmin + 1
        rows = self.zmax - self.zmin + 1
        left, top, bottom = 44, 14, 34
        s = min((self.width() - left - 12) / cols, (self.height() - top - bottom) / rows)
        s = max(8.0, min(s, 96.0))
        ox = left + (self.width() - left - 12 - s * cols) / 2
        oy = top + (self.height() - top - bottom - s * rows) / 2
        return s, ox, oy

    def cell(self, n: int, z: int) -> QRectF:
        s, ox, oy = self._geom()
        return QRectF(ox + (n - self.nmin) * s, oy + (self.zmax - z) * s, s, s)

    def mouseMoveEvent(self, ev) -> None:
        key = self._hit(ev.position())
        if key != self._hover:
            self._hover = key
            self.setCursor(Qt.PointingHandCursor if key else Qt.ArrowCursor)
            self.hovered.emit(key or "")
            self.update()

    def mousePressEvent(self, ev) -> None:
        key = self._hit(ev.position())
        if key and ev.button() == Qt.LeftButton:
            self.picked.emit(key)

    def _hit(self, pos: QPointF) -> str | None:
        if self.chain is None:
            return None
        s, ox, oy = self._geom()
        n = self.nmin + int((pos.x() - ox) // s)
        z = self.zmax - int((pos.y() - oy) // s)
        nuc = self._bg.get((n, z))
        return nuc.key if nuc is not None and nuc.radioactive else None

    def paintEvent(self, ev) -> None:
        t = th.current()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        if self.chain is None:
            p.end()
            return
        s, ox, oy = self._geom()
        members = {m.key: i for i, m in enumerate(self.chain.members)}
        # fondo: el resto de los nucleidos de la zona
        p.setFont(ui_font(max(5.5, min(9.0, s / 7))))
        for (n, z), nuc in self._bg.items():
            if nuc.key in members:
                continue
            r = self.cell(n, z).adjusted(1, 1, -1, -1)
            if nuc.stable:
                p.setPen(Qt.NoPen)
                p.setBrush(QColor(t.text_faint))
            else:
                p.setPen(QPen(QColor(t.border), 1))
                p.setBrush(QColor(t.surface_alt))
            p.drawRect(r)
            if s >= 34:
                p.setPen(QColor(t.text_faint) if not nuc.stable else QColor(t.surface))
                p.drawText(r, Qt.AlignCenter, nuc.label)
        # ejes
        p.setFont(ui_font(8))
        p.setPen(QColor(t.text_muted))
        step = 1 if s >= 22 else 2 if s >= 12 else 5
        for z in range(self.zmin, self.zmax + 1):
            if z % step == 0:
                r = self.cell(self.nmin, z)
                sym = dk.nuclide(z, 2 * z) or next((x for x in self._bg.values() if x.z == z), None)
                name = sym.symbol if sym else ""
                p.drawText(QRectF(r.left() - 42, r.top(), 38, r.height()), Qt.AlignRight | Qt.AlignVCenter,
                           f"{name} {z}")
        for n in range(self.nmin, self.nmax + 1):
            if n % step == 0:
                r = self.cell(n, self.zmin)
                p.drawText(QRectF(r.left() - 10, r.bottom() + 2, r.width() + 20, 14), Qt.AlignHCenter, str(n))
        p.setPen(QColor(t.text_faint))
        p.drawText(QRectF(0, self.height() - 16, self.width(), 14), Qt.AlignHCenter,
                   "neutrones (N) →     ·     ↑ protones (Z)")
        # flechas
        for pi, ci, mode in self.chain.edges:
            a, b = self.chain.members[pi], self.chain.members[ci]
            ra, rb = self.cell(a.n, a.z), self.cell(b.n, b.z)
            col = rad_color(mode.radiation)
            width = 1.2 + 2.4 * min(1.0, mode.fraction ** 0.5)
            self._arrow(p, ra.center(), rb.center(), s * 0.42, col, width, mode.short, mode.fraction)
        # casillas de la cadena
        self._cells = {}
        for i, m in enumerate(self.chain.members):
            r = self.cell(m.n, m.z).adjusted(1.5, 1.5, -1.5, -1.5)
            self._cells[m.key] = r
            col = member_color(i, m)
            p.setPen(QPen(QColor(t.accent), 3) if m.key == self._hover or i == 0 else QPen(col.darker(130), 1))
            p.setBrush(col)
            p.drawRoundedRect(r, 4, 4)
            txt = th.readable_text(col)
            p.setPen(txt)
            if s >= 40:
                p.setFont(ui_font(max(7.0, min(11.0, s / 6.5)), True))
                p.drawText(r.adjusted(0, 2, 0, -r.height() * 0.45), Qt.AlignCenter, m.label)
                p.setFont(ui_font(max(6.0, min(8.5, s / 9))))
                hl = dk.format_duration(m.half_life) if m.radioactive else "estable"
                p.drawText(r.adjusted(2, r.height() * 0.48, -2, -2), Qt.AlignHCenter | Qt.AlignTop | Qt.TextWordWrap, hl)
            else:
                p.setFont(ui_font(max(5.5, s / 5), True))
                p.drawText(r, Qt.AlignCenter, m.symbol)
        p.end()

    def _arrow(self, p: QPainter, a: QPointF, b: QPointF, inset: float, col: QColor, width: float,
               label: str, frac: float) -> None:
        d = b - a
        length = (d.x() ** 2 + d.y() ** 2) ** 0.5
        if length < 1:
            return
        u = QPointF(d.x() / length, d.y() / length)
        a2 = a + u * inset
        b2 = b - u * inset
        p.setPen(QPen(col, width, Qt.SolidLine, Qt.RoundCap))
        p.drawLine(a2, b2)
        head = 6 + width * 1.5
        nrm = QPointF(-u.y(), u.x())
        poly = QPolygonF([b2, b2 - u * head + nrm * head * 0.55, b2 - u * head - nrm * head * 0.55])
        p.setPen(Qt.NoPen)
        p.setBrush(col)
        p.drawPolygon(poly)
        mid = (a2 + b2) / 2 + nrm * 9
        p.setFont(ui_font(8.5, True))
        p.setPen(col)
        txt = label if frac > 0.995 else f"{label} {round(frac * 100, 1) if frac >= 0.01 else '<1'}%".replace(".", ",")
        p.drawText(QRectF(mid.x() - 40, mid.y() - 9, 80, 18), Qt.AlignCenter, txt)


class ChainTab(QWidget):
    picked = Signal(str)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.chain: dk.Chain | None = None
        root = QHBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(12)
        self.chart = NuclideChart()
        self.chart.picked.connect(self.picked)
        self.chart.hovered.connect(self._show_info)
        root.addWidget(self.chart, 1)

        side = QFrame()
        side.setObjectName("RadioPanel")
        sl = QVBoxLayout(side)
        sl.setContentsMargins(12, 10, 12, 10)
        sl.setSpacing(6)
        cap = QLabel("SERIES RADIACTIVAS")
        cap.setObjectName("RadioCaption")
        sl.addWidget(cap)
        for key, name, formula in PRESETS:
            b = QPushButton(f"{name}   {formula}")
            b.setStyleSheet("text-align: left; padding-left: 10px;")
            b.clicked.connect(lambda _c=False, k=key: self.picked.emit(k))
            sl.addWidget(b)
        cap = QLabel("ESTA CADENA")
        cap.setObjectName("RadioCaption")
        sl.addSpacing(6)
        sl.addWidget(cap)
        self.info = QTextBrowser()
        self.info.setObjectName("RadioText")
        self.info.setOpenLinks(False)
        self.info.anchorClicked.connect(lambda url: self.picked.emit(url.toString()))
        sl.addWidget(self.info, 1)
        hint = QLabel("Un clic en una casilla la elige en Decaimiento. Pensá la cadena como una escalera: cada átomo cambia de identidad hasta llegar a uno estable. Las flechas coral son α (pierde 2 protones y 2 neutrones); las azules, β (un neutrón se vuelve protón).")
        hint.setObjectName("Faint")
        hint.setWordWrap(True)
        sl.addWidget(hint)
        side.setFixedWidth(th.px(320))
        root.addWidget(side)

    def set_nuclide(self, nuc: dk.Nuclide) -> None:
        self.chain = dk.build_chain(nuc)
        self.chart.set_chain(self.chain)
        self._show_info("")

    def _show_info(self, key: str) -> None:
        if self.chain is None:
            return
        t = th.current()
        if key:
            n = dk.nuclide(key)
            modes = "".join(f"<li>{m.long}: {_pct(m.fraction)}"
                            + (f" → {dk.nuclide(m.child).label}" if m.child and dk.nuclide(m.child) else "")
                            + "</li>" for m in n.modes if m.fraction > 0)
            self.info.setHtml(f"<h3 style='margin:0'>{n.long_name} ({n.pretty})</h3>"
                              f"<p>Z = {n.z} · N = {n.n} · A = {n.a}<br>Vida media: "
                              f"<b>{dk.format_duration(n.half_life)}</b></p><ul>{modes}</ul>")
            return
        rows = []
        for i, m in enumerate(self.chain.members):
            col = "#6b7a8f" if not m.radioactive else None
            from .common import member_color
            c = member_color(i, m).name() if col is None else col
            hl = dk.format_duration(m.half_life) if m.radioactive else "estable"
            rows.append(f"<tr><td><span style='color:{c}'>■</span> <a href='{m.key}' "
                        f"style='color:{t.text}; text-decoration:none'><b>{m.label}</b></a></td>"
                        f"<td style='color:{t.text_muted}'>&nbsp;{hl}</td></tr>")
        ends = ", ".join(m.label for m in self.chain.ends())
        self.info.setHtml(f"<p>{len(self.chain.members)} nucleidos · termina en <b>{ends}</b></p>"
                          f"<table cellspacing=2>{''.join(rows)}</table>")


def _pct(f: float) -> str:
    from ...core import repository as repo

    return f"{repo.format_number(f * 100, 2)} %" if f >= 0.0001 else "trazas"
