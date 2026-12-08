"""Vista «Muestra»: el elemento como lo verías en la vida real (roca, cubo, lingote, vaso…)."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor
from PySide6.QtWidgets import QButtonGroup, QCheckBox, QHBoxLayout, QLabel, QPushButton, QToolButton, QVBoxLayout, QWidget

from .. import theme as th
from . import materials as M
from . import shapes
from .gl_view import SampleGLView


class SampleView(QWidget):
    """GL + barra inferior con las formas disponibles según el estado."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._el: dict | None = None
        self._t_k = M.ROOM_K
        self._mat: M.Material | None = None
        self._shape: str | None = None
        self.gl = SampleGLView(self)
        self.msg = QLabel(self)
        self.msg.setAlignment(Qt.AlignCenter)
        self.msg.setWordWrap(True)
        self.msg.hide()
        self.gl.glFailed.connect(self._gl_failed)

        self.bar = QWidget(self)
        self.bar.setObjectName("ShapeBar")
        self.bar_lay = QHBoxLayout(self.bar)
        self.bar_lay.setContentsMargins(0, 0, 0, 0)
        self.bar_lay.setSpacing(6)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons: dict[str, QToolButton] = {}
        self.bar_lay.addStretch(1)
        self.tail = QHBoxLayout()
        self.auto = QCheckBox("Girar solo")
        self.auto.toggled.connect(self.gl.set_auto_rotate)
        self.reset = QPushButton("Reiniciar vista")
        self.reset.clicked.connect(self.gl.reset_view)
        self.bar_lay.addWidget(self.auto)
        self.bar_lay.addWidget(self.reset)

        self.hint = QLabel("Arrastrá para rotar · Rueda para acercar · Doble clic para reiniciar")
        self.hint.setObjectName("Hint")
        self.hint.setAlignment(Qt.AlignCenter)

        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        lay.addWidget(self.gl, 1)
        lay.addWidget(self.msg, 1)
        lay.addWidget(self.hint)
        lay.addWidget(self.bar)
        self.set_theme(th.current())

    # ------------------------------------------------------------ API de vista
    def set_element(self, e: dict, t_k: float) -> None:
        self._el, self._t_k = e, t_k
        mat = M.derive(e["z"], t_k)
        # se conserva la forma elegida si el nuevo estado la admite
        shape = M.shape_for(mat, self._shape)
        self._mat = mat
        self._rebuild_buttons(mat)
        self._set_shape(shape)

    def set_theme(self, t) -> None:
        top = QColor(t.surface_alt) if t.dark else QColor(t.surface)
        bot = QColor(t.window)
        self.gl.set_background(top, bot, t.dark)
        self.msg.setStyleSheet(th.qss(f"color:{t.text_muted}; font-size:11pt;"))
        self.hint.setStyleSheet(th.qss(f"color:{t.text_faint}; font-size:9pt;"))
        self.bar.setStyleSheet(
            f"QToolButton {{ background:{t.surface_alt}; color:{t.text}; border:1px solid {t.border};"
            f" border-radius:8px; padding:6px 14px; font-weight:600; }}"
            f"QToolButton:hover {{ border-color:{t.accent}; }}"
            f"QToolButton:checked {{ background:{t.accent}; color:{t.accent_text}; border-color:{t.accent}; }}"
            f"QCheckBox {{ color:{t.text_muted}; }}")

    def shutdown(self) -> None:
        self.gl.set_auto_rotate(False)
        self.gl._tick.stop()

    @property
    def material(self) -> M.Material | None:
        return self._mat

    @property
    def shape(self) -> str | None:
        return self._shape

    def set_shape(self, shape: str) -> None:
        if self._mat is not None and shape in self._mat.shapes:
            self._set_shape(shape)

    # ------------------------------------------------------------ interno
    def _rebuild_buttons(self, mat: M.Material) -> None:
        for b in self.buttons.values():
            self.group.removeButton(b)
            self.bar_lay.removeWidget(b)
            b.hide()
            b.setParent(None)
            b.deleteLater()
        self.buttons.clear()
        for i, s in enumerate(mat.shapes):
            b = QToolButton(self.bar)
            b.setText(shapes.label(s, mat.state))
            b.setToolTip(shapes.TIPS[s])
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            b.clicked.connect(lambda _=False, sh=s: self._set_shape(sh))
            self.group.addButton(b)
            self.bar_lay.insertWidget(1 + i, b)
            self.buttons[s] = b

    def _set_shape(self, shape: str) -> None:
        self._shape = shape
        if shape in self.buttons:
            self.buttons[shape].setChecked(True)
        if self._mat is not None:
            self.gl.set_sample(self._mat, shape)

    def _gl_failed(self, log: str) -> None:
        self.gl.hide()
        self.msg.setText("No se pudo iniciar la vista 3D en este equipo.\n"
                         "Probá actualizar los controladores de video.")
        self.msg.show()
        print("[viewer3d] shader:", log)
