"""Arranque de la app: QApplication, fuente, tema, splash animada y ventana."""
from __future__ import annotations

import os
import sys
import time

_T0 = time.perf_counter()

from PySide6.QtCore import QElapsedTimer, QPropertyAnimation, QPointF, QRectF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QPainter, QPainterPath, QPen  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from .. import identity  # noqa: E402
from . import settings as st  # noqa: E402
from . import theme as th  # noqa: E402
from .logo import paint_logo  # noqa: E402

SPLASH_MIN_MS = 300   # la splash se ve al menos esto (si cargar tarda más, dura lo que tarde)
FONT_CANDIDATES = ("Segoe UI Variable Text", "Inter", "Segoe UI")


class Splash(QWidget):
    """Splash sin marco y translúcida, con el logo animado."""

    _active: Splash | None = None

    @classmethod
    def show_unique(cls) -> "Splash":
        """Muestra una sola splash visible, incluso si el arranque la solicita dos veces."""
        if cls._active is not None and cls._active.isVisible():
            cls._active.raise_()
            return cls._active
        splash = cls()
        cls._active = splash
        splash.show()
        return splash

    def __init__(self) -> None:
        super().__init__(None, Qt.SplashScreen | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setWindowIcon(identity.app_icon())
        # en pergamino la splash es la mesa del alquimista (imagen del tema)
        self._art = th.asset("splash.jpg") if st.get_str("ui/theme", "pergamino") == "pergamino" else None
        if self._art is not None and self._art.isNull():
            self._art = None
        self.setFixedSize(560, 330) if self._art is not None else self.setFixedSize(340, 300)
        self._clock = QElapsedTimer()
        self._clock.start()
        self._timer = QTimer(self, interval=16, timeout=self.update)
        self._timer.start()
        screen = QGuiApplication.primaryScreen().availableGeometry()
        self.move(screen.center() - self.rect().center())

    def paintEvent(self, ev) -> None:
        p = QPainter(self)
        p.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing)
        r = QRectF(self.rect()).adjusted(8, 8, -8, -8)
        if self._art is not None:
            path = QPainterPath()
            path.addRoundedRect(r, 18, 18)
            p.setClipPath(path)
            p.setRenderHint(QPainter.SmoothPixmapTransform)
            src = QRectF(self._art.rect())
            k = max(r.width() / src.width(), r.height() / src.height())
            sw, sh = r.width() / k, r.height() / k
            p.drawPixmap(r, self._art, QRectF((src.width() - sw) / 2, (src.height() - sh) / 2, sw, sh))
            p.fillRect(r, QColor(20, 12, 6, 70))   # oscurece un poco para que se lea el título
            p.setClipping(False)
            p.setPen(QColor("#8c2f23"))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r, 18, 18)
        else:
            p.setPen(QColor("#2a3040"))
            p.setBrush(QColor("#0d0f14"))
            p.drawRoundedRect(r, 22, 22)
        ms = self._clock.elapsed()
        phase = ms / 1400.0
        # entrada suave del logo
        k = min(1.0, ms / 260.0)
        size = (78 if self._art is not None else 120) * (0.85 + 0.15 * k)
        logo = QRectF(r.center().x() - size / 2, r.top() + (16 if self._art is not None else 40) + (1 - k) * 10,
                      size, size)
        p.setOpacity(k)
        paint_logo(p, logo, phase, tile=False)
        f = QFont(self.font())
        f.setPixelSize(26)
        f.setWeight(QFont.Bold)
        p.setFont(f)
        if self._art is not None:
            f.setFamily("Monotype Corsiva")
            f.setPixelSize(38)
            f.setWeight(QFont.Normal)
            p.setFont(f)
        p.setPen(QColor("#f6ecd8") if self._art is not None else QColor("#eef1f7"))
        self._text(p, QRectF(r.left(), logo.bottom() + 16, r.width(), 34), "Mendeleev")
        f.setPixelSize(19 if self._art is not None else 13)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(QColor("#e8dcc4") if self._art is not None else QColor("#9aa3b5"))
        self._text(p, QRectF(r.left(), logo.bottom() + 52, r.width(), 26), "Tabla periódica")
        footer_y = r.bottom() - 34
        p.setPen(QPen(QColor(232, 220, 196, 130) if self._art is not None else QColor(95, 104, 122, 150), 1))
        p.drawLine(QPointF(r.left() + 34, footer_y - 8), QPointF(r.right() - 34, footer_y - 8))
        f.setPixelSize(12)
        f.setWeight(QFont.DemiBold)
        p.setFont(f)
        p.setPen(QColor("#f0e3ca") if self._art is not None else QColor("#aeb6c5"))
        self._text(p, QRectF(r.left(), footer_y, r.width(), 20), f"TINIEBLA STUDIO  ·  v{identity.__version__}")
        p.end()

    def _text(self, p: QPainter, rect: QRectF, text: str) -> None:
        """Texto centrado; sobre la ilustración lleva sombra para leerse encima del libro."""
        if self._art is not None:
            pen = p.pen()
            p.setPen(QColor(20, 10, 4, 200))
            for dx, dy in ((1.5, 1.5), (-1, 1), (1, -1), (0, 2)):
                p.drawText(rect.translated(dx, dy), Qt.AlignCenter, text)
            p.setPen(pen)
        p.drawText(rect, Qt.AlignCenter, text)

    def finish(self) -> None:
        self._timer.stop()
        self.close()
        if Splash._active is self:
            Splash._active = None


def _ms_since_process_start() -> float | None:
    """Milisegundos desde que Windows creó el proceso (incluye el arranque del .exe)."""
    if sys.platform != "win32":
        return None
    import ctypes
    from ctypes import wintypes

    ft = [wintypes.FILETIME() for _ in range(4)]
    now = wintypes.FILETIME()
    k32 = ctypes.windll.kernel32
    k32.GetCurrentProcess.restype = wintypes.HANDLE
    k32.GetProcessTimes.argtypes = (wintypes.HANDLE,) + (ctypes.POINTER(wintypes.FILETIME),) * 4
    if not k32.GetProcessTimes(k32.GetCurrentProcess(), *[ctypes.byref(f) for f in ft]):
        return None
    k32.GetSystemTimePreciseAsFileTime(ctypes.byref(now))

    def val(f):
        return (f.dwHighDateTime << 32) | f.dwLowDateTime

    return (val(now) - val(ft[0])) / 10_000


def _pick_font(app: QApplication) -> None:
    families = set(QFontDatabase.families())
    for fam in FONT_CANDIDATES:
        if fam in families:
            f = QFont(fam, 10)
            f.setHintingPreference(QFont.PreferNoHinting)
            app.setFont(f)
            return


def _smoke() -> int:
    """Código 0 si la app arranca: datos completos y ventana armada (sin mostrarla ni guardar nada)."""
    import os

    try:
        from ..core import repository as repo

        if len(repo.load()) != 118:
            os._exit(2)
        th.manager().set_theme(st.get_str("ui/theme", "pergamino"))
        from .window import MainWindow

        win = MainWindow()
        win.closeEvent = lambda ev: ev.accept()
        win.deleteLater()
    except Exception:  # noqa: BLE001
        os._exit(1)
    os._exit(0)


def run(argv: list[str]) -> int:
    # Identidad ante Windows antes de crear cualquier ventana: barra de tareas propia.
    identity.set_app_user_model_id()
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication.instance() or QApplication(argv)
    identity.apply(app)
    if "--smoke" in argv:   # prueba de arranque del actualizador: arma todo sin mostrar nada y sale
        return _smoke()

    from .single_instance import SingleInstance, bring_to_front

    single = SingleInstance(app)
    if not single.acquire():
        single.notify_existing()  # ya hay una abierta: la traemos al frente y salimos
        return 0
    identity.migrate_legacy_settings()
    _pick_font(app)

    marks = {"qapp": time.perf_counter()}
    # La instancia única se comprueba antes de llegar acá; la fábrica también
    # hace idempotente la presentación para que el proceso nunca apile splash.
    splash = Splash.show_unique()
    app.processEvents()
    marks["splash"] = time.perf_counter()

    if not st.get_bool("ui/pergamino_v1", False):
        # la estética pergamino pasa a ser la de siempre: se aplica una vez, después manda la elección
        st.put("ui/theme", "pergamino")
        st.put("ui/pergamino_v1", True)
    theme_name = st.get_str("ui/theme", "pergamino")
    th.set_text_scale(st.get_str("ui/text_scale", th.TEXT_SCALE_DEFAULT), notify=False)
    th.manager().set_theme(theme_name)
    app.setStyleSheet(th.stylesheet(th.current()))

    from .window import MainWindow  # import diferido: la splash aparece antes

    win = MainWindow()
    win.setWindowIcon(identity.app_icon())
    from . import about

    from . import update_ui

    update_ui.install(win)   # botón «Actualizar Mendeleev» (aparece solo si hay versión nueva)
    about.install(win)   # ⓘ en la cinta y F1: Acerca de + novedades
    single.activated.connect(lambda: bring_to_front(win) if not splash.isVisible() else None)
    app.processEvents()
    marks["ventana armada"] = time.perf_counter()

    def show_main() -> None:
        win.setWindowOpacity(0.0)
        if win.start_maximized():
            win.showMaximized()
        else:
            win.show()
        win.table.setFocus()
        fade = QPropertyAnimation(win, b"windowOpacity", win)
        fade.setDuration(180)
        fade.setStartValue(0.0)
        fade.setEndValue(1.0)
        fade.start()
        splash.finish()
        timing = os.environ.get("MENDELEEV_TIMING")
        if timing:
            marks["visible"] = time.perf_counter()
            detail = " | ".join(f"{k} {(v - _T0) * 1000:.0f}" for k, v in marks.items())
            since = _ms_since_process_start()
            line = f"[mendeleev] ms desde importar la UI: {detail}" + (
                f" | desde que arrancó el proceso: {since:.0f}" if since is not None else "")
            if timing == "1" and sys.stderr:
                print(line, file=sys.stderr)
            elif timing != "1":  # ruta de archivo (el .exe no tiene consola)
                with open(timing, "a", encoding="utf-8") as fh:
                    fh.write(line + "\n")
        cap = os.environ.get("MENDELEEV_CAPTURE")
        if cap:
            from . import capture
            QTimer.singleShot(400, lambda: capture.run(win, cap))

    wait = max(0, SPLASH_MIN_MS - splash._clock.elapsed())
    QTimer.singleShot(wait, show_main)
    return app.exec()
