"""Ventana del laboratorio: estante de reactivos, matraz con condiciones, ficha del resultado y cuaderno."""
from __future__ import annotations

import json
import time

from PySide6.QtCore import QByteArray, QLocale, QSize, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QIcon, QKeySequence, QPainter, QPixmap, QShortcut
from PySide6.QtWidgets import (
    QCheckBox, QDialog, QDoubleSpinBox, QFrame, QHBoxLayout, QLabel, QLineEdit, QListWidget, QListWidgetItem,
    QPushButton, QSizePolicy, QTabWidget, QTextBrowser, QToolButton, QVBoxLayout, QWidget,
)

from ...core import chem
from ...core import explain
from ...core import lab
from ...core import repository as repo
from .. import settings as st
from .. import theme as th
from ..element_card import fold
from .flask import FlaskView, Item, state_of

MIME = "application/x-mendeleev-z"
MAX_REAGENTS = 4
HISTORY_KEY = "lab/cuaderno"
HISTORY_MAX = 60
CHEM_KEY = "lab/ver_quimica"   # el desplegable «Ver la química» recuerda si lo abriste
COMMON = ("H", "C", "N", "O", "Na", "Mg", "Al", "S", "Cl", "K", "Ca", "Fe", "Cu", "Zn", "Ag", "I")
DANGER = ("Riesgo bajo", "Cuidado", "Peligroso", "Muy peligroso")
AR = QLocale(QLocale.Spanish, QLocale.Argentina)


def reagent_color(r: lab.Reagent) -> QColor:
    if r.color:
        return QColor(r.color)
    return th.manager().category_color(r.category)


def _swatch(r: lab.Reagent, size: int = 14) -> QIcon:
    pm = QPixmap(size, size)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
    p.setBrush(reagent_color(r))
    if r.is_element:
        p.drawRoundedRect(1, 1, size - 2, size - 2, 3, 3)
    else:
        p.drawEllipse(1, 1, size - 2, size - 2)
    p.end()
    return QIcon(pm)


def num(v: float, decimals: int = 0) -> str:
    """Número con formato argentino y signo menos tipográfico."""
    return repo.format_number(v, decimals).replace("-", "−")


def stepper(spin: QDoubleSpinBox) -> QWidget:
    """La caja numérica con botones − y + propios (las flechas de Qt con estilo salen como cajas vacías)."""
    spin.setButtonSymbols(QDoubleSpinBox.NoButtons)
    w = QWidget()
    lay = QHBoxLayout(w)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(2)
    for text, step in (("−", -1), ("+", 1)):
        b = QToolButton()
        b.setObjectName("LabStep")
        b.setText(text)
        b.setFocusPolicy(Qt.NoFocus)
        b.setAutoRepeat(True)
        b.clicked.connect(lambda _c=False, k=step: spin.stepBy(k))
        if step < 0:
            lay.addWidget(b)
            lay.addWidget(spin)
        else:
            lay.addWidget(b)
    return w


def mix_label(ids: list[str]) -> str:
    out = []
    for rid in ids:
        r = lab.reagent(rid)
        out.append(chem.pretty(r.formula) if r else rid)
    return " + ".join(out)


class ReagentChip(QFrame):
    """Un reactivo en la mesa: color, nombre, cantidad (mol) y quitar."""

    removed = Signal(str)
    changed = Signal()

    def __init__(self, r: lab.Reagent, qty: float = 1.0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.r = r
        self.setObjectName("LabChip")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(8, 5, 4, 5)
        lay.setSpacing(7)
        col = reagent_color(r)
        tile = QLabel(chem.pretty(r.formula))
        tile.setAlignment(Qt.AlignCenter)
        tile.setMinimumWidth(max(th.px(40), tile.sizeHint().width() + 14))
        tile.setStyleSheet(f"background: {col.name()}; color: {th.readable_text(col).name()}; border-radius: 6px;"
                           f" padding: 3px 6px; font-weight: 700;")
        lay.addWidget(tile)
        name = QLabel(r.name.split(" (")[0])
        name.setObjectName("LabChipName")
        name.setToolTip(r.note or r.name)
        lay.addWidget(name, 1)
        self.qty = QDoubleSpinBox()
        self.qty.setLocale(AR)
        self.qty.setRange(0.05, 100)
        self.qty.setDecimals(2)
        self.qty.setSingleStep(0.5)
        self.qty.setSuffix(" mol")
        self.qty.setValue(qty)
        self.qty.setToolTip(f"Cantidad, en moles de {chem.pretty(r.formula)}")
        self.qty.valueChanged.connect(lambda _v: self.changed.emit())
        lay.addWidget(stepper(self.qty))
        x = QToolButton()
        x.setObjectName("LabChipX")
        x.setText("✕")
        x.setToolTip("Sacar del recipiente")
        x.setCursor(Qt.PointingHandCursor)
        x.clicked.connect(lambda: self.removed.emit(r.id))
        lay.addWidget(x)


class LabWindow(QDialog):
    closed = Signal()

    def __init__(self, main: QWidget | None = None) -> None:
        super().__init__(main, Qt.Window)
        self.main = main
        self.setObjectName("LabWindow")
        self.setWindowTitle("Laboratorio · Mendeleev")
        self.setMinimumSize(1000, 640)
        self.setAcceptDrops(True)
        self._chips: list[ReagentChip] = []
        self._last: lab.Outcome | None = None
        self._out_ids: list[str] = []

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(10)
        head = QHBoxLayout()
        title = QLabel("Laboratorio")
        title.setObjectName("LabTitle")
        sub = QLabel("Mezclá elementos y compuestos, elegí las condiciones y mirá qué pasa · simulación educativa")
        sub.setObjectName("Muted")
        head.addWidget(title)
        head.addSpacing(10)
        head.addWidget(sub, 1, Qt.AlignBottom)
        root.addLayout(head)

        body = QHBoxLayout()
        body.setSpacing(12)
        root.addLayout(body, 1)

        # ---- estante
        shelf = QFrame()
        shelf.setObjectName("LabPanel")
        sl = QVBoxLayout(shelf)
        sl.setContentsMargins(12, 12, 12, 12)
        sl.setSpacing(8)
        cap = QLabel("ESTANTE")
        cap.setObjectName("LabCaption")
        sl.addWidget(cap)
        self.find = QLineEdit(placeholderText="Buscá un elemento o compuesto…")
        self.find.textChanged.connect(self._refresh_shelf)
        self.find.returnPressed.connect(self._add_current)
        sl.addWidget(self.find)
        self.shelf = QListWidget()
        self.shelf.setObjectName("LabShelf")
        self.shelf.setIconSize(QSize(14, 14))
        self.shelf.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.shelf.setTextElideMode(Qt.ElideRight)
        self.shelf.itemClicked.connect(lambda it: self._add_item(it))
        self.shelf.itemActivated.connect(lambda it: self._add_item(it))
        sl.addWidget(self.shelf, 1)
        self.add_sel = QPushButton()
        self.add_sel.clicked.connect(self._add_selected)
        sl.addWidget(self.add_sel)
        tip = QLabel("Un clic suma al recipiente. También podés arrastrar casillas desde la tabla.")
        tip.setObjectName("Faint")
        tip.setWordWrap(True)
        sl.addWidget(tip)
        shelf.setFixedWidth(th.px(250))
        body.addWidget(shelf)

        # ---- mesa
        bench = QFrame()
        bench.setObjectName("LabBench")
        bl = QVBoxLayout(bench)
        bl.setContentsMargins(14, 10, 14, 12)
        bl.setSpacing(8)
        self.flask = FlaskView()
        self.flask.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        bl.addWidget(self.flask, 1)
        self.status = QLabel()
        self.status.setObjectName("LabStatus")
        self.status.setAlignment(Qt.AlignCenter)
        self.status.setWordWrap(True)
        bl.addWidget(self.status)
        self.chips_box = QVBoxLayout()
        self.chips_box.setSpacing(5)
        bl.addLayout(self.chips_box)

        cond = QHBoxLayout()
        cond.setSpacing(8)
        tl = QLabel("Temperatura")
        tl.setObjectName("Muted")
        cond.addWidget(tl)
        self.temp = QDoubleSpinBox()
        self.temp.setLocale(AR)
        self.temp.setRange(-200, 3500)
        self.temp.setDecimals(0)
        self.temp.setSingleStep(25)
        self.temp.setSuffix(" °C")
        self.temp.setValue(25)
        self.temp.setToolTip("Temperatura de la mezcla")
        self.temp.setMinimumWidth(th.px(84))
        cond.addWidget(stepper(self.temp))
        for v, tipt in ((25, "Ambiente"), (300, "Mechero"), (1000, "Horno"), (2000, "Arco eléctrico")):
            text = f"{num(v)} °C"
            b = QPushButton(text)
            b.setObjectName("TempPreset")
            b.setToolTip(tipt)
            b.setFocusPolicy(Qt.NoFocus)
            b.clicked.connect(lambda _c=False, v=v: self.temp.setValue(v))
            cond.addWidget(b)
        cond.addStretch(1)
        bl.addLayout(cond)
        cond = QHBoxLayout()
        cond.setSpacing(8)
        pl = QLabel("Presión")
        pl.setObjectName("Muted")
        cond.addWidget(pl)
        self.press = QDoubleSpinBox()
        self.press.setLocale(AR)
        self.press.setRange(0.1, 500)
        self.press.setDecimals(1)
        self.press.setSingleStep(10)
        self.press.setSuffix(" atm")
        self.press.setValue(1)
        self.press.setToolTip("Presión del recipiente")
        self.press.setMinimumWidth(th.px(84))
        cond.addWidget(stepper(self.press))
        cond.addSpacing(16)
        self.cat = QCheckBox("Catalizador")
        self.cat.setToolTip("Agrega el catalizador que necesite la reacción (no se gasta)")
        self.spark = QCheckBox("Chispa")
        self.spark.setToolTip("Encender la mezcla con una chispa o una llama")
        cond.addWidget(self.cat)
        cond.addWidget(self.spark)
        cond.addStretch(1)
        bl.addLayout(cond)

        acts = QHBoxLayout()
        self.just = QPushButton("Proporciones justas")
        self.just.setToolTip("Ajusta las cantidades a la ecuación balanceada (sin que sobre nada)")
        self.just.clicked.connect(self._fit_amounts)
        clear = QPushButton("Vaciar")
        clear.clicked.connect(self.clear_mix)
        acts.addWidget(self.just)
        acts.addWidget(clear)
        acts.addStretch(1)
        self.go = QPushButton("Mezclar")
        self.go.setObjectName("Primary")
        self.go.setMinimumWidth(th.px(150))
        self.go.setMinimumHeight(th.px(34))
        self.go.setToolTip("Mezclar con estas condiciones (Ctrl+Enter)")
        self.go.clicked.connect(self.run)
        acts.addWidget(self.go)
        bl.addLayout(acts)
        body.addWidget(bench, 1)

        # ---- ficha + cuaderno
        self.tabs = QTabWidget()
        self.tabs.setObjectName("LabTabs")
        self.card = QTextBrowser()
        self.card.setObjectName("LabCard")
        self.card.setOpenLinks(False)
        self.card.anchorClicked.connect(self._on_link)
        self.tabs.addTab(self.card, "Resultado")
        book = QWidget()
        bkl = QVBoxLayout(book)
        bkl.setContentsMargins(6, 8, 6, 6)
        self.book = QListWidget()
        self.book.setObjectName("LabBook")
        self.book.setWordWrap(True)
        self.book.itemClicked.connect(self._replay)
        bkl.addWidget(self.book, 1)
        brow = QHBoxLayout()
        hint = QLabel("Un clic vuelve a cargar el experimento.")
        hint.setObjectName("Faint")
        brow.addWidget(hint, 1)
        wipe = QPushButton("Borrar cuaderno")
        wipe.clicked.connect(self._wipe_book)
        brow.addWidget(wipe)
        bkl.addLayout(brow)
        self.tabs.addTab(book, "Cuaderno")
        self.tabs.setFixedWidth(th.px(360))
        body.addWidget(self.tabs)

        QShortcut(QKeySequence("Ctrl+Return"), self, activated=self.run)
        QShortcut(QKeySequence("Ctrl+Enter"), self, activated=self.run)
        th.manager().changed.connect(self._restyle)
        self._restyle()
        self._refresh_shelf("")
        self._refresh_book()
        self._sync()
        self._welcome()
        geo = st.store().value("lab/geometry")
        if isinstance(geo, QByteArray) and not geo.isEmpty():
            self.restoreGeometry(geo)
        else:
            self.resize(1320, 800)

    # ------------------------------------------------------------ estilo
    def _restyle(self, *_a) -> None:
        t = th.current()
        display = f"font-family: '{t.display_family}';" if t.display_family else "font-weight: 700;"
        self.setStyleSheet(th.qss(f"""
QDialog#LabWindow {{ background: {t.window}; }}
QLabel#LabTitle {{ font-size: 24pt; color: {t.text}; {display} }}
QFrame#LabPanel, QFrame#LabBench {{ background: {t.surface}; border: 1px solid {t.border}; border-radius: 12px; }}
QLabel#LabCaption {{ color: {t.accent}; font-weight: 700; font-size: 9pt; letter-spacing: 1.5px; }}
QFrame#LabChip {{ background: {t.surface_alt}; border: 1px solid {t.border}; border-radius: 9px; }}
QLabel#LabChipName {{ font-weight: 600; }}
QToolButton#LabChipX {{ background: transparent; border: none; color: {t.text_muted}; padding: 2px 6px; }}
QToolButton#LabChipX:hover {{ color: {t.danger}; }}
QLabel#LabStatus {{ color: {t.text_muted}; font-size: 10.5pt; }}
QTextBrowser#LabCard {{ background: {t.surface}; border: none; padding: 6px; }}
QTabWidget#LabTabs::pane {{ border: 1px solid {t.border}; border-radius: 10px; background: {t.surface}; }}
QListWidget#LabShelf, QListWidget#LabBook {{ border: none; background: transparent; }}
QDoubleSpinBox {{ min-width: 74px; }}
QToolButton#LabStep {{ padding: 0; min-width: 22px; max-width: 22px; min-height: 22px; font-weight: 700; }}
"""))
        self.flask.update()
        self._icon_go()
        self._refresh_shelf(self.find.text())
        if self._last is not None:
            self._render(self._last)
        else:
            self._welcome()

    def _icon_go(self) -> None:
        """Ícono del matraz a pluma, en tinta clara sobre el botón rojo."""
        pm = th.asset("icono_matraz.png")
        if pm.isNull():
            return
        light = QPixmap(pm.size())
        light.fill(Qt.transparent)
        p = QPainter(light)
        p.drawPixmap(0, 0, pm)
        p.setCompositionMode(QPainter.CompositionMode_SourceIn)
        p.fillRect(light.rect(), QColor(th.current().accent_text))
        p.end()
        self.go.setIcon(QIcon(light))
        self.go.setIconSize(QSize(th.px(20), th.px(20)))

    # ------------------------------------------------------------ estante
    def _refresh_shelf(self, text: str) -> None:
        from ...core.finder import search

        self.shelf.clear()
        q = fold(text.strip())

        def header(label: str) -> None:
            it = QListWidgetItem(label)
            it.setFlags(Qt.NoItemFlags)
            f = it.font()
            f.setBold(True)
            it.setFont(f)
            it.setForeground(QColor(th.current().accent))
            self.shelf.addItem(it)

        def add(r: lab.Reagent) -> None:
            text_ = f"{chem.pretty(r.formula) if not r.is_element else r.id:<5}  {r.name}"
            it = QListWidgetItem(_swatch(r), text_)
            it.setData(Qt.UserRole, r.id)
            it.setToolTip(r.note or r.name)
            self.shelf.addItem(it)

        comps = [c for c in lab.compounds() if not q or q in fold(c.name) or fold(c.id).startswith(q)]
        if q:
            els = [lab.reagent(e["symbol"]) for e in search(text, limit=12)]
            els = [r for r in els if r]
            if els:
                header("Elementos")
                for r in els:
                    add(r)
            if comps:
                header("Compuestos")
                for r in comps:
                    add(r)
            if not els and not comps:
                header("Sin resultados")
            elif self.shelf.count() > 1:
                self.shelf.setCurrentRow(1)
            return
        header("Compuestos comunes")
        for r in comps:
            add(r)
        header("Elementos más usados")
        for s in COMMON:
            add(lab.reagent(s))

    def _add_current(self) -> None:
        it = self.shelf.currentItem()
        if it and it.data(Qt.UserRole):
            self._add_item(it)

    def _add_item(self, it: QListWidgetItem) -> None:
        rid = it.data(Qt.UserRole)
        if rid:
            self.add_reagent(rid)

    def _add_selected(self) -> None:
        z = self.main.table.selected() if self.main is not None else 0
        if z:
            self.add_reagent(repo.by_z(z)["symbol"])

    def update_selected(self, z: int) -> None:
        e = repo.by_z(z) if z else None
        self.add_sel.setToolTip("Suma el elemento elegido en la tabla periódica")
        self.add_sel.setText(f"＋  Sumar {e['name'].lower()} (de la tabla)" if e else "＋  Sumar el elegido")
        self.add_sel.setEnabled(bool(e))

    # ------------------------------------------------------------- mezcla
    def ids(self) -> list[str]:
        return [c.r.id for c in self._chips]

    def add_reagent(self, rid: str, qty: float = 1.0) -> None:
        r = lab.reagent(rid)
        if r is None:
            return
        if rid in self.ids():
            self.status.setText(f"{r.name} ya está en el recipiente: cambiá la cantidad.")
            return
        if len(self._chips) >= MAX_REAGENTS:
            self.status.setText(f"Entran hasta {MAX_REAGENTS} reactivos en el recipiente.")
            return
        chip = ReagentChip(r, qty)
        chip.removed.connect(self.remove_reagent)
        chip.changed.connect(self._sync)
        self._chips.append(chip)
        self.chips_box.addWidget(chip)
        self._sync()

    def remove_reagent(self, rid: str) -> None:
        for c in list(self._chips):
            if c.r.id == rid:
                self._chips.remove(c)
                c.deleteLater()
        self._sync()

    def clear_mix(self) -> None:
        for c in self._chips:
            c.deleteLater()
        self._chips.clear()
        self._last = None
        self._sync()
        self._welcome()

    def _sync(self) -> None:
        items = [Item(reagent_color(c.r), state_of(c.r.state), c.r.id) for c in self._chips]
        self.flask.set_items(items, mix_label(self.ids()))
        n = len(self._chips)
        self.go.setEnabled(n > 0)
        self.just.setEnabled(n > 1)
        if n == 0:
            self.status.setText("El recipiente está vacío: sumá reactivos desde el estante.")
        elif n == 1:
            self.status.setText("Sumá otro reactivo para mezclar.")
        else:
            self.status.setText("Listo para mezclar.")

    def _cond(self) -> lab.Conditions:
        return lab.Conditions(self.temp.value(), self.press.value(), self.cat.isChecked(), self.spark.isChecked())

    def _fit_amounts(self) -> None:
        out = lab.react([(c.r.id, c.qty.value()) for c in self._chips], self._cond())
        if not out.left:
            self.status.setText("Para esta mezcla no hay una ecuación para ajustar.")
            return
        rev = {v: k for k, v in lab.species().items()}
        coef = {rev.get(f, f): k for k, f in out.left}
        for c in self._chips:
            if c.r.id in coef:
                c.qty.blockSignals(True)
                c.qty.setValue(coef[c.r.id])
                c.qty.blockSignals(False)
        self.status.setText("Cantidades ajustadas a la ecuación balanceada.")

    def run(self) -> None:
        if not self._chips:
            return
        mix = [(c.r.id, c.qty.value()) for c in self._chips]
        cond = self._cond()
        out = lab.react(mix, cond)
        self._last = out
        self._out_ids = [rid for rid, _q in mix]
        fizzle = not out.reacts or bool(out.missing)
        final_state = state_of(out.state25) if out.final else "gas"
        label = chem.pretty(out.formula) if out.reacts and not fizzle and out.formula else mix_label(self.ids())
        self.flask.play(out.anim, out.color, out.final, final_state, label, fizzle=fizzle)
        if out.missing:
            msg = "Todavía no pasa nada: en la ficha dice qué le falta."
        elif not out.reacts:
            msg = out.title
        elif out.anim == "lento":
            msg = f"{out.title} · animación acelerada: en la realidad tarda mucho más"
        else:
            msg = out.title
        self.status.setText(msg)
        self._render(out)
        self.tabs.setCurrentIndex(0)
        self._log(mix, cond, out)

    # ------------------------------------------------------------- ficha
    def _welcome(self) -> None:
        t = th.current()
        ideas = "".join(f"<li><a href='mix:{','.join(m)}' style='color:{t.accent}'>{mix_label(m)}</a></li>"
                        for m in (["Na", "Cl"], ["H", "O"], ["NaHCO3", "CH3COOH"], ["Cu", "AgNO3"], ["Fe", "CuSO4"],
                                  ["K", "H2O"], ["N", "H"], ["CH4", "O"]))
        self.card.setHtml(f"""
<div style='color:{t.text}'>
<p style='font-size:15pt; font-weight:700; margin:4px 0'>¿Qué pasa si…?</p>
<p style='color:{t.text_muted}'>Elegí reactivos del estante (o arrastralos desde la tabla), ajustá la temperatura,
la presión, el catalizador o la chispa, y apretá <b>Mezclar</b>.</p>
<p style='color:{t.text_muted}'>Las reacciones del <b>catálogo</b> son reales y verificadas. Las demás mezclas de dos
elementos se <b>estiman</b> con reglas simples (estados de oxidación y electronegatividad).</p>
<p style='font-weight:700; margin-top:12px'>Para empezar</p><ul>{ideas}</ul>
<p style='color:{t.text_faint}; font-size:9pt'>Simulación educativa. Muchas de estas reacciones son peligrosas:
no las repitas sin un laboratorio y supervisión.</p></div>""")

    def _render(self, out: lab.Outcome) -> None:
        t = th.current()
        c = self._cond()
        muted, faint, accent = t.text_muted, t.text_faint, t.accent
        parts = [f"<div style='color:{t.text}'>"]
        badge = ("<span style='color:{c}; border:1px solid {c}; padding:1px 6px'>&nbsp;{txt}&nbsp;</span>")
        tag = badge.format(c=muted, txt="estimada") if out.estimated else badge.format(c=accent, txt="del catálogo")
        if out.reacts and not out.missing:
            parts.append(f"<p style='font-size:17pt; font-weight:700; margin:2px 0'>{out.title}</p>")
            if out.formula:
                parts.append(f"<p style='font-size:14pt; margin:0'>{chem.pretty(out.formula)}"
                             f"&nbsp;&nbsp;<span style='font-size:9pt'>{tag}</span></p>")
        else:
            head = "Todavía no reacciona" if out.missing else out.title
            parts.append(f"<p style='font-size:17pt; font-weight:700; margin:2px 0'>{head}</p>")
            if out.missing:
                parts.append(f"<p style='color:{accent}'>{out.missing}</p>")
        simple = explain.explain(self._out_ids, out)
        said = [f"<b>{simple.what}</b>", simple.why]
        said += [x for x in (simple.see, simple.energy) if x and out.reacts and not out.missing]
        parts.append(f"<p style='font-size:11.5pt; margin-top:10px'>{'<br>'.join(said[:2])}</p>")
        if len(said) > 2:
            parts.append(f"<p style='margin-top:6px'><b>Qué ves.</b> {' '.join(said[2:])}</p>")
        if out.uses and out.reacts:
            parts.append(f"<p style='margin-top:8px'><b>Para qué sirve.</b> {out.uses}</p>")
        if out.note and not out.estimated:
            parts.append(f"<p style='margin-top:8px'><i>{out.note}</i></p>")
        science = self._science(out, c, muted)
        if science:
            open_ = st.get_bool(CHEM_KEY, False)
            arrow = "▾ Ocultar la química" if open_ else "▸ Ver la química"
            parts.append(f"<p style='margin-top:12px'><a href='toggle:quimica' style='color:{accent}; "
                         f"text-decoration:none; font-weight:700'>{arrow}</a>"
                         + ("" if open_ else f" <span style='color:{faint}'>· ecuación, energía y "
                            "cantidades</span>") + "</p>")
            if open_:
                bg = th.mix(QColor(accent), QColor(t.surface), 0.93).name()
                parts.append(f"<table width='100%' cellpadding='8' style='background:{bg}'><tr><td>"
                             f"{science}</td></tr></table>")
        if out.danger or out.warning:
            dcol = t.danger if out.danger >= 2 else accent
            bg = th.mix(QColor(dcol), QColor(t.surface), 0.86).name()
            parts.append(f"<table width='100%' cellpadding='8' style='margin-top:10px; background:{bg}'><tr><td>"
                         f"<b style='color:{dcol}'>⚠ {DANGER[out.danger]}</b><br>{out.warning or ''}</td></tr></table>")
        if out.ideas:
            ideas = "".join(f"<li><a href='mix:{','.join(m)}' style='color:{accent}'>{mix_label(m)}</a></li>"
                            for m in out.ideas)
            parts.append(f"<p style='font-weight:700; margin-top:12px'>Ideas para probar</p><ul>{ideas}</ul>")
        parts.append(f"<p style='color:{faint}; font-size:9pt; margin-top:12px'>Simulación educativa: no la repitas "
                     "sin un laboratorio y supervisión.</p></div>")
        self.card.setHtml("".join(parts))

    def _science(self, out: lab.Outcome, c: lab.Conditions, muted: str) -> str:
        """Lo técnico de la ficha, para el desplegable «Ver la química»."""
        parts = []
        if out.equation:
            parts.append(f"<p style='font-size:12.5pt; margin:0 0 2px 0'><b>{out.equation}</b></p>")
        if out.kind:
            parts.append(f"<p style='color:{muted}; margin:0'>{out.kind}</p>")
        rows = []
        if out.dh is not None and out.reacts:
            if out.dh < 0:
                rows.append(("Energía", f"Exotérmica: libera {num(abs(out.dh), 1)} kJ"))
            else:
                rows.append(("Energía", f"Endotérmica: absorbe {num(out.dh, 1)} kJ"))
        if out.reacts and not out.missing:
            if out.heat_kj is not None:
                verb = "se liberan" if out.heat_kj < 0 else "se absorben"
                rows.append(("Con estas cantidades", f"{verb} {num(abs(out.heat_kj), 1)} kJ"))
            if out.limiting:
                rows.append(("", out.limiting))
            for a in out.amounts:
                rows.append(("", a))
            st_t = out.state_at(c.temp_c)
            if out.state25:
                rows.append(("Estado a 25 °C", out.state25))
            if st_t and abs(c.temp_c - 25) > 1:
                rows.append((f"A {num(c.temp_c, 0)} °C", st_t))
            if out.melt is not None:
                pts = f"funde a {num(out.melt, 1)} °C"
                if out.boil is not None and out.boil != out.melt:
                    pts += f", hierve a {num(out.boil, 1)} °C"
                elif out.boil == out.melt:
                    pts = f"sublima a {num(out.melt, 1)} °C"
                rows.append(("Producto", pts))
        if rows:
            parts.append("<table cellspacing='0' cellpadding='3' style='margin-top:8px'>")
            for k, v in rows:
                parts.append(f"<tr><td style='color:{muted}; padding-right:10px'>{k}</td><td>{v}</td></tr>")
            parts.append("</table>")
        if out.note and out.estimated:
            parts.append(f"<p style='margin-top:8px'><i>{out.note}</i></p>")
        return "".join(parts)

    def _on_link(self, url: QUrl) -> None:
        s = url.toString()
        if s == "toggle:quimica":
            st.put(CHEM_KEY, not st.get_bool(CHEM_KEY, False))
            if self._last is not None:
                bar = self.card.verticalScrollBar()
                pos = bar.value()
                self._render(self._last)
                bar.setValue(pos)
            return
        if s.startswith("mix:"):
            self.load_mix([(rid, 1.0) for rid in s[4:].split(",") if rid])
            self._fit_amounts()

    def load_mix(self, mix: list[tuple[str, float]], cond: list | None = None) -> None:
        for c in self._chips:
            c.deleteLater()
        self._chips.clear()
        for rid, q in mix:
            self.add_reagent(rid, q)
        if cond:
            self.temp.setValue(cond[0])
            self.press.setValue(cond[1])
            self.cat.setChecked(bool(cond[2]))
            self.spark.setChecked(bool(cond[3]))
        self._sync()

    # ------------------------------------------------------------ cuaderno
    def _history(self) -> list[dict]:
        try:
            data = json.loads(st.get_str(HISTORY_KEY, "[]"))
            return data if isinstance(data, list) else []
        except ValueError:
            return []

    def _log(self, mix, cond: lab.Conditions, out: lab.Outcome) -> None:
        ok = out.reacts and not out.missing
        entry = {"t": time.strftime("%d/%m %H:%M"), "mix": [[r, q] for r, q in mix],
                 "cond": [cond.temp_c, cond.pressure_atm, cond.catalyst, cond.spark],
                 "res": out.title if ok else ("No reaccionó" if out.missing else out.title), "ok": ok}
        hist = [entry] + self._history()
        st.put(HISTORY_KEY, json.dumps(hist[:HISTORY_MAX], ensure_ascii=False))
        self._refresh_book()

    def _refresh_book(self) -> None:
        self.book.clear()
        hist = self._history()
        if not hist:
            it = QListWidgetItem("Todavía no hiciste experimentos. Cada mezcla queda anotada acá.")
            it.setFlags(Qt.NoItemFlags)
            self.book.addItem(it)
            return
        for e in hist:
            ids = [m[0] for m in e.get("mix", [])]
            t_c = e.get("cond", [25])[0]
            mark = "✓" if e.get("ok") else "·"
            it = QListWidgetItem(f"{mark}  {mix_label(ids)}  →  {e.get('res', '')}\n"
                                 f"     {e.get('t', '')} · {num(t_c, 0)} °C")
            it.setData(Qt.UserRole, e)
            self.book.addItem(it)

    def _replay(self, it: QListWidgetItem) -> None:
        e = it.data(Qt.UserRole)
        if not e:
            return
        self.load_mix([(r, float(q)) for r, q in e.get("mix", [])], e.get("cond"))
        self.status.setText("Experimento cargado: apretá Mezclar para repetirlo.")

    def _wipe_book(self) -> None:
        st.put(HISTORY_KEY, "[]")
        self._refresh_book()

    # ------------------------------------------------------- arrastrar
    def dragEnterEvent(self, ev) -> None:
        if ev.mimeData().hasFormat(MIME):
            ev.acceptProposedAction()

    def dragMoveEvent(self, ev) -> None:
        if ev.mimeData().hasFormat(MIME):
            ev.acceptProposedAction()

    def dropEvent(self, ev) -> None:
        data = ev.mimeData().data(MIME)
        try:
            z = int(bytes(data).decode())
        except ValueError:
            return
        if 1 <= z <= len(repo.load()):
            self.add_reagent(repo.by_z(z)["symbol"])
            ev.acceptProposedAction()
            self.raise_()

    def closeEvent(self, ev) -> None:
        st.store().setValue("lab/geometry", self.saveGeometry())
        self.closed.emit()
        super().closeEvent(ev)

    def done(self, r: int) -> None:   # Esc también guarda y avisa
        st.store().setValue("lab/geometry", self.saveGeometry())
        self.closed.emit()
        super().done(r)
