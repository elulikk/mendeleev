"""Identidad de Mendeleev ante Windows y Qt (fuente única de verdad).

- AUMID (AppUserModelID): la barra de tareas agrupa ventanas, anclados y accesos
  directos por este ID. Con uno propio, Mendeleev no se mezcla con python.exe ni con
  otras apps Python, y el acceso directo instalado (que lleva el mismo ID) se ancla bien.
- Organización/aplicación: definen dónde guarda QSettings
  (HKCU\\Software\\Tiniebla\\Mendeleev), así no pisa preferencias de otras apps.
- Ícono: `assets/mendeleev.ico` (lo genera tools/make_icon.py).
"""
from __future__ import annotations

import sys
from pathlib import Path

from . import APP_NAME, __version__

ORG = "Tiniebla"
APP = APP_NAME                      # "Mendeleev"
AUMID = f"{ORG}.{APP}"              # "Tiniebla.Mendeleev"
ASSETS = Path(__file__).resolve().parent / "assets"
ICON_ICO = ASSETS / "mendeleev.ico"
ICON_PNG = ASSETS / "mendeleev.png"

# Ubicación anterior de las preferencias (antes de tener identidad propia).
_LEGACY_ORG, _LEGACY_APP = "Mendeleev", "Mendeleev"


def set_app_user_model_id() -> None:
    """Fija el AUMID del proceso. Llamar antes de crear cualquier ventana."""
    if sys.platform != "win32":
        return
    try:
        import ctypes

        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(ctypes.c_wchar_p(AUMID))
    except (AttributeError, OSError):
        pass


def apply(app) -> None:
    """Nombres propios en la QApplication (QSettings, títulos, diálogos)."""
    app.setOrganizationName(ORG)
    app.setApplicationName(APP)
    app.setApplicationDisplayName(APP)
    app.setApplicationVersion(__version__)
    app.setDesktopFileName(AUMID)
    app.setWindowIcon(app_icon())


def settings():
    """QSettings de Mendeleev; usar siempre esta (no `QSettings()` suelto)."""
    from PySide6.QtCore import QSettings

    return QSettings(ORG, APP)


_ICON = None


def app_icon():
    """QIcon de la app (desde el .ico; si faltara, se dibuja con QPainter)."""
    global _ICON
    if _ICON is None:
        from PySide6.QtGui import QIcon

        icon = QIcon(str(ICON_ICO)) if ICON_ICO.exists() else QIcon()
        if icon.isNull():
            from .ui.logo import make_icon

            icon = make_icon()
        _ICON = icon
    return _ICON


def migrate_legacy_settings() -> None:
    """Mueve una sola vez las preferencias de HKCU\\Software\\Mendeleev\\Mendeleev."""
    from PySide6.QtCore import QSettings

    new = settings()
    if new.allKeys():
        return
    old = QSettings(_LEGACY_ORG, _LEGACY_APP)
    keys = old.allKeys()
    if not keys:
        return
    for k in keys:
        new.setValue(k, old.value(k))
    new.sync()
    old.clear()
    old.sync()
    del old
    if sys.platform == "win32":
        import winreg

        for sub in (rf"Software\{_LEGACY_ORG}\{_LEGACY_APP}", rf"Software\{_LEGACY_ORG}"):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, sub)
            except OSError:
                pass  # ya no existe, o no está vacía (otra cosa la usa): se deja como está
