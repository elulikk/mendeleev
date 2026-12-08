"""Tarjeta del elemento: la hoja «Selector» del Excel, pero mejor.

- Cabecera pintada con QPainter (símbolo grande, nombre, Z, masa, categoría).
- Propiedades elegidas agrupadas por GROUPS, con `format_value`.
- Selector de propiedades (presets + árbol con checkboxes + buscador),
  recordado en QSettings.
- Copiar la tarjeta como texto o como imagen.
"""
from __future__ import annotations

import unicodedata

from PySide6.QtCore import QPoint, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QFontMetricsF, QGuiApplication, QLinearGradient, QPainter, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton,
    QScrollArea, QSizePolicy, QTreeWidget, QTreeWidgetItem, QTreeWidgetItemIterator, QVBoxLayout, QWidget,
)

from ..core import repository as repo
from ..core.schema import CATEGORIES, GROUPS, PROP_BY_KEY, PROPERTIES
from . import settings as st
from . import theme as th

PRESETS: dict[str, tuple[str, ...]] = {
    "Básico": (
        "category", "group", "period", "block", "atomic_weight", "electron_config", "phase",
        "electronegativity", "density", "melting_point", "boiling_point", "discovery_year",
    ),
    "Físico-químico": (
        "category", "group", "period", "block", "atomic_weight", "electron_config", "oxidation_states",
        "valence_electrons", "atomic_radius", "covalent_radius", "electronegativity", "electron_affinity",
        "ionization_energy", "phase", "density", "crystal_structure", "molar_volume", "melting_point",
        "boiling_point", "fusion_heat", "evaporation_heat", "specific_heat", "thermal_conductivity",
        "electrical_conductivity", "magnetic_type",
    ),
    "Completo": tuple(p.key for p in PROPERTIES),
}
CUSTOM = "Mi selección"
DEFAULT_PRESET = "Completo"
PRESET_NAMES = (*PRESETS, CUSTOM)


def fold(text: str) -> str:
    """Minúsculas sin tildes (para buscar)."""
    nfkd = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in nfkd if not unicodedata.combining(c))


def ordered(keys) -> list[str]:
    """Ordena claves según el orden del schema (y por grupo)."""
    wanted = set(keys)
    return [p.key for p in PROPERTIES if p.key in wanted]


# ---------------------------------------------------------------- cabecera
class CardHeader(QWidget):
    """Cabecera grande pintada a mano. Funciona también en modo compacto (comparar)."""

    def __init__(self, compact: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._e: dict | None = None
        self._compact = compact
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setFixedHeight(th.px(96 if compact else 150))
        th.manager().changed.connect(self._on_theme)

    def _on_theme(self, _t) -> None:
        self.setFixedHeight(th.px(96 if self._compact else 150))
        self.update()

    def set_element(self, e: dict | None) -> None:
        self._e = e
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(320, self.height())

    def paintEvent(self, ev) -> None:
        e = self._e
        if not e:
            return
        t = th.current()
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        fam = self.font().family()
        cat = th.manager().category_color(e.get("category"))
        W, H = self.width(), self.height()

        def font(px, weight=QFont.Normal) -> QFont:
            f = QFont(fam)
            f.setPixelSize(px)
            f.setWeight(weight)
            return f

        # franja de fondo con el color de la categoría, que se desvanece
        band = QLinearGradient(0, 0, W, 0)
        c0 = QColor(cat)
        c0.setAlpha(70 if t.dark else 55)
        c1 = QColor(cat)
        c1.setAlpha(0)
        band.setColorAt(0, c0)
        band.setColorAt(1, c1)
        p.fillRect(self.rect(), band)

        pad = 12 if self._compact else 18
        tile = H - 2 * pad
        tr = QRectF(pad, pad, tile, tile)
        g = QLinearGradient(tr.topLeft(), tr.bottomRight())
        g.setColorAt(0, cat.lighter(115))
        g.setColorAt(1, cat.darker(135))
        p.setPen(Qt.NoPen)
        p.setBrush(g)
        p.drawRoundedRect(tr, tile * 0.14, tile * 0.14)
        fg = th.readable_text(cat)
        p.setPen(fg)
        p.setFont(font(round(tile * 0.15), QFont.DemiBold))
        p.drawText(tr.adjusted(tile * 0.08, tile * 0.05, -tile * 0.08, 0), Qt.AlignLeft | Qt.AlignTop, str(e["z"]))
        p.setFont(font(round(tile * 0.44), QFont.Bold))
        p.drawText(tr.adjusted(0, tile * 0.06, 0, 0), Qt.AlignCenter, e["symbol"])
        if not self._compact:
            p.setFont(font(round(tile * 0.11)))
            p.drawText(tr.adjusted(0, 0, 0, -tile * 0.06), Qt.AlignHCenter | Qt.AlignBottom,
                       repo.format_value("atomic_weight", e.get("atomic_weight"), with_unit=False))

        x = tr.right() + pad
        avail = W - x - pad
        p.setPen(QColor(t.text))
        name_f = font(th.px(22 if self._compact else 30), QFont.Bold)
        p.setFont(name_f)
        fm = QFontMetricsF(name_f)
        ny = pad - 2
        p.drawText(QRectF(x, ny, avail, fm.height()), Qt.AlignLeft | Qt.AlignTop,
                   fm.elidedText(e["name"], Qt.ElideRight, avail))
        y = ny + fm.height()
        small = font(th.px(11 if self._compact else 12))
        p.setFont(small)
        sfm = QFontMetricsF(small)
        if not self._compact and e.get("name_en"):
            p.setPen(QColor(t.text_muted))
            p.drawText(QRectF(x, y, avail, sfm.height()), Qt.AlignLeft, e["name_en"])
            y += sfm.height() + 6
        # chip de categoría
        label = CATEGORIES.get(e.get("category") or "unknown", "—")
        cw = min(avail, sfm.horizontalAdvance(label) + 20)
        chip = QRectF(x, y + 2, cw, sfm.height() + 6)
        cc = QColor(cat)
        cc.setAlpha(60)
        p.setPen(Qt.NoPen)
        p.setBrush(cc)
        p.drawRoundedRect(chip, chip.height() / 2, chip.height() / 2)
        p.setPen(cat.lighter(140) if t.dark else cat.darker(150))
        p.drawText(chip, Qt.AlignCenter, sfm.elidedText(label, Qt.ElideRight, cw - 12))
        y = chip.bottom() + 6
        if not self._compact:
            p.setPen(QColor(t.text_muted))
            bits = [
                f"Z {e['z']}",
                f"Masa {repo.format_value('atomic_weight', e.get('atomic_weight'))}",
            ]
            p.drawText(QRectF(x, y, avail, sfm.height()), Qt.AlignLeft, "   ·   ".join(bits))
            y += sfm.height() + 2
            bits = []
            if e.get("group"):
                bits.append(f"Grupo {e['group']}")
            if e.get("period"):
                bits.append(f"Período {e['period']}")
            if e.get("block"):
                bits.append(f"Bloque {e['block']}")
            p.drawText(QRectF(x, y, avail, sfm.height()), Qt.AlignLeft, "   ·   ".join(bits))
        else:
            p.setPen(QColor(t.text_muted))
            p.drawText(QRectF(x, y, avail, sfm.height()), Qt.AlignLeft,
                       f"Z {e['z']} · {repo.format_value('atomic_weight', e.get('atomic_weight'))}")
        p.end()


# ------------------------------------------------------- selector (popup)
class PropertySelector(QFrame):
    """Popup con presets, buscador y árbol de propiedades con checkboxes."""

    changed = Signal(list)

    def __init__(self, keys: list[str], parent: QWidget | None = None, *,
                 title: str = "Propiedades de la tarjeta", presets: dict | None = None,
                 hint: str = "Se guarda solo. Tildá un grupo para sumarlo entero.") -> None:
        super().__init__(parent, Qt.Popup)
        presets = PRESETS if presets is None else presets
        # claves que no son propiedades del árbol (p. ej. «auto» en la casilla): se conservan
        known = {p.key for p in PROPERTIES}
        self._extra = [k for k in keys if k not in known]
        self.setObjectName("PaletteFrame")
        self.setFixedSize(th.px(420), th.px(540))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(12, 12, 12, 12)
        lay.setSpacing(8)
        title = QLabel(title)
        title.setObjectName("SelectorTitle")
        lay.addWidget(title)
        row = QHBoxLayout()
        row.setSpacing(6)
        for name in presets:
            b = QPushButton(name)
            b.setStyleSheet("padding: 5px 8px;")
            b.clicked.connect(lambda _=False, n=name: self._apply(list(presets[n])))
            row.addWidget(b)
        none = QPushButton("Ninguna")
        none.setStyleSheet("padding: 5px 8px;")
        none.clicked.connect(lambda: self._apply([]))
        row.addWidget(none)
        lay.addLayout(row)
        self.search = QLineEdit(placeholderText="Buscar propiedad…")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self._filter)
        lay.addWidget(self.search)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setRootIsDecorated(True)
        self.tree.setIndentation(16)
        lay.addWidget(self.tree, 1)
        hint = QLabel(hint)
        hint.setObjectName("Faint")
        lay.addWidget(hint)

        self._building = True
        sel = set(keys)
        for gk, glabel in GROUPS.items():
            gi = QTreeWidgetItem(self.tree, [glabel])
            gi.setFlags(gi.flags() | Qt.ItemIsAutoTristate | Qt.ItemIsUserCheckable)
            f = gi.font(0)
            f.setBold(True)
            gi.setFont(0, f)
            for p in PROPERTIES:
                if p.group != gk:
                    continue
                label = f"{p.label}  ({p.unit})" if p.unit else p.label
                it = QTreeWidgetItem(gi, [label])
                it.setData(0, Qt.UserRole, p.key)
                it.setFlags(it.flags() | Qt.ItemIsUserCheckable)
                it.setCheckState(0, Qt.Checked if p.key in sel else Qt.Unchecked)
            gi.setExpanded(any(p.key in sel for p in PROPERTIES if p.group == gk))
        self._building = False
        self.tree.itemChanged.connect(self._on_item)
        QTimer.singleShot(0, self.search.setFocus)

    def keys(self) -> list[str]:
        out = list(self._extra)
        it = QTreeWidgetItemIterator(self.tree)
        while it.value():
            item = it.value()
            k = item.data(0, Qt.UserRole)
            if k and item.checkState(0) == Qt.Checked:
                out.append(k)
            it += 1
        return out

    def _apply(self, keys: list[str]) -> None:
        self._building = True
        known = {p.key for p in PROPERTIES}
        self._extra = [k for k in keys if k not in known]
        sel = set(keys)
        it = QTreeWidgetItemIterator(self.tree)
        while it.value():
            item = it.value()
            k = item.data(0, Qt.UserRole)
            if k:
                item.setCheckState(0, Qt.Checked if k in sel else Qt.Unchecked)
            it += 1
        self._building = False
        self.changed.emit(self.keys())

    def _on_item(self, *_):
        if not self._building:
            self.changed.emit(self.keys())

    def _filter(self, text: str) -> None:
        q = fold(text.strip())
        for i in range(self.tree.topLevelItemCount()):
            gi = self.tree.topLevelItem(i)
            gmatch = q in fold(gi.text(0))
            any_child = False
            for j in range(gi.childCount()):
                ch = gi.child(j)
                vis = not q or gmatch or q in fold(ch.text(0))
                ch.setHidden(not vis)
                any_child |= vis
            gi.setHidden(not any_child)
            if q:
                gi.setExpanded(True)


# ------------------------------------------------------------------ tarjeta
class ElementCard(QWidget):
    """Panel derecho: cabecera + propiedades + barra de acciones."""

    toast = Signal(str)
    keysChanged = Signal(list)

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._e: dict | None = None
        self._rows: dict[str, tuple[QLabel, QLabel]] = {}
        self._group_titles: dict[str, QLabel] = {}
        self._group_keys: dict[str, list[str]] = {}

        # Por defecto se ve todo (lo mismo que ofrece el exportador). Una sola vez,
        # quien venía con «Básico» pasa a «Completo».
        preset = st.get_str("card/preset", DEFAULT_PRESET)
        if preset not in PRESET_NAMES or (preset == "Básico" and not st.get_bool("card/full_default", False)):
            preset = DEFAULT_PRESET
        st.put("card/full_default", True)
        self._custom = st.get_list("card/custom") or list(PRESETS[DEFAULT_PRESET])
        self._preset = preset
        self._keys = self._keys_for(preset)
        self._hide_empty = st.get_bool("card/hide_empty", False)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.header = CardHeader()
        lay.addWidget(self.header)

        bar = QWidget()
        bl = QHBoxLayout(bar)
        bl.setContentsMargins(16, 6, 16, 8)
        bl.setSpacing(6)
        self.preset_combo = QComboBox()
        self.preset_combo.addItems(PRESET_NAMES)
        self.preset_combo.setCurrentText(preset)
        self.preset_combo.setToolTip("Conjunto de propiedades que muestra la tarjeta")
        self.preset_combo.currentTextChanged.connect(self._on_preset)
        bl.addWidget(self.preset_combo, 1)
        self.pick_btn = QPushButton("Elegir…")
        self.pick_btn.setToolTip("Elegí qué propiedades ver")
        self.pick_btn.clicked.connect(self._open_selector)
        bl.addWidget(self.pick_btn)
        self.copy_txt = QPushButton("Copiar texto")
        self.copy_txt.clicked.connect(self.copy_text)
        bl.addWidget(self.copy_txt)
        self.copy_img = QPushButton("Imagen")
        self.copy_img.setToolTip("Copiar la tarjeta como imagen")
        self.copy_img.clicked.connect(self.copy_image)
        bl.addWidget(self.copy_img)
        lay.addWidget(bar)

        opt = QWidget()
        ol = QHBoxLayout(opt)
        ol.setContentsMargins(16, 0, 16, 4)
        self.hide_empty = QCheckBox("Ocultar las que no tienen dato")
        self.hide_empty.setChecked(self._hide_empty)
        self.hide_empty.toggled.connect(self._on_hide_empty)
        ol.addWidget(self.hide_empty)
        ol.addStretch(1)
        lay.addWidget(opt)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.body = QWidget()
        self.body.setObjectName("CardBody")
        self.scroll.setWidget(self.body)
        lay.addWidget(self.scroll, 1)
        self._build_rows()

    # ---------------------------------------------------------- propiedades
    def _keys_for(self, preset: str) -> list[str]:
        if preset == CUSTOM:
            return ordered(self._custom)
        return ordered(PRESETS.get(preset, PRESETS[DEFAULT_PRESET]))

    def keys(self) -> list[str]:
        return list(self._keys)

    def _on_preset(self, name: str) -> None:
        self._preset = name
        st.put("card/preset", name)
        self._set_keys(self._keys_for(name))

    def _set_keys(self, keys: list[str]) -> None:
        self._keys = ordered(keys)
        self._build_rows()
        if self._e:
            self.set_element(self._e)
        self.keysChanged.emit(self._keys)

    def _open_selector(self) -> None:
        pop = PropertySelector(self._keys, self)
        pop.changed.connect(self._on_custom)
        pos = self.pick_btn.mapToGlobal(QPoint(self.pick_btn.width(), self.pick_btn.height() + 4))
        pos.setX(pos.x() - pop.width())
        screen = self.screen().availableGeometry()
        pos.setX(max(screen.left() + 4, pos.x()))
        pos.setY(min(pos.y(), screen.bottom() - pop.height() - 4))
        pop.move(pos)
        pop.show()

    def _on_custom(self, keys: list[str]) -> None:
        self._custom = ordered(keys)
        st.put_list("card/custom", self._custom)
        if self.preset_combo.currentText() != CUSTOM:
            self.preset_combo.blockSignals(True)
            self.preset_combo.setCurrentText(CUSTOM)
            self.preset_combo.blockSignals(False)
            self._preset = CUSTOM
            st.put("card/preset", CUSTOM)
        self._set_keys(self._custom)

    def _on_hide_empty(self, on: bool) -> None:
        self._hide_empty = on
        st.put("card/hide_empty", on)
        if self._e:
            self.set_element(self._e)

    def _build_rows(self) -> None:
        old = self.body.layout()
        if old is not None:
            QWidget().setLayout(old)  # descarta layout y widgets viejos
        lay = QVBoxLayout(self.body)
        lay.setContentsMargins(18, 0, 18, 18)
        lay.setSpacing(2)
        self._rows.clear()
        self._group_titles.clear()
        self._group_keys.clear()
        by_group: dict[str, list[str]] = {}
        for k in self._keys:
            by_group.setdefault(PROP_BY_KEY[k].group, []).append(k)
        for gk, glabel in GROUPS.items():
            keys = by_group.get(gk)
            if not keys:
                continue
            title = QLabel(glabel.upper())
            title.setObjectName("GroupTitle")
            lay.addWidget(title)
            self._group_titles[gk] = title
            self._group_keys[gk] = keys
            grid = QGridLayout()
            grid.setContentsMargins(0, 2, 0, 4)
            grid.setHorizontalSpacing(14)
            grid.setVerticalSpacing(5)
            grid.setColumnStretch(1, 1)
            for i, k in enumerate(keys):
                lab = QLabel(PROP_BY_KEY[k].label)
                lab.setObjectName("PropLabel")
                lab.setAlignment(Qt.AlignLeft | Qt.AlignTop)
                lab.setWordWrap(True)   # con letra grande, los rótulos largos bajan de renglón
                val = QLabel("—")
                val.setObjectName("PropValue")
                val.setWordWrap(True)
                val.setAlignment(Qt.AlignRight | Qt.AlignTop)
                val.setTextInteractionFlags(Qt.TextSelectableByMouse)
                val.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
                grid.addWidget(lab, i, 0)
                grid.addWidget(val, i, 1)
                self._rows[k] = (lab, val)
            lay.addLayout(grid)
        if not self._keys:
            empty = QLabel("No elegiste ninguna propiedad.\nTocá «Elegir…» para sumar algunas.")
            empty.setObjectName("Muted")
            empty.setAlignment(Qt.AlignCenter)
            lay.addSpacing(30)
            lay.addWidget(empty)
        lay.addStretch(1)

    # -------------------------------------------------------------- datos
    def element(self) -> dict | None:
        return self._e

    def set_element(self, e: dict) -> None:
        self._e = e
        self.header.set_element(e)
        for gk, keys in self._group_keys.items():
            visible = 0
            for k in keys:
                lab, val = self._rows[k]
                text = self._display(k, e.get(k))
                val.setText(text)
                hide = self._hide_empty and text == "—"
                lab.setVisible(not hide)
                val.setVisible(not hide)
                visible += not hide
            self._group_titles[gk].setVisible(visible > 0)

    @staticmethod
    def _display(key: str, value) -> str:
        if key == "category":
            return CATEGORIES.get(value, "—") if value else "—"
        if key == "ionization_energies" and isinstance(value, list) and len(value) > 8:
            shown = repo.format_value(key, value[:8], with_unit=False)
            return f"{shown}… ({len(value)} en total) {PROP_BY_KEY[key].unit}"
        return repo.format_value(key, value)

    # ------------------------------------------------------------- copiar
    def as_text(self) -> str:
        e = self._e
        if not e:
            return ""
        lines = [f"{e['name']} ({e['symbol']}) — Z = {e['z']}"]
        for gk, keys in self._group_keys.items():
            rows = [(PROP_BY_KEY[k].label, self._display(k, e.get(k))) for k in keys]
            if self._hide_empty:
                rows = [r for r in rows if r[1] != "—"]
            if not rows:
                continue
            lines.append("")
            lines.append(GROUPS[gk])
            lines += [f"  {lab}: {val}" for lab, val in rows]
        return "\n".join(lines)

    def copy_text(self) -> None:
        QGuiApplication.clipboard().setText(self.as_text())
        self.toast.emit("Tarjeta copiada como texto")

    def render_image(self) -> QPixmap:
        """Cabecera + todas las propiedades (aunque no entren en pantalla)."""
        hdr = self.header.grab()
        body = self.body.grab()
        dpr = hdr.devicePixelRatio()
        w = max(hdr.width(), body.width())
        h = hdr.height() + body.height()
        out = QPixmap(w, h)
        out.setDevicePixelRatio(dpr)
        out.fill(QColor(th.current().surface))
        p = QPainter(out)
        p.drawPixmap(0, 0, hdr)
        p.drawPixmap(0, round(hdr.height() / dpr), body)
        p.end()
        return out

    def copy_image(self) -> None:
        QGuiApplication.clipboard().setPixmap(self.render_image())
        self.toast.emit("Tarjeta copiada como imagen")
