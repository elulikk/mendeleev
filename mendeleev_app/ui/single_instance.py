"""Instancia única: una segunda ejecución trae al frente la ventana ya abierta y se cierra.

El candado es un mutex con nombre en el espacio de la sesión de Windows (atómico, sin
carreras si se abren dos a la vez). El aviso viaja por un QLocalServer (named pipe)
con un nombre único por usuario. Con `MENDELEEV_MULTI=1` se permite más de una.
"""
from __future__ import annotations

import getpass
import os
import sys
import zlib

from PySide6.QtCore import QObject, Signal
from PySide6.QtNetwork import QLocalServer, QLocalSocket

from ..identity import AUMID

_ERROR_ALREADY_EXISTS = 183
_ASFW_ANY = 0xFFFFFFFF


def _user_tag() -> str:
    try:
        user = getpass.getuser()
    except Exception:  # noqa: BLE001
        user = os.environ.get("USERNAME", "usuario")
    ident = f"{os.environ.get('USERDOMAIN', '')}\\{user}".lower().encode()
    return f"{zlib.crc32(ident):08x}"


class SingleInstance(QObject):
    activated = Signal()

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        tag = _user_tag()
        self.server_name = f"{AUMID}-{tag}"
        self._mutex_name = f"Local\\{AUMID}-{tag}"
        self._mutex = None
        self._server: QLocalServer | None = None

    # ------------------------------------------------------------------ candado
    def acquire(self) -> bool:
        """True si somos la primera instancia (y quedamos escuchando)."""
        if os.environ.get("MENDELEEV_MULTI") or os.environ.get("MENDELEEV_CAPTURE"):
            return True
        if sys.platform == "win32":
            import ctypes
            from ctypes import wintypes

            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            k32.CreateMutexW.restype = wintypes.HANDLE
            k32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
            handle = k32.CreateMutexW(None, False, self._mutex_name)
            if handle and ctypes.get_last_error() == _ERROR_ALREADY_EXISTS:
                k32.CloseHandle(handle)
                return False
            self._mutex = handle  # se libera solo al terminar el proceso
        elif self._ping("ping"):
            return False
        self._listen()
        return True

    def _listen(self) -> None:
        QLocalServer.removeServer(self.server_name)
        srv = QLocalServer(self)
        srv.setSocketOptions(QLocalServer.UserAccessOption)
        srv.newConnection.connect(self._on_connection)
        srv.listen(self.server_name)
        self._server = srv

    def _on_connection(self) -> None:
        while self._server and self._server.hasPendingConnections():
            sock = self._server.nextPendingConnection()
            sock.readyRead.connect(lambda s=sock: self._read(s))
            sock.disconnected.connect(sock.deleteLater)
            if sock.bytesAvailable():
                self._read(sock)

    def _read(self, sock: QLocalSocket) -> None:
        data = bytes(sock.readAll()).decode("utf-8", "ignore")
        if "activar" in data:
            self.activated.emit()

    # ---------------------------------------------------------- segunda instancia
    def _ping(self, msg: str, timeout_ms: int = 250) -> bool:
        sock = QLocalSocket()
        sock.connectToServer(self.server_name)
        if not sock.waitForConnected(timeout_ms):
            return False
        sock.write(f"{msg}\n".encode())
        sock.flush()
        sock.waitForBytesWritten(timeout_ms)
        sock.disconnectFromServer()
        return True

    def notify_existing(self) -> bool:
        """Pide a la instancia abierta que se muestre. Reintenta mientras arranca."""
        if sys.platform == "win32":
            import ctypes

            # La que se acaba de lanzar tiene permiso de primer plano: se lo cede a la otra.
            ctypes.windll.user32.AllowSetForegroundWindow(ctypes.c_uint(_ASFW_ANY))
        import time

        deadline = time.monotonic() + 4.0
        while time.monotonic() < deadline:
            if self._ping("activar"):
                return True
            time.sleep(0.1)
        return False


def bring_to_front(win) -> None:
    """Muestra, restaura y activa la ventana principal."""
    from PySide6.QtCore import Qt

    if not win.isVisible():
        win.show()
    if win.windowState() & Qt.WindowMinimized:
        win.setWindowState((win.windowState() & ~Qt.WindowMinimized) | Qt.WindowActive)
    win.raise_()
    win.activateWindow()
    if sys.platform == "win32":
        import ctypes

        ctypes.windll.user32.SetForegroundWindow(int(win.winId()))
