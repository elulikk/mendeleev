"""Arranque de la app: QApplication, fuente, tema, splash animada y ventana."""
from __future__ import annotations

import os
import sys
import time

_T0 = time.perf_counter()

from PySide6.QtCore import QElapsedTimer, QPropertyAnimation, QRectF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QFont, QFontDatabase, QGuiApplication, QPainter  # noqa: E402
from PySide6.QtWidgets import QApplication, QWidget  # noqa: E402

from . import settings as st  # noqa: E402
from . import theme as th  # noqa: E402
from .logo import make_icon, paint_logo  # noqa: E402

SPLASH_MIN_MS = 300   # la splash se ve al menos esto (si cargar tarda más, dura lo que tarde)
FONT_CANDIDATES = ("Segoe UI Variable Text", "Inter", "Segoe UI")


class Splash(QWidget):
    """Splash sin marco y translúcida, con el logo animado."""

    def __init__(self) -> None:
        super().__init__(None, Qt.SplashScreen | Qt.FramelessWindowHint | Qt.WindowStaysOnTopHint)
        self.setAttribute(Qt.WA_TranslucentBackground)
        self.setFixedSize(340, 300)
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
        p.setPen(QColor("#2a3040"))
        p.setBrush(QColor("#0d0f14"))
        p.drawRoundedRect(r, 22, 22)
        ms = self._clock.elapsed()
        phase = ms / 1400.0
        # entrada suave del logo
        k = min(1.0, ms / 260.0)
        size = 120 * (0.85 + 0.15 * k)
        logo = QRectF(r.center().x() - size / 2, r.top() + 40 + (1 - k) * 10, size, size)
        p.setOpacity(k)
        paint_logo(p, logo, phase, tile=False)
        f = QFont(self.font())
        f.setPixelSize(26)
        f.setWeight(QFont.Bold)
        p.setFont(f)
        p.setPen(QColor("#eef1f7"))
        p.drawText(QRectF(r.left(), logo.bottom() + 16, r.width(), 34), Qt.AlignCenter, "Mendeleev")
        f.setPixelSize(13)
        f.setWeight(QFont.Normal)
        p.setFont(f)
        p.setPen(QColor("#9aa3b5"))
        p.drawText(QRectF(r.left(), logo.bottom() + 50, r.width(), 22), Qt.AlignCenter, "Tabla periódica")
        p.end()

    def finish(self) -> None:
        self._timer.stop()
        self.close()


def _pick_font(app: QApplication) -> None:
    families = set(QFontDatabase.families())
    for fam in FONT_CANDIDATES:
        if fam in families:
            f = QFont(fam, 10)
            f.setHintingPreference(QFont.PreferNoHinting)
            app.setFont(f)
            return


def run(argv: list[str]) -> int:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)
    app = QApplication.instance() or QApplication(argv)
    app.setApplicationName("Mendeleev")
    app.setOrganizationName(st.ORG)
    app.setApplicationDisplayName("Mendeleev")
    app.setWindowIcon(make_icon())
    _pick_font(app)

    marks = {"qapp": time.perf_counter()}
    splash = Splash()
    splash.show()
    app.processEvents()
    marks["splash"] = time.perf_counter()

    theme_name = st.get_str("ui/theme", "oscuro")
    th.manager().set_theme(theme_name)
    app.setStyleSheet(th.stylesheet(th.current()))

    from .window import MainWindow  # import diferido: la splash aparece antes

    win = MainWindow()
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
        if os.environ.get("MENDELEEV_TIMING"):
            marks["visible"] = time.perf_counter()
            detail = " | ".join(f"{k} {(v - _T0) * 1000:.0f}" for k, v in marks.items())
            print(f"[mendeleev] ms desde importar la UI: {detail}", file=sys.stderr)
        cap = os.environ.get("MENDELEEV_CAPTURE")
        if cap:
            from . import capture
            QTimer.singleShot(400, lambda: capture.run(win, cap))

    wait = max(0, SPLASH_MIN_MS - splash._clock.elapsed())
    QTimer.singleShot(wait, show_main)
    return app.exec()
