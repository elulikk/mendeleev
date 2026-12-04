"""Quita Mendeleev de este usuario: programa, accesos directos y registro de desinstalación.

    .venv/Scripts/python tools/desinstalar.py                   deja las preferencias
    .venv/Scripts/python tools/desinstalar.py --con-preferencias  también borra HKCU\\Software\\Tiniebla\\Mendeleev
"""
from __future__ import annotations

import argparse
import sys
import winreg
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from instalar import (  # noqa: E402
    INSTALL_DIR, UNINSTALL_KEY, _rmtree, close_running_app, refresh_shell, shortcut_paths,
)
from mendeleev_app.identity import APP, ORG  # noqa: E402


def _delete_key(path: str) -> bool:
    try:
        winreg.DeleteKey(winreg.HKEY_CURRENT_USER, path)
        return True
    except OSError:
        return False


def main() -> int:
    ap = argparse.ArgumentParser(description="Desinstala Mendeleev.")
    ap.add_argument("--con-preferencias", action="store_true", help="borrar también las preferencias guardadas")
    args = ap.parse_args()

    close_running_app()
    for lnk in shortcut_paths():
        if lnk.exists():
            lnk.unlink()
            print(f"Borrado: {lnk}")
    for d in (INSTALL_DIR, INSTALL_DIR.with_name(f"{APP}.nuevo"), INSTALL_DIR.with_name(f"{APP}.anterior")):
        if d.exists():
            _rmtree(d)
            print(f"Borrado: {d}")
    if _delete_key(UNINSTALL_KEY):
        print("Quitada de «Aplicaciones instaladas».")
    if args.con_preferencias:
        from PySide6.QtCore import QSettings

        QSettings(ORG, APP).clear()
        for sub in (rf"Software\{ORG}\{APP}", rf"Software\{ORG}"):
            _delete_key(sub)
        print("Preferencias borradas.")
    refresh_shell()
    print("Mendeleev desinstalada.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
