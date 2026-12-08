"""Instala Mendeleev para el usuario actual (sin permisos de administrador).

    .venv/Scripts/python tools/instalar.py              construye y instala
    .venv/Scripts/python tools/instalar.py --sin-build  instala el dist/ ya construido
    .venv/Scripts/python tools/instalar.py --sin-escritorio
    .venv/Scripts/python tools/instalar.py --dev        accesos al código de este clon (sin compilar)

Qué hace:
  1. Construye dist/Mendeleev con tools/build_exe.py.
  2. Cierra Mendeleev si está abierta (primero con cortesía, para que guarde sus preferencias).
  3. Reemplaza %LOCALAPPDATA%\\Programs\\Mendeleev de forma atómica (copia al lado y renombra;
     si algo falla, la versión anterior queda intacta).
  4. Crea los accesos directos del Escritorio y del Menú Inicio apuntando al exe, con su
     ícono y con System.AppUserModel.ID = AUMID de la app, para que anclar a la barra de
     tareas y la agrupación de ventanas funcionen bien.
  5. Registra la desinstalación en "Aplicaciones instaladas" de Windows (HKCU).

Con --dev no construye ni copia nada: los accesos abren `main.py` de este clon con el
`pythonw.exe` del .venv (sin consola), así cada commit o pull se ve sin recompilar.
"""
from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
import winreg
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from mendeleev_app import APP_NAME, __version__  # noqa: E402
from mendeleev_app.identity import AUMID, ORG  # noqa: E402

INSTALL_DIR = Path(os.environ["LOCALAPPDATA"]) / "Programs" / APP_NAME
EXE_NAME = f"{APP_NAME}.exe"
UNINSTALL_KEY = rf"Software\Microsoft\Windows\CurrentVersion\Uninstall\{AUMID}"
DESCRIPTION = "Tabla periódica de escritorio"


# ----------------------------------------------------------------------------- rutas
def _known_folder(name: str) -> Path:
    """Escritorio / Programas del menú Inicio reales (respeta OneDrive y carpetas movidas)."""
    from win32com.shell import shell, shellcon

    csidl = {"desktop": shellcon.CSIDL_DESKTOPDIRECTORY, "programs": shellcon.CSIDL_PROGRAMS}[name]
    return Path(shell.SHGetFolderPath(0, csidl, None, 0))


def shortcut_paths() -> list[Path]:
    return [_known_folder("desktop") / f"{APP_NAME}.lnk", _known_folder("programs") / f"{APP_NAME}.lnk"]


# ------------------------------------------------------------------- app abierta
def _running_pids() -> list[int]:
    out = subprocess.run(["tasklist", "/FI", f"IMAGENAME eq {EXE_NAME}", "/FO", "CSV", "/NH"],
                         capture_output=True, text=True).stdout
    pids = []
    for line in out.splitlines():
        parts = [p.strip('"') for p in line.split('","')]
        if len(parts) > 1 and parts[0].lower() == EXE_NAME.lower():
            pids.append(int(parts[1]))
    return pids


def close_running_app(timeout: float = 8.0) -> None:
    if not _running_pids():
        return
    print("Cerrando Mendeleev abierta…")
    subprocess.run(["taskkill", "/IM", EXE_NAME], capture_output=True)  # WM_CLOSE: guarda preferencias
    t = time.monotonic()
    while _running_pids() and time.monotonic() - t < timeout:
        time.sleep(0.2)
    if _running_pids():
        subprocess.run(["taskkill", "/F", "/IM", EXE_NAME], capture_output=True)
        time.sleep(0.5)


# --------------------------------------------------------------------- copiado
def _rmtree(path: Path) -> None:
    for _ in range(10):
        try:
            shutil.rmtree(path)
            return
        except FileNotFoundError:
            return
        except PermissionError:
            time.sleep(0.3)
    shutil.rmtree(path, ignore_errors=True)


def copy_app(src: Path) -> None:
    INSTALL_DIR.parent.mkdir(parents=True, exist_ok=True)
    staging = INSTALL_DIR.with_name(f"{APP_NAME}.nuevo")
    old = INSTALL_DIR.with_name(f"{APP_NAME}.anterior")
    for leftover in (staging, old):
        _rmtree(leftover)
    shutil.copytree(src, staging)
    if INSTALL_DIR.exists():
        INSTALL_DIR.rename(old)
    try:
        staging.rename(INSTALL_DIR)
    except OSError:
        if old.exists() and not INSTALL_DIR.exists():
            old.rename(INSTALL_DIR)  # vuelve la versión anterior
        raise
    _rmtree(old)


# ----------------------------------------------------------------- accesos directos
def create_shortcut(lnk: Path, exe: Path, args: str = "", workdir: Path | None = None,
                    icon: Path | None = None) -> None:
    import pythoncom
    from win32com.propsys import propsys, pscon
    from win32com.shell import shell

    link = pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER,
                                      shell.IID_IShellLink)
    link.SetPath(str(exe))
    link.SetArguments(args)
    link.SetWorkingDirectory(str(workdir or exe.parent))
    link.SetIconLocation(str(icon or exe), 0)
    link.SetDescription(DESCRIPTION)
    store = link.QueryInterface(propsys.IID_IPropertyStore)
    store.SetValue(pscon.PKEY_AppUserModel_ID, propsys.PROPVARIANTType(AUMID, pythoncom.VT_LPWSTR))
    store.Commit()
    lnk.parent.mkdir(parents=True, exist_ok=True)
    if lnk.exists():
        lnk.unlink()
    link.QueryInterface(pythoncom.IID_IPersistFile).Save(str(lnk), 0)


def read_shortcut(lnk: Path) -> dict:
    """Lee destino, ícono y AUMID de un .lnk (para verificar)."""
    import pythoncom
    from win32com.propsys import propsys, pscon
    from win32com.shell import shell

    link = pythoncom.CoCreateInstance(shell.CLSID_ShellLink, None, pythoncom.CLSCTX_INPROC_SERVER,
                                      shell.IID_IShellLink)
    link.QueryInterface(pythoncom.IID_IPersistFile).Load(str(lnk), 0)
    store = link.QueryInterface(propsys.IID_IPropertyStore)
    return {
        "destino": link.GetPath(0)[0],
        "icono": link.GetIconLocation(),
        "aumid": store.GetValue(pscon.PKEY_AppUserModel_ID).GetValue(),
    }


# --------------------------------------------------------------- registro de Windows
def register_uninstall(exe: Path) -> None:
    uninstall = INSTALL_DIR / "desinstalar.cmd"
    py = Path(sys.executable)
    uninstall.write_text(
        "@echo off\r\n"
        f'"{py}" "{ROOT / "tools" / "desinstalar.py"}" %*\r\n', encoding="utf-8")
    size_kb = sum(f.stat().st_size for f in INSTALL_DIR.rglob("*") if f.is_file()) // 1024
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, UNINSTALL_KEY) as k:
        winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, APP_NAME)
        winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, __version__)
        winreg.SetValueEx(k, "Publisher", 0, winreg.REG_SZ, ORG)
        winreg.SetValueEx(k, "DisplayIcon", 0, winreg.REG_SZ, f"{exe},0")
        winreg.SetValueEx(k, "InstallLocation", 0, winreg.REG_SZ, str(INSTALL_DIR))
        winreg.SetValueEx(k, "UninstallString", 0, winreg.REG_SZ, f'"{uninstall}"')
        winreg.SetValueEx(k, "EstimatedSize", 0, winreg.REG_DWORD, size_kb)
        winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
        winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)


def refresh_shell() -> None:
    from win32com.shell import shell, shellcon

    shell.SHChangeNotify(shellcon.SHCNE_ASSOCCHANGED, shellcon.SHCNF_IDLIST, None, None)


# ---------------------------------------------------------------------------- main
def install_dev(sin_escritorio: bool) -> int:
    pyw = ROOT / ".venv" / "Scripts" / "pythonw.exe"
    if not pyw.exists():
        print(f"No encontré {pyw}. Creá el venv primero (ver README).")
        return 1
    icon = ROOT / "mendeleev_app" / "assets" / "mendeleev.ico"
    links = shortcut_paths()
    if sin_escritorio:
        links = links[1:]
    for lnk in links:
        create_shortcut(lnk, pyw, args=f'"{ROOT / "main.py"}"', workdir=ROOT, icon=icon)
    refresh_shell()
    print(f"\nAccesos de desarrollo: abren {ROOT / 'main.py'} (sin compilar)")
    for lnk in links:
        info = read_shortcut(lnk)
        print(f"  acceso directo: {lnk}\n    → {info['destino']} | AUMID {info['aumid']}")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Instala Mendeleev para este usuario.")
    ap.add_argument("--sin-build", action="store_true", help="usar el dist/ ya construido")
    ap.add_argument("--sin-escritorio", action="store_true", help="no crear acceso en el Escritorio")
    ap.add_argument("--dev", action="store_true",
                    help="accesos directos al código de este clon (pythonw main.py), sin compilar")
    args = ap.parse_args()

    if args.dev:
        return install_dev(args.sin_escritorio)
    if args.sin_build:
        from build_exe import APP_DIR
    else:
        from build_exe import APP_DIR, build

        build()
    if not (APP_DIR / EXE_NAME).exists():
        print(f"No encontré {APP_DIR / EXE_NAME}. Corré sin --sin-build.")
        return 1

    close_running_app()
    copy_app(APP_DIR)
    exe = INSTALL_DIR / EXE_NAME
    links = shortcut_paths()
    if args.sin_escritorio:
        links = links[1:]
    for lnk in links:
        create_shortcut(lnk, exe)
    register_uninstall(exe)
    refresh_shell()

    print(f"\nMendeleev {__version__} instalada en {INSTALL_DIR}")
    for lnk in links:
        info = read_shortcut(lnk)
        print(f"  acceso directo: {lnk}\n    → {info['destino']} | AUMID {info['aumid']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
