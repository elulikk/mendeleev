"""Barra del modo Temperatura: slider, valor exacto, unidad y referencias rápidas.

El slider usa una escala de raíz cuadrada (más resolución cerca del cero absoluto, donde
cambian de estado el hidrógeno, el nitrógeno o el oxígeno) y emite en kelvin.
"""
from __future__ import annotations

from PySide6.QtCore import QLocale, Qt, Signal
from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QHBoxLayout, QLabel, QSizePolicy, QSlider, QWidget,
)

from ..core import repository as repo
from ..core import temperature as temp

STEPS = 1000

# (texto, kelvin, ayuda)
PRESETS = (
    ("0 K", 0.0, "0 K: casi todo es sólido, incluso el helio a presión"),
    ("N₂ · 77 K", 77.0, "77 K: el nitrógeno líquido que se usa para congelar cosas"),
    ("Ambiente", 298.15, "25 °C: solo el bromo y el mercurio son líquidos"),
    ("Agua · 100 °C", 373.15, "100 °C: punto de ebullición del agua a presión ambiente"),
    ("Hierro · 1.538 °C", 1811.0, "1.538 °C: punto de fusión del hierro"),
    ("Sol · 5.772 K", 5772.0, "≈ 5.500 °C: casi nada resiste sólido"),
)


def _k_from_step(s: int) -> float:
    return temp.T_MAX * (s / STEPS) ** 2


def _step_from_k(k: float) -> int:
    return round(STEPS * (max(0.0, min(k, temp.T_MAX)) / temp.T_MAX) ** 0.5)


class TemperatureBar(QWidget):
    changed = Signal(float)  # kelvin

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("TempBar")
        self.setAttribute(Qt.WA_StyledBackground, True)
        self._k = 298.15
        self._unit = "C"

        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 4, 10, 4)
        lay.setSpacing(8)
        lbl = QLabel("Temperatura")
        lbl.setObjectName("Muted")
        lay.addWidget(lbl)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, STEPS)
        self.slider.setMinimumWidth(220)
        self.slider.setFocusPolicy(Qt.NoFocus)
        self.slider.setToolTip("Arrastrá para ver cómo cambia el estado de cada elemento")
        self.slider.valueChanged.connect(self._on_slider)
        lay.addWidget(self.slider, 1)

        self.spin = QDoubleSpinBox()
        self.spin.setLocale(QLocale("es_AR"))
        self.spin.setGroupSeparatorShown(True)
        self.spin.setDecimals(0)
        self.spin.setAlignment(Qt.AlignRight)
        # sin flechitas: con estilo propio quedaban como cajas vacías; rueda y ↑↓ siguen andando
        self.spin.setButtonSymbols(QDoubleSpinBox.NoButtons)
        self.spin.setToolTip("Escribí una temperatura, o usá la rueda del mouse / ↑ ↓")
        self.spin.setMinimumWidth(100)
        self.spin.setKeyboardTracking(False)
        self.spin.valueChanged.connect(self._on_spin)
        lay.addWidget(self.spin)

        self.unit = QComboBox()
        self.unit.addItem("°C", "C")
        self.unit.addItem("K", "K")
        self.unit.currentIndexChanged.connect(self._on_unit)
        lay.addWidget(self.unit)

        self.reference = QComboBox()
        self.reference.addItem("Referencia…", None)
        self.reference.setMinimumContentsLength(18)
        self.reference.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        for text, k, tip in PRESETS:
            self.reference.addItem(text, k)
            self.reference.setItemData(self.reference.count() - 1, tip, Qt.ToolTipRole)
        self.reference.setToolTip("Saltá a una temperatura de referencia; al mover el slider vuelve a «Referencia…».")
        self.reference.currentIndexChanged.connect(self._on_reference)
        lay.addWidget(self.reference)

        self.info = QLabel()
        self.info.setObjectName("Muted")
        self.info.setMinimumWidth(150)
        self.info.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        lay.addWidget(self.info)
        self._configure_spin()
        self._sync(self._k, source=None)

    # ---------------------------------------------------------------- API
    def kelvin(self) -> float:
        return self._k

    def unit_code(self) -> str:
        return self._unit

    def set_unit(self, code: str) -> None:
        i = self.unit.findData(code)
        if i >= 0 and i != self.unit.currentIndex():
            self.unit.setCurrentIndex(i)

    def set_kelvin(self, k: float) -> None:
        k = max(temp.T_MIN, min(k, temp.T_MAX))
        self._sync(k, source=None)
        self.changed.emit(self._k)

    def set_element(self, z: int) -> None:
        """Muestra a la derecha qué le pasa al elemento elegido a esta temperatura."""
        e = repo.by_z(z)
        state = temp.state_at(z, self._k)
        mp, bp = temp.transitions(z)
        label = temp.STATE_LABEL.get(state, "sin datos de estado").lower()
        parts = [f"{e['name']}: {label}"]
        if state == temp.SOLID and mp:
            parts.append(f"funde a {self._fmt(mp)}")
        elif state == temp.LIQUID and bp:
            parts.append(f"hierve a {self._fmt(bp)}")
        elif state == temp.GAS and bp:
            parts.append(f"hirvió a {self._fmt(bp)}")
        self.info.setText(" · ".join(parts))
        self.info.setToolTip(self.info.text())
        self._z = z

    # ----------------------------------------------------------- internos
    def _fmt(self, k: float) -> str:
        v = k if self._unit == "K" else temp.to_celsius(k)
        return f"{repo.format_value('melting_point', v, with_unit=False)} {'K' if self._unit == 'K' else '°C'}"

    def _configure_spin(self) -> None:
        c = self._unit == "C"
        lo, hi = (temp.to_celsius(temp.T_MIN), temp.to_celsius(temp.T_MAX)) if c else (temp.T_MIN, temp.T_MAX)
        self.spin.blockSignals(True)
        self.spin.setRange(lo, hi)
        self.spin.setSingleStep(10)
        self.spin.setSuffix(" °C" if c else " K")
        self.spin.blockSignals(False)

    def _sync(self, k: float, source: str | None) -> None:
        self._k = k
        if source != "slider":
            self.slider.blockSignals(True)
            self.slider.setValue(_step_from_k(k))
            self.slider.blockSignals(False)
        if source != "spin":
            self.spin.blockSignals(True)
            self.spin.setValue(k if self._unit == "K" else temp.to_celsius(k))
            self.spin.blockSignals(False)
        z = getattr(self, "_z", 0)
        if z:
            self.set_element(z)

    def _on_slider(self, s: int) -> None:
        self._reset_reference()
        self._sync(_k_from_step(s), source="slider")
        self.changed.emit(self._k)

    def _on_spin(self, v: float) -> None:
        self._reset_reference()
        k = v if self._unit == "K" else temp.to_kelvin(v)
        self._sync(max(temp.T_MIN, min(k, temp.T_MAX)), source="spin")
        self.changed.emit(self._k)

    def _on_reference(self, index: int) -> None:
        if index > 0:
            self.set_kelvin(float(self.reference.itemData(index)))

    def _reset_reference(self) -> None:
        if self.reference.currentIndex() > 0:
            self.reference.blockSignals(True)
            self.reference.setCurrentIndex(0)
            self.reference.blockSignals(False)

    def _on_unit(self, _i: int) -> None:
        self._unit = self.unit.currentData()
        self._configure_spin()
        self._sync(self._k, source=None)
