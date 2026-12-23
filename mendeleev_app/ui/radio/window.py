"""Ventana de radiactividad: isótopo elegido arriba y cinco pestañas abajo."""
from __future__ import annotations

from PySide6.QtCore import QByteArray, QStringListModel, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut
from PySide6.QtWidgets import (
    QComboBox, QCompleter, QDialog, QHBoxLayout, QLabel, QLineEdit, QTabWidget, QVBoxLayout, QWidget,
)

from ...core import decay as dk
from ...core import explain_radio
from ...core import repository as repo
from .. import settings as st
from .. import theme as th
from .chain_tab import ChainTab
from .common import panel_qss
from .dating_tab import DatingTab
from .decay_tab import DecayTab
from .shield_tab import ShieldTab
from .simple_card import SimpleCard, with_card

MIME = "application/x-mendeleev-z"
TAB_DECAY, TAB_CHAIN, TAB_RADIATION, TAB_DATING, TAB_RUTHERFORD = range(5)


def _rutherford_panel() -> QWidget:
    try:
        from .rutherford import RutherfordPanel  # pieza aparte (otra rama)
    except ImportError:
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.addStretch(1)
        msg = QLabel("Experimento de Rutherford\n\nPróximamente: partículas α contra una lámina de oro.")
        msg.setAlignment(Qt.AlignCenter)
        msg.setObjectName("Muted")
        lay.addWidget(msg)
        lay.addStretch(1)
        return w
    return RutherfordPanel()


class RadioWindow(QDialog):
    closed = Signal()

    def __init__(self, main: QWidget | None = None) -> None:
        super().__init__(main, Qt.Window)
        self.main = main
        self.nuc: dk.Nuclide | None = None
        self.setObjectName("RadioWindow")
        self.setWindowTitle("Radiactividad · Mendeleev")
        self.setMinimumSize(1060, 680)
        self.setAcceptDrops(True)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 12, 16, 14)
        root.setSpacing(10)
        head = QHBoxLayout()
        title = QLabel("Radiactividad")
        title.setObjectName("RadioTitle")
        sub = QLabel("Hacé decaer isótopos, mirá pasar el tiempo, blindá la radiación y fechá muestras")
        sub.setObjectName("Muted")
        head.addWidget(title)
        head.addSpacing(10)
        head.addWidget(sub, 1, Qt.AlignBottom)
        root.addLayout(head)

        # ---- isótopo elegido
        bar = QHBoxLayout()
        bar.setSpacing(10)
        names = QVBoxLayout()
        names.setSpacing(0)
        self.iso_title = QLabel("—")
        self.iso_title.setObjectName("RadioIso")
        names.addWidget(self.iso_title)
        self.iso_info = QLabel()
        self.iso_info.setObjectName("Muted")
        names.addWidget(self.iso_info)
        bar.addLayout(names, 1)
        lab = QLabel("Isótopo")
        lab.setObjectName("Muted")
        bar.addWidget(lab)
        self.iso_combo = QComboBox()
        self.iso_combo.setMinimumWidth(th.px(250))
        self.iso_combo.setToolTip("Isótopos radiactivos del elemento")
        self.iso_combo.activated.connect(self._on_combo)
        bar.addWidget(self.iso_combo)
        self.find = QLineEdit(placeholderText="Buscá un isótopo: U-238, Rn-222, C-14…")
        self.find.setClearButtonEnabled(True)
        self.find.setMinimumWidth(th.px(260))
        self.find.returnPressed.connect(self._on_find)
        self._labels: dict[str, str] = {}
        items = []
        for n in dk.all_nuclides():
            if n.radioactive:
                s = f"{n.label}  ·  {n.long_name}  ·  {dk.format_duration(n.half_life)}"
                self._labels[s] = n.key
                items.append(s)
        comp = QCompleter(QStringListModel(items, self), self)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setFilterMode(Qt.MatchContains)
        comp.setMaxVisibleItems(14)
        comp.activated.connect(self._on_completed)
        self.find.setCompleter(comp)
        bar.addWidget(self.find)
        root.addLayout(bar)

        # ---- pestañas
        self.tabs = QTabWidget()
        self.tabs.setObjectName("RadioTabs")
        self.decay = DecayTab()
        self.chain = ChainTab()
        self.chain.picked.connect(self._pick_from_chain)
        self.shield = ShieldTab()
        self.dating = DatingTab()
        self.cards = [SimpleCard() for _ in range(5)]
        self.rutherford = _rutherford_panel()
        for card, page, name in zip(self.cards, (self.decay, self.chain, self.shield, self.dating,
                                                 self.rutherford),
                                    ("Decaimiento", "Cadenas", "Radiación", "Datación", "Rutherford")):
            card.toggled.connect(self._refresh_cards)
            self.tabs.addTab(with_card(card, page), name)
        self.cards[TAB_RADIATION].set_text(explain_radio.shield())
        self.cards[TAB_DATING].set_text(explain_radio.dating())
        self.cards[TAB_RUTHERFORD].set_text(explain_radio.rutherford())
        root.addWidget(self.tabs, 1)

        QShortcut(QKeySequence("Ctrl+F"), self, activated=lambda: (self.find.setFocus(), self.find.selectAll()))
        QShortcut(QKeySequence(Qt.Key_Space), self, activated=self._space)
        th.manager().changed.connect(self._restyle)
        self._restyle()
        geo = st.store().value("radio/geometry")
        if isinstance(geo, QByteArray) and not geo.isEmpty():
            self.restoreGeometry(geo)
        else:
            self.resize(1360, min(1000, self.screen().availableHeight() - 60))
        self.tabs.setCurrentIndex(max(0, min(4, st.get_int("radio/tab", 0))))
        last = dk.nuclide(st.get_str("radio/isotope", "92-238")) or dk.nuclide("92-238")
        self.set_nuclide(last)

    def _restyle(self, *_a) -> None:
        self.setStyleSheet(th.qss(panel_qss(th.current())))
        self._refresh_cards()
        self.update()

    def _refresh_cards(self) -> None:
        """«Ver la física» se abre o se cierra en las cinco pestañas a la vez."""
        for c in self.cards:
            c.refresh()
        note = getattr(self.rutherford, "refresh_note", None)   # sus números siguen al desplegable
        if note:
            note()

    # ------------------------------------------------------------ isótopo
    def set_nuclide(self, nuc: dk.Nuclide | None) -> None:
        if nuc is None or not nuc.radioactive:
            return
        self.nuc = nuc
        st.put("radio/isotope", nuc.key)
        self.iso_title.setText(f"{nuc.long_name}  {nuc.pretty}")
        main = nuc.main_mode()
        info = [f"vida media {dk.format_duration(nuc.half_life)}"]
        if main is not None:
            info.append(f"decae por {main.long.lower()}")
        info.append(f"Z = {nuc.z}, N = {nuc.n}")
        if nuc.abundance:
            info.append(f"{repo.format_number(nuc.abundance, 2 if nuc.abundance >= 1 else 4)} % del natural")
        self.iso_info.setText("  ·  ".join(info))
        self.iso_combo.blockSignals(True)
        self.iso_combo.clear()
        for n in dk.isotopes_of(nuc.z):
            if n.radioactive:
                self.iso_combo.addItem(f"{n.label}  ({dk.format_duration(n.half_life)})", n.key)
        self.iso_combo.setCurrentIndex(self.iso_combo.findData(nuc.key))
        self.iso_combo.blockSignals(False)
        self.decay.set_nuclide(nuc)
        self.chain.set_nuclide(nuc)
        self.shield.set_nuclide(nuc)
        self.cards[TAB_DECAY].set_text(explain_radio.decay(nuc))
        self.cards[TAB_CHAIN].set_text(explain_radio.chain(self.chain.chain))

    def update_selected(self, z: int) -> None:
        """Sigue la selección de la tabla periódica (como el laboratorio)."""
        if not z or (self.nuc is not None and self.nuc.z == z):
            return
        self.set_nuclide(dk.default_isotope(z))

    def _on_combo(self, i: int) -> None:
        self.set_nuclide(dk.nuclide(self.iso_combo.itemData(i)))

    def _on_completed(self, text: str) -> None:
        key = self._labels.get(text)
        if key:
            self.set_nuclide(dk.nuclide(key))
            self.find.clear()

    def _on_find(self) -> None:
        text = self.find.text()
        if text in self._labels:
            return self._on_completed(text)
        hits = [n for n in dk.search(text) if n.radioactive]
        if hits:
            self.set_nuclide(hits[0])
            self.find.clear()

    def _pick_from_chain(self, key: str) -> None:
        nuc = dk.nuclide(key)
        if nuc is not None and nuc.radioactive:
            self.set_nuclide(nuc)
            self.tabs.setCurrentIndex(TAB_DECAY)

    def _space(self) -> None:
        if self.tabs.currentIndex() == TAB_DECAY and not self.find.hasFocus():
            self.decay.toggle_play()

    # ------------------------------------------------------------ arrastre desde la tabla
    def dragEnterEvent(self, ev) -> None:
        if ev.mimeData().hasFormat(MIME):
            ev.acceptProposedAction()

    def dragMoveEvent(self, ev) -> None:
        if ev.mimeData().hasFormat(MIME):
            ev.acceptProposedAction()

    def dropEvent(self, ev) -> None:
        try:
            z = int(bytes(ev.mimeData().data(MIME)).decode())
        except ValueError:
            return
        nuc = dk.default_isotope(z) if 1 <= z <= len(repo.load()) else None
        if nuc is not None:
            self.set_nuclide(nuc)
            ev.acceptProposedAction()
            self.raise_()

    # ------------------------------------------------------------ cierre
    def shutdown(self) -> None:
        self.decay.stop()

    def _save(self) -> None:
        st.store().setValue("radio/geometry", self.saveGeometry())
        st.put("radio/tab", self.tabs.currentIndex())

    def closeEvent(self, ev) -> None:
        self._save()
        self.closed.emit()
        super().closeEvent(ev)

    def done(self, r: int) -> None:   # Esc también guarda y avisa
        self._save()
        self.closed.emit()
        super().done(r)
