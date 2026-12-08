"""Interfaz de las actualizaciones (estilo ERIK): chequeo solo cada 3 h, botón «Actualizar Mendeleev»
que aparece cuando hay versión nueva, y un diálogo con las novedades, el progreso y el reinicio.

La lógica (git, prueba de arranque, instalar) vive en `mendeleev_app/updater.py` y corre en un hilo.
"""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import (
    QDialog, QFrame, QHBoxLayout, QLabel, QMessageBox, QProgressBar, QPushButton, QTextBrowser, QVBoxLayout, QWidget,
)

from .. import APP_NAME, __version__, updater
from . import theme as th


class UpdateController(QObject):
    """Busca en segundo plano y muestra el botón cuando hay algo nuevo."""

    checked = Signal(object)            # updater.Status
    _progress = Signal(float, str)
    _done = Signal(object)              # versión instalada (str) o UpdateError

    def __init__(self, win) -> None:
        super().__init__(win)
        self.win = win
        self.status: updater.Status | None = None
        self._busy = False
        self._manual = False
        self.button = QPushButton(f"⟳  Actualizar {APP_NAME}")
        self.button.setObjectName("Primary")
        self.button.setCursor(Qt.PointingHandCursor)
        self.button.hide()
        self.button.clicked.connect(self.open_dialog)
        self.checked.connect(self._on_checked)
        self._timer = QTimer(self, interval=updater.CHECK_EVERY_MS, timeout=self.check)
        if not updater.can_update_here():
            QTimer.singleShot(updater.FIRST_CHECK_MS, self.check)
            self._timer.start()

    # ------------------------------------------------------------ buscar
    def check(self, manual: bool = False) -> None:
        if self._busy:
            return
        if updater.pending_version():   # ya está preparada: se instala al cerrar, no se vuelve a bajar
            if manual:
                QMessageBox.information(self.win, "Buscar actualizaciones",
                                        f"La versión {updater.pending_version()} ya está lista: "
                                        f"se instala cuando cierres {APP_NAME}.")
            return
        self._busy = True
        self._manual = manual

        def work() -> None:
            try:
                st = updater.check()
            except Exception as exc:  # noqa: BLE001 — nunca romper la app por buscar
                st = updater.Status(error=str(exc))
            self.checked.emit(st)

        threading.Thread(target=work, name="mendeleev-buscar-version", daemon=True).start()

    def _on_checked(self, st: updater.Status) -> None:
        self._busy = False
        self.status = st
        self.button.setVisible(st.available)
        if st.available:
            self.button.setToolTip(f"Hay una versión nueva de {APP_NAME}: mirá las novedades y actualizá")
        if self._manual:
            self._manual = False
            if st.available:
                self.open_dialog()
            else:
                msg = st.blocked or st.error or f"{APP_NAME} está al día (versión {__version__})."
                QMessageBox.information(self.win, "Buscar actualizaciones", msg)

    # ------------------------------------------------------------ diálogo
    def open_dialog(self) -> None:
        if self.status is None or not self.status.available:
            return
        UpdateDialog(self, self.win).exec()

    def run_update(self, on_progress, on_done) -> None:
        """Actualiza en un hilo; los avisos vuelven al hilo de la interfaz por señales."""
        try:
            self._progress.disconnect()
            self._done.disconnect()
        except (RuntimeError, TypeError):
            pass
        self._progress.connect(on_progress)
        self._done.connect(on_done)

        def work() -> None:
            try:
                result = updater.update(lambda f, t: self._progress.emit(f, t))
            except updater.UpdateError as exc:
                result = exc
            except Exception as exc:  # noqa: BLE001
                result = updater.UpdateError(f"Algo falló: {exc}. {APP_NAME} sigue como estaba.")
            self._done.emit(result)

        threading.Thread(target=work, name="mendeleev-actualizar", daemon=True).start()


class UpdateDialog(QDialog):
    def __init__(self, ctrl: UpdateController, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.ctrl = ctrl
        st = ctrl.status
        self.setObjectName("UpdateDialog")
        self.setWindowTitle(f"Actualizar {APP_NAME}")
        self.resize(600, 520)
        t = th.current()

        frame = QFrame(self)
        frame.setObjectName("UpdateFrame")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(frame)
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(44, 36, 44, 28)
        lay.setSpacing(10)

        title = QLabel(f"Hay una versión nueva de {APP_NAME}")
        title.setObjectName("UpdateTitle")
        title.setAlignment(Qt.AlignCenter)
        lay.addWidget(title)
        ver = (f"versión {st.installed} → {st.remote}" if st.remote and st.remote != st.installed
               else f"{len(st.commits)} cambio{'s' if len(st.commits) != 1 else ''} nuevo{'s' if len(st.commits) != 1 else ''}")
        sub = QLabel(ver)
        sub.setObjectName("UpdateSub")
        sub.setAlignment(Qt.AlignCenter)
        lay.addWidget(sub)

        news = QTextBrowser()
        news.setObjectName("UpdateNews")
        if st.news:
            news.setMarkdown(st.news)
        else:
            news.setMarkdown("\n".join(f"- {c}" for c in st.commits) or "_Sin detalle de novedades._")
        lay.addWidget(news, 1)

        how = ("Se baja, se verifica y se prueba aparte; se instala al cerrar o reiniciar "
               f"{APP_NAME}. Si algo falla, queda como estaba." if updater.is_frozen() else
               "Se prepara en una copia aparte y se prueba antes de instalar: si algo falla, queda como estaba.")
        self.note = QLabel(st.blocked or how)
        self.note.setObjectName("UpdateNote")
        self.note.setWordWrap(True)
        lay.addWidget(self.note)
        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setTextVisible(False)
        self.bar.setFixedHeight(8)
        self.bar.hide()
        lay.addWidget(self.bar)

        row = QHBoxLayout()
        row.addStretch(1)
        self.later = QPushButton("Más tarde")
        self.later.clicked.connect(self.reject)
        self.go = QPushButton(f"Actualizar {APP_NAME}")
        self.go.setObjectName("Primary")
        self.go.setDefault(True)
        self.go.setEnabled(not st.blocked)
        self.go.clicked.connect(self._start)
        row.addWidget(self.later)
        row.addWidget(self.go)
        lay.addLayout(row)

        marco = th.asset_path("marco.png")
        frame_css = (f"border-image: url({marco}) 64 64 64 64 stretch; border-width: 32px;"
                     if t.paper and not th.asset("marco.png").isNull() else f"border: 1px solid {t.border};")
        display = f"font-family: '{t.display_family}';" if t.display_family else "font-weight: 700;"
        self.setStyleSheet(th.qss(f"""
QDialog#UpdateDialog {{ background: {t.surface}; }}
QFrame#UpdateFrame {{ {frame_css} }}
QLabel#UpdateTitle {{ font-size: 20pt; color: {t.text}; {display} }}
QLabel#UpdateSub, QLabel#UpdateNote {{ color: {t.text_muted}; }}
QTextBrowser#UpdateNews {{ background: transparent; border: 1px solid {t.border}; border-radius: 6px; padding: 6px; }}
QProgressBar {{ background: {t.border}; border: none; border-radius: 4px; }}
QProgressBar::chunk {{ background: {t.accent}; border-radius: 4px; }}
"""))

    def _start(self) -> None:
        self.go.setEnabled(False)
        self.later.setEnabled(False)
        self.bar.show()
        self.bar.setValue(2)
        self.ctrl.run_update(self._on_progress, self._on_done)

    def _on_progress(self, frac: float, text: str) -> None:
        self.bar.setValue(int(frac * 100))
        self.note.setText(text)

    def _on_done(self, result) -> None:
        self.later.setEnabled(True)
        if isinstance(result, Exception):
            self.bar.hide()
            self.note.setText(str(result))
            self.later.setText("Cerrar")
            return
        self.ctrl.button.hide()
        self.ctrl.status = None
        if updater.is_frozen():
            self.note.setText(f"Lista la versión {result}: se instala cuando cierres {APP_NAME}, "
                              "o reiniciá ahora para usarla ya. La versión anterior queda guardada.")
        else:
            self.note.setText(f"Listo: {APP_NAME} quedó actualizado (versión {result}). "
                              "Reiniciá para usar la versión nueva.")
        self.later.setText("Después")
        self.go.setText(f"Reiniciar {APP_NAME}")
        self.go.setEnabled(True)
        self.go.clicked.disconnect()
        self.go.clicked.connect(self._restart)

    def _restart(self) -> None:
        from PySide6.QtWidgets import QApplication

        updater.restart()
        self.accept()
        self.ctrl.win.close()
        QApplication.instance().quit()


def install(win) -> UpdateController:
    """Suma el botón (oculto hasta que haya versión nueva) a la cinta y arranca el chequeo cada 3 h."""
    from PySide6.QtWidgets import QApplication

    ctrl = UpdateController(win)
    win.ribbon.add_head_widget(ctrl.button)
    # .exe: si quedó una versión preparada y elegiste «Después», se instala al cerrar (sin reabrir)
    QApplication.instance().aboutToQuit.connect(lambda: updater.apply_pending(relaunch=False))
    win.updates = ctrl
    return ctrl
