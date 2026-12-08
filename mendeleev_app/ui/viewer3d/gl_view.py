"""Widget OpenGL de la muestra: cámara orbital + un quad con el shader de `shader.py`.

Se importa recién en el primer doble clic (QtOpenGLWidgets no suma al arranque de la app).
"""
from __future__ import annotations

import math
import time

from PySide6.QtCore import QPointF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QSurfaceFormat, QVector2D, QVector3D
from PySide6.QtOpenGL import QOpenGLShader, QOpenGLShaderProgram, QOpenGLVertexArrayObject
from PySide6.QtOpenGLWidgets import QOpenGLWidget

from . import shader
from .materials import BEAKER, CONTAINERS, CUBE, FLASK, INGOT, JAR, ROCK, SPHERE, Material

SHAPE_ID = {SPHERE: 0, CUBE: 1, ROCK: 2, INGOT: 3, BEAKER: 4, FLASK: 5, JAR: 6}
DEFAULT_FILL = {BEAKER: 0.62, FLASK: 0.5, JAR: 0.6}
DIST_MIN, DIST_MAX = 2.4, 9.0
DIST_SOLID, DIST_CONTAINER = 3.9, 5.7
PITCH_MIN, PITCH_MAX = -0.05, 1.45
YAW_DEFAULT, PITCH_DEFAULT = 0.55, 0.32


def surface_format() -> QSurfaceFormat:
    fmt = QSurfaceFormat()
    fmt.setVersion(3, 3)
    fmt.setProfile(QSurfaceFormat.CoreProfile)
    fmt.setDepthBufferSize(0)
    fmt.setSwapInterval(1)
    return fmt


def _rgb(c: QColor) -> QVector3D:
    return QVector3D(c.redF(), c.greenF(), c.blueF())


class SampleGLView(QOpenGLWidget):
    """Muestra 3D: arrastrá para rotar, rueda para acercar, doble clic para reiniciar."""

    glFailed = Signal(str)
    interacted = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setFormat(surface_format())
        self.setMinimumSize(360, 320)
        self.setCursor(Qt.OpenHandCursor)
        self._mat: Material | None = None
        self._shape = ROCK
        self._yaw, self._pitch, self._dist = YAW_DEFAULT, PITCH_DEFAULT, DIST_SOLID
        self._vyaw = 0.0
        self._drag: QPointF | None = None
        self._auto = False
        self._aa = 1
        self._bg_top = QColor("#161a22")
        self._bg_bot = QColor("#0d0f14")
        self._dark = 1.0
        self._prog: QOpenGLShaderProgram | None = None
        self._vao: QOpenGLVertexArrayObject | None = None
        self._t0 = time.monotonic()
        self._frozen_time: float | None = None
        self._ok = True
        self._tick = QTimer(self, interval=16, timeout=self._on_tick)
        self._settle = QTimer(self, singleShot=True, interval=260, timeout=self._on_settle)

    # ------------------------------------------------------------ API
    def _default_dist(self) -> float:
        return DIST_CONTAINER if self._shape in CONTAINERS else DIST_SOLID

    def set_sample(self, mat: Material, shape: str) -> None:
        was = self._default_dist()
        self._mat, self._shape = mat, shape
        if abs(self._dist - was) < 1e-6:        # si el usuario no hizo zoom, se encuadra la forma nueva
            self._dist = self._default_dist()
        self._update_animation()
        self.update()

    def set_background(self, top: QColor, bottom: QColor, dark: bool) -> None:
        self._bg_top, self._bg_bot, self._dark = QColor(top), QColor(bottom), 1.0 if dark else 0.0
        self.update()

    def set_auto_rotate(self, on: bool) -> None:
        self._auto = on
        self._update_animation()

    def auto_rotate(self) -> bool:
        return self._auto

    def reset_view(self) -> None:
        self._yaw, self._pitch, self._dist, self._vyaw = YAW_DEFAULT, PITCH_DEFAULT, self._default_dist(), 0.0
        self._bump()

    def freeze_time(self, t: float | None) -> None:
        """Congela el reloj de las partículas (capturas reproducibles)."""
        self._frozen_time = t

    def set_camera(self, yaw: float, pitch: float, dist: float) -> None:
        self._yaw, self._pitch, self._dist = yaw, max(PITCH_MIN, min(PITCH_MAX, pitch)), dist
        self.update()

    def set_quality(self, aa: int) -> None:
        self._aa = aa
        self.update()

    # ------------------------------------------------------------ animación
    def _animated(self) -> bool:
        return bool(self._auto or abs(self._vyaw) > 1e-4 or self._drag is not None or
                    (self._mat is not None and self._mat.content == 2 and self._shape in CONTAINERS))

    def _update_animation(self) -> None:
        if self._animated():
            if not self._tick.isActive():
                self._tick.start()
        else:
            self._tick.stop()

    def _bump(self) -> None:
        """Interacción: baja la calidad mientras se mueve y la sube al quedarse quieto."""
        self._aa = 1
        self._settle.start()
        self._update_animation()
        self.update()
        self.interacted.emit()

    def _on_settle(self) -> None:
        if self._drag is None and not self._animated():
            self._aa = 2
            self.update()
        elif self._drag is None:
            self._settle.start()

    def _on_tick(self) -> None:
        if self._drag is None:
            if abs(self._vyaw) > 1e-4:
                self._yaw += self._vyaw
                self._vyaw *= 0.92
            elif self._auto:
                self._yaw += 0.006
        self.update()
        if not self._animated():
            self._tick.stop()
            self._settle.start()

    # ------------------------------------------------------------ GL
    def initializeGL(self) -> None:
        prog = QOpenGLShaderProgram(self)
        ok = prog.addShaderFromSourceCode(QOpenGLShader.Vertex, shader.VERT)
        ok = prog.addShaderFromSourceCode(QOpenGLShader.Fragment, shader.FRAG) and ok
        ok = ok and prog.link()
        if not ok:
            self._ok = False
            self.glFailed.emit(prog.log())
            return
        self._prog = prog
        self._loc: dict[str, int] = {}
        self._vao = QOpenGLVertexArrayObject(self)
        self._vao.create()

    def paintGL(self) -> None:
        f = self.context().functions()
        f.glClearColor(0.05, 0.05, 0.07, 1.0)
        f.glClear(0x4000)  # GL_COLOR_BUFFER_BIT
        if not (self._ok and self._prog and self._mat):
            return
        m, prog = self._mat, self._prog
        dpr = self.devicePixelRatioF()
        prog.bind()

        def put(name: str, value) -> None:
            loc = self._loc.get(name)
            if loc is None:
                loc = self._loc[name] = prog.uniformLocation(name)
            if isinstance(value, bool) or isinstance(value, int):
                f.glUniform1i(loc, int(value))
            elif isinstance(value, float):
                f.glUniform1f(loc, value)   # setUniformValue(float) puede resolver a la sobrecarga int
            else:
                prog.setUniformValue(loc, value)

        cy = 0.95 if self._shape in CONTAINERS else 0.72
        cp = math.cos(self._pitch)
        cam = QVector3D(math.sin(self._yaw) * cp, math.sin(self._pitch), math.cos(self._yaw) * cp) * self._dist
        tgt = QVector3D(0.0, cy, 0.0)
        cam = cam + tgt
        t = (time.monotonic() - self._t0) if self._frozen_time is None else self._frozen_time
        sid = SHAPE_ID[self._shape]
        content = m.content if self._shape in CONTAINERS else (1 if (m.state == "liquid") else 0)
        seed = (m.z * 0.6180339) % 1.0 * 6.0

        put("uRes", QVector2D(self.width() * dpr, self.height() * dpr))
        put("uTime", float(t))
        put("uCamPos", cam)
        put("uCamTarget", tgt)
        put("uAA", int(self._aa))
        put("uShape", int(sid))
        put("uContent", int(content))
        put("uFill", float(DEFAULT_FILL.get(self._shape, 0.6)))
        put("uSeed", float(seed))
        put("uBase", QVector3D(*m.base))
        put("uMetal", float(m.metal))
        put("uRough", float(m.rough))
        put("uTransp", float(m.transp))
        put("uTint", QVector3D(*m.tint))
        put("uAbsorb", float(m.absorb))
        put("uIor", float(m.ior))
        put("uGrain", float(m.grain))
        put("uSparkle", float(m.sparkle))
        put("uGasAmt", float(m.gas_amount))
        put("uGasSpeed", float(m.gas_speed))
        put("uGasSize", float(m.gas_size))
        put("uBgTop", _rgb(self._bg_top))
        put("uBgBot", _rgb(self._bg_bot))
        put("uDark", float(self._dark))
        self._vao.bind()
        f.glDrawArrays(0x0004, 0, 3)  # GL_TRIANGLES
        self._vao.release()
        prog.release()

    # ------------------------------------------------------------ mouse
    def mousePressEvent(self, ev) -> None:
        if ev.button() in (Qt.LeftButton, Qt.RightButton, Qt.MiddleButton):
            self._drag = ev.position()
            self._vyaw = 0.0
            self.setCursor(Qt.ClosedHandCursor)
            self._bump()

    def mouseMoveEvent(self, ev) -> None:
        if self._drag is None:
            return
        d = ev.position() - self._drag
        self._drag = ev.position()
        self._yaw -= d.x() * 0.0085
        self._pitch = max(PITCH_MIN, min(PITCH_MAX, self._pitch + d.y() * 0.006))
        self._vyaw = -d.x() * 0.0085 * 0.6
        self._bump()

    def mouseReleaseEvent(self, ev) -> None:
        self._drag = None
        self.setCursor(Qt.OpenHandCursor)
        self._bump()

    def mouseDoubleClickEvent(self, ev) -> None:
        self.reset_view()

    def wheelEvent(self, ev) -> None:
        steps = ev.angleDelta().y() / 120.0
        self._dist = max(DIST_MIN, min(DIST_MAX, self._dist * (0.9 ** steps)))
        self._bump()
        ev.accept()
