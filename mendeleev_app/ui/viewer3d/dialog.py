"""Ventana de vistas 3D: la vista a la izquierda y los datos básicos del elemento a la derecha."""
from __future__ import annotations

from PySide6.QtCore import QLocale, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter
from PySide6.QtWidgets import (
    QDialog, QDoubleSpinBox, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton, QStackedWidget,
    QToolButton, QVBoxLayout, QWidget,
)

from ...core import repository as repo
from ...core import temperature as temp
from .. import theme as th
from . import views

ROOM_C = 25.0


class SymbolTile(QWidget):
    """Casilla con el símbolo, del color de la categoría."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(76, 76)
        self._e: dict | None = None

    def set_element(self, e: dict) -> None:
        self._e = e
        self.update()

    def paintEvent(self, ev) -> None:
        if not self._e:
            return
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        cat = th.manager().category_color(self._e.get("category"))
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(Qt.NoPen)
        p.setBrush(cat)
        p.drawRoundedRect(r, 14, 14)
        p.setPen(th.readable_text(cat))
        f = QFont(self.font())
        f.setPixelSize(th.px(13))
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.drawText(r.adjusted(8, 6, 0, 0), Qt.AlignLeft | Qt.AlignTop, str(self._e["z"]))
        f.setPixelSize(th.px(34))
        f.setWeight(QFont.Bold)
        p.setFont(f)
        p.drawText(r, Qt.AlignCenter, self._e["symbol"])


class Viewer3DDialog(QDialog):
    """Ventana no modal con las vistas 3D registradas (por ahora, la muestra)."""

    closed = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent, Qt.Window)
        self.setObjectName("Viewer3D")
        self.setWindowTitle("Vista 3D")
        self.setMinimumSize(900, 620)
        self.resize(1080, 700)
        self._z = 0
        self._t_k = temp.to_kelvin(ROOM_C)
        self._views: dict[str, QWidget] = {}

        # ---- panel de datos
        self.tile = SymbolTile()
        self.name = QLabel()
        self.name.setObjectName("V3Name")
        self.cat = QLabel()
        self.state_chip = QLabel()
        self.state_chip.setAlignment(Qt.AlignCenter)
        head = QVBoxLayout()
        head.setSpacing(4)
        head.addWidget(self.name)
        head.addWidget(self.cat)
        head.addWidget(self.state_chip, 0, Qt.AlignLeft)
        top = QHBoxLayout()
        top.setSpacing(14)
        top.addWidget(self.tile)
        top.addLayout(head, 1)

        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(14)
        self.grid.setVerticalSpacing(8)
        self.rows: dict[str, tuple[QLabel, QLabel]] = {}
        for i, (key, label) in enumerate((
                ("state", "Estado"), ("density", "Densidad"), ("melting_point", "Punto de fusión"),
                ("boiling_point", "Punto de ebullición"), ("color", "Aspecto"))):
            k, v = QLabel(label), QLabel("—")
            k.setObjectName("V3Key")
            v.setObjectName("V3Val")
            v.setWordWrap(True)
            v.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
            self.grid.addWidget(k, i, 0)
            self.grid.addWidget(v, i, 1)
            self.rows[key] = (k, v)
        self.grid.setColumnStretch(1, 1)

        self.t_label = QLabel("Temperatura")
        self.t_label.setObjectName("V3Key")
        self.t_spin = QDoubleSpinBox()
        self.t_spin.setRange(-273.15, 6000.0)
        self.t_spin.setDecimals(1)
        self.t_spin.setSingleStep(5.0)
        self.t_spin.setLocale(QLocale("es_AR"))
        self.t_spin.setSuffix(" °C")
        self.t_spin.setValue(ROOM_C)
        self.t_spin.setKeyboardTracking(False)
        self.t_spin.valueChanged.connect(self._on_temp)
        self.t_room = QPushButton("Ambiente")
        self.t_room.setToolTip("Volver a 25 °C")
        self.t_room.clicked.connect(lambda: self.t_spin.setValue(ROOM_C))
        # flechitas propias («−» / «+»): las de Qt, con estilo, quedaban como cajas vacías
        self.t_spin.setButtonSymbols(QDoubleSpinBox.NoButtons)
        trow = QHBoxLayout()
        trow.setSpacing(4)
        for text, tip, step in (("−", "Bajar 5 °C", -1), ("+", "Subir 5 °C", 1)):
            b = QPushButton(text)
            b.setObjectName("V3Step")
            b.setToolTip(tip)
            b.setAutoRepeat(True)          # mantener apretado sigue subiendo o bajando
            b.setAutoRepeatInterval(70)
            b.clicked.connect(lambda _=False, s=step: self.t_spin.stepBy(s))
            if step < 0:
                minus = b
            else:
                plus = b
        trow.addWidget(minus)
        trow.addWidget(self.t_spin, 1)
        trow.addWidget(plus)
        trow.addSpacing(4)
        trow.addWidget(self.t_room)
        self.t_note = QLabel()
        self.t_note.setObjectName("Hint")
        self.t_note.setWordWrap(True)

        self.note = QLabel()
        self.note.setObjectName("Hint")
        self.note.setWordWrap(True)

        self.panel = QFrame()
        self.panel.setObjectName("V3Panel")
        self.panel.setFixedWidth(310)
        pl = QVBoxLayout(self.panel)
        pl.setContentsMargins(20, 20, 20, 20)
        pl.setSpacing(16)
        pl.addLayout(top)
        pl.addWidget(self._hline())
        pl.addLayout(self.grid)
        pl.addWidget(self._hline())
        pl.addWidget(self.t_label)
        pl.addLayout(trow)
        pl.addWidget(self.t_note)
        pl.addStretch(1)
        pl.addWidget(self.note)

        # ---- vistas
        self.stack = QStackedWidget()
        self.tabs = QHBoxLayout()
        self.tabs.setSpacing(6)
        self.tab_buttons: dict[str, QToolButton] = {}
        left = QVBoxLayout()
        left.setContentsMargins(16, 14, 16, 14)
        left.setSpacing(10)
        self.tab_row = QWidget()
        self.tab_row.setLayout(self.tabs)
        self.tabs.setContentsMargins(0, 0, 0, 0)
        left.addWidget(self.tab_row)
        left.addWidget(self.stack, 1)
        lw = QWidget()
        lw.setObjectName("V3Left")
        lw.setLayout(left)

        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(lw, 1)
        root.addWidget(self.panel)

        specs = views.specs()
        for s in specs:
            b = QToolButton()
            b.setText(s.label)
            b.setCheckable(True)
            b.setAutoExclusive(True)
            b.clicked.connect(lambda _=False, k=s.key: self.show_view(k))
            self.tabs.addWidget(b)
            self.tab_buttons[s.key] = b
        self.tabs.addStretch(1)
        self.tab_row.setVisible(len(specs) > 1)   # con una sola vista, sin pestañas

        th.manager().changed.connect(self._on_theme)
        self._apply_theme(th.current())
        self.show_view(specs[0].key)

    # ------------------------------------------------------------ API
    def show_element(self, z: int, t_k: float | None = None) -> None:
        self._z = z
        if t_k is not None:
            self.t_spin.blockSignals(True)
            self.t_spin.setValue(round(temp.to_celsius(t_k), 1))
            self.t_spin.blockSignals(False)
            self._t_k = t_k
        self._refresh()

    def show_view(self, key: str) -> None:
        spec = next(s for s in views.specs() if s.key == key)
        w = self._views.get(key)
        if w is None:
            w = self._views[key] = spec.factory()
            self.stack.addWidget(w)
            if hasattr(w, "temperature_picked"):       # vistas con su propio termómetro: un solo valor
                w.temperature_picked.connect(self.t_spin.setValue)
            if hasattr(w, "set_theme"):
                w.set_theme(th.current())
        self.stack.setCurrentWidget(w)
        self.tab_buttons[key].setChecked(True)
        self._refresh()

    def current_view(self) -> QWidget | None:
        return self.stack.currentWidget()

    # ------------------------------------------------------------ interno
    @staticmethod
    def _hline() -> QFrame:
        f = QFrame()
        f.setObjectName("V3Line")
        f.setFixedHeight(1)
        return f

    def _on_temp(self, c: float) -> None:
        self._t_k = temp.to_kelvin(c)
        self._refresh()

    def _refresh(self) -> None:
        if not self._z:
            return
        e = repo.by_z(self._z)
        t_k = self._t_k
        state = temp.state_at(self._z, t_k)
        if state == temp.UNKNOWN:
            from .materials import state_for
            state = state_for(self._z, t_k)
        label = temp.STATE_LABEL.get(state, "Sin dato")
        c = temp.to_celsius(t_k)
        c_txt = repo.format_value("melting_point", c)          # mismo formato que los demás °C
        self.setWindowTitle(f"{e['name']} — Vista 3D")
        self.tile.set_element(e)
        self.name.setText(e["name"])
        self.cat.setText(_category_label(e))
        self.rows["state"][0].setText(f"Estado a {c_txt}")
        self.rows["state"][1].setText(label)
        for key in ("density", "melting_point", "boiling_point", "color"):
            self.rows[key][1].setText(repo.format_value(key, e.get(key)))
        self._style_chip(state, label)
        self.t_note.setText(_temp_note(e, state, c))
        w = self.current_view()
        if w is not None and hasattr(w, "set_element"):
            w.set_element(e, t_k)
            mat = getattr(w, "material", None)
            est = bool(mat and mat.estimated)
            self.note.setText("Aspecto estimado: faltan datos de este elemento (casi no existe en cantidades "
                              "visibles)." if est else "")

    def _style_chip(self, state: str, label: str) -> None:
        t = th.current()
        col = th.manager().phase_color(state)
        self.state_chip.setText(label)
        self.state_chip.setStyleSheet(th.qss(
            f"background:{col.name()}; color:{th.readable_text(col).name()}; border-radius:9px;"
            f" padding:3px 12px; font-weight:700; font-size:9pt;"))

    def _on_theme(self, t) -> None:
        self._apply_theme(t)
        for w in self._views.values():
            if hasattr(w, "set_theme"):
                w.set_theme(t)
        self._refresh()

    def _apply_theme(self, t) -> None:
        self.setStyleSheet(th.qss(f"""
            QDialog#Viewer3D, QWidget#V3Left {{ background:{t.window}; }}
            QFrame#V3Panel {{ background:{t.surface}; border-left:1px solid {t.border}; }}
            QLabel {{ color:{t.text}; }}
            QLabel#V3Name {{ font-size:19pt; font-weight:700; color:{t.text}; }}
            QLabel#V3Key {{ color:{t.text_muted}; }}
            QLabel#V3Val {{ color:{t.text}; font-weight:600; }}
            QLabel#Hint {{ color:{t.text_faint}; font-size:9pt; }}
            QFrame#V3Line {{ background:{t.border}; border:none; }}
            QDoubleSpinBox {{ background:{t.surface_alt}; color:{t.text}; border:1px solid {t.border};
                border-radius:8px; padding:6px 8px; min-height:20px; }}
            QDoubleSpinBox:focus {{ border-color:{t.accent}; }}
            QPushButton {{ background:{t.surface_alt}; color:{t.text}; border:1px solid {t.border};
                border-radius:8px; padding:7px 12px; }}
            QPushButton:hover {{ border-color:{t.accent}; }}
            QPushButton#V3Step {{ padding:4px 0; min-width:30px; max-width:30px; font-size:13pt; font-weight:700; }}
            QToolButton {{ background:{t.surface_alt}; color:{t.text}; border:1px solid {t.border};
                border-radius:8px; padding:6px 16px; font-weight:600; }}
            QToolButton:checked {{ background:{t.accent}; color:{t.accent_text}; border-color:{t.accent}; }}
        """))
        self.cat.setStyleSheet(f"color:{t.text_muted};")

    def closeEvent(self, ev) -> None:
        for w in self._views.values():
            if hasattr(w, "shutdown"):
                w.shutdown()
        self.closed.emit()
        super().closeEvent(ev)

    def sizeHint(self) -> QSize:
        return QSize(1080, 700)


def _category_label(e: dict) -> str:
    from ...core.schema import CATEGORIES
    return CATEGORIES.get(e.get("category") or "unknown", "")


def _temp_note(e: dict, state: str, c: float) -> str:
    mp, bp = temp.transitions(e["z"])
    if mp is None and bp is None:
        return "Sin puntos de fusión ni ebullición: el estado se toma de su estado a 25 °C."
    return "Cambiá la temperatura y mirá cómo cambia la muestra."
