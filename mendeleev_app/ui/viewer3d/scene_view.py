"""Vista «Escena»: hasta 4 átomos juntos, cada uno con su núcleo y sus electrones girando.

Mismo dibujo que la vista «Átomo» (QPainter, perspectiva, esferitas pre-renderizadas), con los átomos
en fila (`core.atom.scene_layout`) y del tamaño de su radio atómico. Cada uno gira sobre su propio
centro (la cámara rota todos a la vez), así la fila siempre se lee de izquierda a derecha y nunca se tapan.
Los átomos se suman arrastrando casillas desde la tabla, con el buscador o con el botón del elemento
que está abierto; cada uno tiene su ficha con el isótopo y una ✕ para sacarlo.
El termómetro de abajo (el mismo de la ventana) los hace temblar: `core.atom.agitation`.
"""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QLineF, QPointF, QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QCompleter, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSlider,
    QToolButton, QVBoxLayout, QWidget,
)

from ...core import atom as A
from ...core import repository as repo
from ...core import temperature as temp
from .. import settings as st
from .. import theme as th
from .atom_view import (
    ELECTRON, ELECTRON_R, NEUTRON, PERSP, PHYS_KEY, PROTON, SPRITE, _rot_x, _rot_y, _sphere_sprite,
)

MIME = "application/x-mendeleev-z"
YAW0, PITCH0, ZOOM0 = 0.6, 0.38, 1.0
RING_SEGS = 64
SLIDER_STEPS = 1000
ROOM_K = 298.15
_HOW_PL = {temp.SOLID: "tiembla en su lugar", temp.LIQUID: "se hamaca y resbala", temp.GAS: "va de acá para allá"}


def _state(z: int, t_k: float) -> str:
    state = temp.state_at(z, t_k)
    if state == temp.UNKNOWN:            # sin datos de fusión o ebullición: el mismo criterio que la muestra
        from .materials import state_for
        state = state_for(z, t_k)
    return state


def _slider_to_k(v: int) -> float:
    """Recorrido cuadrático: la mitad del termómetro queda para las temperaturas de todos los días."""
    return A.AGITATION_T_MAX * (v / SLIDER_STEPS) ** 2


def _k_to_slider(t_k: float) -> int:
    return round(SLIDER_STEPS * max(0.0, min(1.0, t_k / A.AGITATION_T_MAX)) ** 0.5)


def _heat_word(t_k: float) -> str:
    if t_k < 1:
        return "quietos del todo"
    if t_k < 200:
        return "casi quietos"
    if t_k < 500:
        return "tiemblan un poquito"
    if t_k < 1800:
        return "se sacuden"
    return "se agitan como locos"


class _Atom:
    """Un átomo de la escena, con lo que hace falta para dibujarlo ya calculado."""

    __slots__ = ("e", "iso", "nuc", "shells", "radii", "size", "state", "phase")

    def __init__(self, e: dict, a: int | None = None) -> None:
        self.e = e
        self.set_isotope(a)
        self.shells = A.shells(e)
        self.size = A.scene_size(e)
        self.state = temp.SOLID
        self.phase = 0.0

    def set_isotope(self, a: int | None) -> None:
        self.iso = A.isotope(self.e, a)
        self.nuc = A.pack_nucleus(self.iso.z, self.iso.n)
        self.radii = A.shell_radii(len(A.shells(self.e)), A.nucleus_radius(self.iso.a))


class SceneCanvas(QWidget):
    """Arrastrá para rotar, rueda para acercar, doble clic para reiniciar."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setMinimumSize(360, 280)
        self.setCursor(Qt.OpenHandCursor)
        self.atoms: list[_Atom] = []
        self._xs: list[float] = []
        self._extent = (1.0, 1.0)
        self._t_k = ROOM_K
        self._yaw, self._pitch, self._zoom = YAW0, PITCH0, ZOOM0
        self._auto = True
        self._t = 0.0
        self._last = time.monotonic()
        self._drag: QPointF | None = None
        self._frozen = False
        self._drop_hint = False
        self._bg_top, self._bg_bot = QColor("#161a22"), QColor("#0d0f14")
        self._ring = QColor(150, 160, 180)
        self._text, self._muted = QColor("#eef1f7"), QColor("#9aa3b5")
        self._accent = QColor("#3fa7f0")
        self._sprites = {"p": _sphere_sprite(PROTON), "n": _sphere_sprite(NEUTRON),
                         "e": _sphere_sprite(ELECTRON, glow=True)}
        self._tick = QTimer(self, interval=16, timeout=self._on_tick)

    # ------------------------------------------------------------ API
    def set_atoms(self, atoms: list[_Atom]) -> None:
        self.atoms = atoms
        sizes = [a.size for a in atoms]
        self._xs = A.scene_layout(sizes)
        hw, hh = A.scene_extent(sizes)
        self._extent = (hw + A.AGITATION_X, hh + A.AGITATION_Y)      # lugar para temblar sin salirse
        self.set_temperature(self._t_k)
        self._sync_timer()

    def set_temperature(self, t_k: float) -> None:
        self._t_k = t_k
        for at in self.atoms:
            at.state = _state(at.e["z"], t_k)
            if self._frozen:
                at.phase = self._t * A.agitation(t_k, at.state, at.iso.a)[2]
        self.update()

    def set_colors(self, top: QColor, bottom: QColor, ring: QColor, text: QColor, muted: QColor,
                   accent: QColor) -> None:
        self._bg_top, self._bg_bot, self._ring = top, bottom, ring
        self._text, self._muted, self._accent = text, muted, accent
        self.update()

    def set_auto_rotate(self, on: bool) -> None:
        self._auto = on
        self._sync_timer()

    def set_drop_hint(self, on: bool) -> None:
        self._drop_hint = on
        self.update()

    def reset_view(self) -> None:
        self._yaw, self._pitch, self._zoom = YAW0, PITCH0, ZOOM0
        self.update()

    def freeze(self, t: float) -> None:
        """Congela la animación en el instante `t` (capturas reproducibles)."""
        self._frozen, self._t = True, t
        self._tick.stop()
        self.set_temperature(self._t_k)

    # ------------------------------------------------------------ animación
    def _sync_timer(self) -> None:
        want = self.isVisible() and not self._frozen and bool(self.atoms)
        if want and not self._tick.isActive():
            self._last = time.monotonic()
            self._tick.start()
        elif not want:
            self._tick.stop()

    def _on_tick(self) -> None:
        now = time.monotonic()
        dt = min(0.1, now - self._last)
        self._last = now
        self._t += dt
        for at in self.atoms:
            at.phase += dt * A.agitation(self._t_k, at.state, at.iso.a)[2]
        if self._auto and self._drag is None:
            self._yaw += dt * 0.14
        self.update()

    def showEvent(self, ev) -> None:
        super().showEvent(ev)
        self._sync_timer()

    def hideEvent(self, ev) -> None:
        super().hideEvent(ev)
        self._tick.stop()

    # ------------------------------------------------------------ pintura
    def _project(self, v, cx: float, cy: float, f: float):
        w = _rot_x(_rot_y(v, self._yaw), self._pitch)
        k = PERSP / (PERSP - w[2])
        return cx + w[0] * f * k, cy - w[1] * f * k, w[2], k

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform | QPainter.TextAntialiasing)
        W, H = self.width(), self.height()
        bg = QLinearGradient(0, 0, 0, H)
        bg.setColorAt(0, self._bg_top)
        bg.setColorAt(1, self._bg_bot)
        p.fillRect(self.rect(), bg)
        if not self.atoms:
            self._paint_empty(p, W, H)
            return
        hw, hh = self._extent
        # encuadre: la fila entra a lo ancho y el más grande a lo alto (con lugar para etiqueta y leyenda)
        f = min((W - 40) / (2 * hw), (H - 110) / (2 * hh)) * self._zoom
        cy = H / 2 + 10

        back, front, spheres, labels = [], [], [], []
        for idx, (at, x0) in enumerate(zip(self.atoms, self._xs)):
            ax, ay, _ = A.agitation(self._t_k, at.state, at.iso.a)
            dx, dy = A.jitter(at.phase, ax, ay, idx)
            cx, cyi = W / 2 + (x0 + dx) * f, cy + dy * f
            fa = f * at.size                    # cada átomo en sus unidades (última órbita = 1)
            e_size = ELECTRON_R * (1.0 if at.iso.z <= 20 else max(0.7, 1.0 - (at.iso.z - 20) / 240)) * 1.2
            for i, (r, count) in enumerate(zip(at.radii, at.shells)):
                tx, ty = A.shell_tilt(i)

                def world(ang, r=r, tx=tx, ty=ty):
                    return _rot_y(_rot_x((r * math.cos(ang), 0.0, r * math.sin(ang)), tx), ty)

                pts = [self._project(world(2 * math.pi * k / RING_SEGS), cx, cyi, fa) for k in range(RING_SEGS + 1)]
                for a, b in zip(pts, pts[1:]):
                    (front if a[2] + b[2] > 0 else back).append(QLineF(a[0], a[1], b[0], b[1]))
                if count:
                    phase = self._t * A.shell_speed(i) * 2 * math.pi + i * 0.7 + idx * 1.9
                    for j in range(count):
                        sx, sy, sz, k = self._project(world(phase + 2 * math.pi * j / count), cx, cyi, fa)
                        spheres.append((sz, "e", sx, sy, e_size * fa * k * 2.6))
            for x, y, z, is_p in at.nuc:
                sx, sy, sz, k = self._project((x, y, z), cx, cyi, fa)
                spheres.append((sz, "p" if is_p else "n", sx, sy, A.NUCLEON_R * fa * k * 1.06))
            labels.append((W / 2 + x0 * f, cy - fa * 1.1 - A.AGITATION_Y * f * 0.5, at))      # etiqueta arriba de cada átomo, siempre derecha

        ring = QColor(self._ring)
        pen = QPen(ring, 1.2)
        pen.setCapStyle(Qt.RoundCap)
        ring.setAlpha(50)
        pen.setColor(ring)
        p.setPen(pen)
        p.drawLines(back)
        spheres.sort(key=lambda t: t[0])
        for _, kind, sx, sy, rad in spheres:
            p.drawPixmap(QRectF(sx - rad, sy - rad, 2 * rad, 2 * rad), self._sprites[kind], QRectF(0, 0, SPRITE, SPRITE))
        ring.setAlpha(115)
        pen.setColor(ring)
        p.setPen(pen)
        p.drawLines(front)
        self._paint_labels(p, labels)
        self._paint_legend(p, H)
        if self._drop_hint:
            self._paint_drop(p, W, H)

    def _paint_labels(self, p: QPainter, labels) -> None:
        font = QFont(self.font())
        font.setPixelSize(th.px(12.5))
        font.setWeight(QFont.Bold)
        small = QFont(self.font())
        small.setPixelSize(th.px(11))
        for x, y, at in labels:
            txt = f"{at.e['name']}-{at.iso.a}"
            p.setFont(font)
            w = p.fontMetrics().horizontalAdvance(txt) + 18
            r = QRectF(x - w / 2, y - 38, w, 36)
            bg = QColor(self._bg_bot)
            bg.setAlpha(190)
            cat = th.manager().category_color(at.e.get("category"))
            p.setPen(QPen(cat, 1.4))
            p.setBrush(bg)
            p.drawRoundedRect(r, 11, 11)
            p.setPen(self._text)
            p.drawText(r.adjusted(0, 2, 0, -15), Qt.AlignCenter, txt)
            p.setFont(small)
            p.setPen(self._muted)
            p.drawText(r.adjusted(0, 18, 0, -2), Qt.AlignCenter, temp.STATE_LABEL[at.state].lower())

    def _paint_legend(self, p: QPainter, H: int) -> None:
        font = QFont(self.font())
        font.setPixelSize(th.px(11.5))
        p.setFont(font)
        x, y = 16.0, H - 22.0
        for kind, label in (("p", "Protón"), ("n", "Neutrón"), ("e", "Electrón")):
            d = 22 if kind == "e" else 13
            p.drawPixmap(QRectF(x + (13 - d) / 2, y - d / 2, d, d), self._sprites[kind], QRectF(0, 0, SPRITE, SPRITE))
            p.setPen(self._muted)
            p.drawText(QRectF(x + 19, y - 10, 90, 20), Qt.AlignLeft | Qt.AlignVCenter, label)
            x += 19 + p.fontMetrics().horizontalAdvance(label) + 18

    def _paint_empty(self, p: QPainter, W: int, H: int) -> None:
        r = QRectF(W * 0.15, H * 0.3, W * 0.7, H * 0.4)
        pen = QPen(self._accent if self._drop_hint else self._muted, 1.6, Qt.DashLine)
        p.setPen(pen)
        p.setBrush(Qt.NoBrush)
        p.drawRoundedRect(r, 18, 18)
        font = QFont(self.font())
        font.setPixelSize(th.px(15))
        font.setWeight(QFont.DemiBold)
        p.setFont(font)
        p.setPen(self._text)
        p.drawText(r.adjusted(20, 0, -20, -26), Qt.AlignCenter | Qt.TextWordWrap,
                   "Arrastrá casillas desde la tabla")
        font.setPixelSize(th.px(11.5))
        font.setWeight(QFont.Normal)
        p.setFont(font)
        p.setPen(self._muted)
        p.drawText(r.adjusted(20, 30, -20, 0), Qt.AlignCenter | Qt.TextWordWrap,
                   f"o buscá un elemento arriba. Entran hasta {A.SCENE_MAX} átomos.")

    def _paint_drop(self, p: QPainter, W: int, H: int) -> None:
        c = QColor(self._accent)
        p.setPen(QPen(c, 2.0, Qt.DashLine))
        c.setAlpha(28)
        p.setBrush(c)
        p.drawRoundedRect(QRectF(6, 6, W - 12, H - 12), 14, 14)

    # ------------------------------------------------------------ mouse
    def mousePressEvent(self, ev) -> None:
        self._drag = ev.position()
        self.setCursor(Qt.ClosedHandCursor)

    def mouseMoveEvent(self, ev) -> None:
        if self._drag is None:
            return
        d = ev.position() - self._drag
        self._drag = ev.position()
        self._yaw += d.x() * 0.009
        self._pitch = max(-1.45, min(1.45, self._pitch + d.y() * 0.007))
        self.update()

    def mouseReleaseEvent(self, ev) -> None:
        self._drag = None
        self.setCursor(Qt.OpenHandCursor)

    def mouseDoubleClickEvent(self, ev) -> None:
        self.reset_view()

    def wheelEvent(self, ev) -> None:
        self._zoom = max(0.5, min(3.5, self._zoom * (1.1 ** (ev.angleDelta().y() / 120.0))))
        self.update()
        ev.accept()


class _Chip(QFrame):
    """Ficha de un átomo de la escena: nombre, isótopo y ✕ para sacarlo."""

    removed = Signal(object)
    isotope_changed = Signal(object, int)

    def __init__(self, at: _Atom, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("SceneChip")
        self.at = at
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 3, 3, 3)
        lay.setSpacing(6)
        self.name = QLabel(at.e["symbol"])
        self.name.setObjectName("SceneChipName")
        self.name.setToolTip(at.e["name"])
        self.iso = QComboBox()
        self.iso.setToolTip("Isótopo (número másico): el mismo elemento con más o menos neutrones")
        self.iso.setMinimumWidth(78)
        typical = A.isotope(at.e).a
        for n in A.isotope_options(at.e["z"], typical) or []:
            self.iso.addItem(str(n.a), n.a)
            tag = A.isotope_tag(n)
            self.iso.setItemData(self.iso.count() - 1, tag[0].upper() + tag[1:], Qt.ToolTipRole)
        if self.iso.findData(at.iso.a) < 0:
            self.iso.insertItem(0, str(at.iso.a), at.iso.a)
        self.iso.setCurrentIndex(self.iso.findData(at.iso.a))
        self.iso.setEnabled(self.iso.count() > 1)
        self.iso.currentIndexChanged.connect(
            lambda i: self.isotope_changed.emit(self.at, int(self.iso.itemData(i))))
        self.close_btn = QToolButton()
        self.close_btn.setObjectName("SceneChipX")
        self.close_btn.setText("✕")
        self.close_btn.setToolTip(f"Sacar {at.e['name'].lower()} de la escena")
        self.close_btn.clicked.connect(lambda: self.removed.emit(self.at))
        lay.addWidget(self.name)
        lay.addWidget(self.iso)
        lay.addWidget(self.close_btn)


class SceneView(QWidget):
    """Canvas con varios átomos + buscador, fichas, termómetro y explicación simple con «Ver la física»."""

    temperature_picked = Signal(float)          # °C elegidos en el termómetro: la ventana es la que manda

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAcceptDrops(True)
        self._e: dict | None = None      # el elemento abierto en la ventana (para el botón «+ X»)
        self._seeded = False
        self.atoms: list[_Atom] = []
        self._t_k = ROOM_K
        self.canvas = SceneCanvas(self)

        # ---- fila de arriba: sumar átomos
        self.search = QComboBox()
        self.search.setEditable(True)
        self.search.setInsertPolicy(QComboBox.NoInsert)
        self.search.lineEdit().setPlaceholderText("Buscá un elemento para sumar…")
        for e in repo.load():
            self.search.addItem(f"{e['name']} ({e['symbol']})", e["z"])
        comp = QCompleter(self.search.model(), self.search)
        comp.setFilterMode(Qt.MatchContains)
        comp.setCaseSensitivity(Qt.CaseInsensitive)
        comp.setCompletionMode(QCompleter.PopupCompletion)
        self.search.setCompleter(comp)
        self.search.setCurrentIndex(-1)
        self.search.setMinimumContentsLength(20)
        self.search.lineEdit().returnPressed.connect(self._add_from_search)
        comp.activated[str].connect(lambda _t: QTimer.singleShot(0, self._add_from_search))
        self.add_btn = QPushButton("Sumar")
        self.add_btn.clicked.connect(self._add_from_search)
        self.auto = QCheckBox("Girar solo")
        self.auto.setChecked(True)
        self.add_cur = QPushButton()
        self.add_cur.setToolTip("Sumar a la escena el elemento que tenés abierto")
        self.add_cur.clicked.connect(lambda: self._e and self.add_atom(self._e))
        self.clear_btn = QPushButton("Vaciar")
        self.clear_btn.setToolTip("Sacar todos los átomos de la escena")
        self.clear_btn.clicked.connect(self.clear)
        top = QHBoxLayout()
        top.setSpacing(8)
        top.addWidget(self.search, 1)
        top.addWidget(self.add_btn)
        top.addWidget(self.add_cur)
        top.addWidget(self.clear_btn)
        top.addSpacing(6)
        top.addWidget(self.auto)

        # ---- fichas de los átomos + cámara
        self.chips_row = QHBoxLayout()
        self.chips_row.setSpacing(6)
        self.auto.toggled.connect(self.canvas.set_auto_rotate)
        bottom = QHBoxLayout()
        bottom.setSpacing(8)
        bottom.addLayout(self.chips_row)
        bottom.addStretch(1)

        # ---- termómetro: el calor es movimiento
        self.heat = QSlider(Qt.Horizontal)
        self.heat.setRange(0, SLIDER_STEPS)
        self.heat.setPageStep(40)
        self.heat.setValue(_k_to_slider(ROOM_K))
        self.heat.setToolTip("Más calor, más se mueven los átomos")
        self.heat.valueChanged.connect(lambda v: self.temperature_picked.emit(temp.to_celsius(_slider_to_k(v))))
        self.heat_label = QLabel()
        self.heat_label.setMinimumWidth(250)
        heat_row = QHBoxLayout()
        heat_row.setSpacing(8)
        heat_row.addWidget(QLabel("Frío"))
        heat_row.addWidget(self.heat, 1)
        heat_row.addWidget(QLabel("Calor"))
        heat_row.addSpacing(6)
        heat_row.addWidget(self.heat_label)

        self.bar = QWidget(self)
        rows = QVBoxLayout(self.bar)
        rows.setContentsMargins(0, 0, 0, 0)
        rows.setSpacing(6)
        rows.addLayout(top)
        rows.addLayout(bottom)
        rows.addLayout(heat_row)

        self.hint = QLabel("Arrastrá casillas de la tabla hasta acá · Arrastrá para rotar · Rueda para acercar · Doble clic para reiniciar")
        self.hint.setAlignment(Qt.AlignCenter)
        self.text = QLabel(self)
        self.text.setWordWrap(True)
        self.text.setTextFormat(Qt.RichText)
        self.text.linkActivated.connect(self._on_link)
        self.text_box = QScrollArea(self)        # con «Ver la física» abierto y 4 átomos no le gana lugar a la escena
        self.text_box.setWidget(self.text)
        self.text_box.setWidgetResizable(True)
        self.text_box.setFrameShape(QFrame.NoFrame)
        self.text_box.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.text_box.setMaximumHeight(160)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(self.canvas, 1)
        lay.addWidget(self.hint)
        lay.addWidget(self.bar)
        lay.addWidget(self.text_box)
        self.set_theme(th.current())
        self._sync()

    # ------------------------------------------------------------ API de vista
    def set_element(self, e: dict, t_k: float) -> None:
        self._e = e
        self._t_k = t_k
        self.canvas.set_temperature(t_k)
        if not self.heat.isSliderDown() and abs(temp.to_celsius(_slider_to_k(self.heat.value()))
                                                - temp.to_celsius(t_k)) > 0.1:
            self.heat.blockSignals(True)
            self.heat.setValue(_k_to_slider(t_k))
            self.heat.blockSignals(False)
        if not self._seeded:            # la primera vez arranca con el elemento abierto
            self._seeded = True
            self.add_atom(e)
        self._sync()

    def add_atom(self, e: dict, a: int | None = None) -> bool:
        if len(self.atoms) >= A.SCENE_MAX:
            return False
        at = _Atom(e, a)
        self.atoms.append(at)
        chip = _Chip(at, self)
        chip.removed.connect(self.remove_atom)
        chip.isotope_changed.connect(self._on_iso)
        chip.setStyleSheet(self._chip_qss)
        self.chips_row.addWidget(chip)
        self._sync()
        return True

    def remove_atom(self, at: _Atom) -> None:
        if at not in self.atoms:
            return
        self.atoms.remove(at)
        for i in range(self.chips_row.count()):
            w = self.chips_row.itemAt(i).widget()
            if isinstance(w, _Chip) and w.at is at:
                self.chips_row.takeAt(i)
                w.deleteLater()
                break
        self._sync()

    def clear(self) -> None:
        for at in list(self.atoms):
            self.remove_atom(at)

    def set_theme(self, t) -> None:
        self._t = t
        top = QColor(t.surface_alt) if t.dark else QColor(t.surface)
        self.canvas.set_colors(top, QColor(t.window), QColor(t.text_muted), QColor(t.text), QColor(t.text_muted),
                               QColor(t.accent))
        self.hint.setStyleSheet(th.qss(f"color:{t.text_faint}; font-size:9pt;"))
        self.text.setStyleSheet(th.qss(f"color:{t.text}; font-size:10pt; background:transparent;"))
        self.text_box.setStyleSheet("QScrollArea, QScrollArea > QWidget > QWidget { background:transparent; }")
        self.bar.setStyleSheet(th.qss(f"QLabel, QCheckBox {{ color:{t.text_muted}; }}"))
        self._chip_qss = th.qss(
            f"QFrame#SceneChip {{ background:{t.surface_alt}; border:1px solid {t.border}; border-radius:9px; }}"
            f"QLabel#SceneChipName {{ color:{t.text}; font-weight:700; }}"
            f"QToolButton#SceneChipX {{ background:transparent; border:none; color:{t.text_muted};"
            f" padding:2px 6px; font-weight:700; }}"
            f"QToolButton#SceneChipX:hover {{ color:{t.accent}; }}")
        for i in range(self.chips_row.count()):
            w = self.chips_row.itemAt(i).widget()
            if w is not None:
                w.setStyleSheet(self._chip_qss)
        self._render_text()

    def shutdown(self) -> None:
        self.canvas._tick.stop()

    # ------------------------------------------------------------ interno
    def _sync(self) -> None:
        self.canvas.set_atoms(list(self.atoms))
        full = len(self.atoms) >= A.SCENE_MAX
        self.search.setEnabled(not full)
        self.add_btn.setEnabled(not full)
        self.search.lineEdit().setPlaceholderText(
            f"Ya hay {A.SCENE_MAX}: sacá uno para sumar otro" if full else "Buscá un elemento para sumar…")
        if self._e is not None:
            self.add_cur.setText(f"+ {self._e['name']}")
        self.add_cur.setVisible(self._e is not None)
        self.add_cur.setEnabled(not full)
        self.clear_btn.setEnabled(bool(self.atoms))
        self._render_text()

    def _celsius_text(self) -> str:
        return repo.format_value("melting_point", round(temp.to_celsius(self._t_k)))

    def _add_from_search(self) -> None:
        txt = self.search.currentText().strip().lower()
        if not txt:
            return
        z = None
        for e in repo.load():
            if txt in (e["name"].lower(), e["symbol"].lower(), f"{e['name']} ({e['symbol']})".lower()):
                z = e["z"]
                break
        if z is None:          # lo que matchea primero por pedazo de nombre
            z = next((e["z"] for e in repo.load() if txt in e["name"].lower()), None)
        if z is None:
            return
        if self.add_atom(repo.by_z(z)):
            self.search.setCurrentIndex(-1)
            self.search.clearEditText()

    def _on_iso(self, at: _Atom, a: int) -> None:
        at.set_isotope(a)
        self.canvas.update()
        self._render_text()

    # ------------------------------------------------------------ arrastrar desde la tabla
    def dragEnterEvent(self, ev) -> None:
        if ev.mimeData().hasFormat(MIME) and len(self.atoms) < A.SCENE_MAX:
            ev.acceptProposedAction()
            self.canvas.set_drop_hint(True)

    def dragMoveEvent(self, ev) -> None:
        if ev.mimeData().hasFormat(MIME):
            ev.acceptProposedAction()

    def dragLeaveEvent(self, ev) -> None:
        self.canvas.set_drop_hint(False)

    def dropEvent(self, ev) -> None:
        self.canvas.set_drop_hint(False)
        try:
            z = int(bytes(ev.mimeData().data(MIME)).decode())
        except ValueError:
            return
        if 1 <= z <= len(repo.load()) and self.add_atom(repo.by_z(z)):
            ev.acceptProposedAction()
            self.window().raise_()

    # ------------------------------------------------------------ explicación
    def _render_text(self) -> None:
        t = getattr(self, "_t", None)
        if t is None:
            return
        ats = self.atoms
        self.heat_label.setText(f"{self._celsius_text()}: {_heat_word(self._t_k)}")
        if not ats:
            simple = ("Armá tu propia escena: poné hasta cuatro átomos uno al lado del otro y comparalos. "
                      "Arrastrá casillas desde la tabla o buscalos arriba.")
        elif len(ats) == 1:
            n = ats[0].e["name"].lower()
            simple = (f"Por ahora hay un solo átomo, de <b>{n}</b>. Sumá otros átomos (hasta cuatro) para compararlos: "
                      "vas a ver que los hay chiquitos y grandotes, con pocos o muchos electrones dando vueltas.")
        else:
            big = max(ats, key=lambda a: a.size)
            small = min(ats, key=lambda a: a.size)
            heavy = max(ats, key=lambda a: a.iso.a)
            simple = (f"Todos están hechos de lo mismo: "
                      f"<b style='color:{PROTON.name()}'>protones</b>, "
                      f"<b style='color:{NEUTRON.darker(115).name()}'>neutrones</b> y "
                      f"<b style='color:{ELECTRON.name()}'>electrones</b>, como si fueran casas armadas con los "
                      "mismos ladrillos pero en distinta cantidad. ")
            if big is not small:
                simple += (f"El átomo más grande es el de <b>{big.e['name'].lower()}</b> y el más chico, el de "
                           f"<b>{small.e['name'].lower()}</b>: lo que hace grande a un átomo es su nube de "
                           "electrones, no el núcleo. ")
            simple += (f"El más pesado es el de <b>{heavy.e['name'].lower()}</b>, porque tiene más protones y "
                       "neutrones apretados en el centro.")
        if ats:
            groups = []
            for state in (temp.GAS, temp.LIQUID, temp.SOLID):
                names = list(dict.fromkeys(a.e["name"].lower() for a in ats if a.state == state))
                if names:
                    who = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " y " + names[-1]
                    groups.append(f"{who}, {temp.STATE_LABEL[state].lower()} ({_HOW_PL[state]})")
            simple = (f"<b>El calor es que las cosas se muevan.</b> A {self._celsius_text()}, un montón de cada uno "
                      f"estaría así: {'; '.join(groups)}. Con frío casi ni se mueven; con calor no paran, como chicos "
                      f"en el recreo.<br>{simple}")
        open_ = st.get_bool(PHYS_KEY, False)
        arrow = "▾ Ocultar la física" if open_ else "▸ Ver la física"
        parts = [f"<p style='margin:0'>{simple}</p>"]
        if ats:
            parts.append(f"<p style='margin:8px 0 0 0'><a href='toggle:fisica' style='color:{t.accent}; "
                         f"text-decoration:none; font-weight:700'>{arrow}</a>"
                         + ("" if open_ else f" <span style='color:{t.text_faint}'>· números de cada átomo y "
                            "escala</span>") + "</p>")
        if ats and open_:
            rows = []
            for a in ats:
                r = a.e.get("atomic_radius")
                r_txt = repo.format_value("atomic_radius", r) if r else "sin dato"
                rows.append(f"<b>{a.e['name']}-{a.iso.a}</b>: Z = {a.iso.z}, N = {a.iso.n}, "
                            f"{a.iso.z} e⁻ en {len(a.shells)} capas ({'·'.join(str(c) for c in a.shells)}); "
                            f"radio atómico {r_txt}")
            parts.append(
                f"<p style='margin:6px 0 0 0; color:{t.text_muted}'>" + "<br>".join(rows) +
                "<br><b>Escala:</b> el tamaño de cada átomo sigue la raíz de su radio atómico (si no, el hidrógeno "
                "sería un punto al lado del cesio); los núcleos, en realidad, son unas 10.000 a 100.000 veces más "
                "chicos que el átomo. Modelo de Bohr: los electrones no giran en círculos, están en orbitales "
                "(mirá «Ver las nubes» en la pestaña Átomo)."
                "<br><b>Temperatura:</b> mide la energía de movimiento promedio (en un gas, 3/2·k·T por átomo), así "
                "que a igual temperatura los átomos pesados van más lento. En el cero absoluto (−273,15 °C) queda "
                "apenas un temblor cuántico. Sólido, líquido o gas es cosa de muchos átomos juntos (a 1 atm), no de "
                "uno solo; el movimiento del dibujo está muy exagerado y frenado para poder verlo.</p>")
        self.text.setText("".join(parts))

    def _on_link(self, url: str) -> None:
        if url == "toggle:fisica":
            st.put(PHYS_KEY, not st.get_bool(PHYS_KEY, False))
            self._render_text()
