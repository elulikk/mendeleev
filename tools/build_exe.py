"""Construye `dist/Mendeleev/Mendeleev.exe` (PyInstaller, onedir, sin consola).

    .venv/Scripts/python tools/build_exe.py

- Ícono `mendeleev_app/assets/mendeleev.ico` y recursos de versión (FileDescription y
  ProductName "Mendeleev", CompanyName "Tiniebla", versión de `mendeleev_app.__version__`):
  así el Administrador de tareas y Explorer muestran "Mendeleev" y no "Python".
- Incluye `data/` y `assets/`; excluye lo que la app no usa (pandas, mendeleev, openpyxl,
  módulos Qt pesados, traducciones de Qt, OpenGL por software) para pesar poco y arrancar rápido.
- onedir (no onefile): onefile se descomprime en %TEMP% en cada arranque, mucho más lento.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from mendeleev_app import APP_NAME, __version__  # noqa: E402
from mendeleev_app.identity import ORG  # noqa: E402

BUILD = ROOT / "build"
DIST = ROOT / "dist"
APP_DIR = DIST / APP_NAME
EXE = APP_DIR / f"{APP_NAME}.exe"
ICON = ROOT / "mendeleev_app" / "assets" / "mendeleev.ico"

EXCLUDE_MODULES = [
    # librerías que solo usan las herramientas de datos
    "pandas", "numpy", "mendeleev", "openpyxl", "sqlalchemy", "scipy", "matplotlib", "PIL",
    "pyfiglet", "colorama", "deprecated", "pydantic",
    # stdlib que no se usa
    "tkinter", "unittest", "pydoc", "doctest", "lib2to3", "xmlrpc", "pdb", "sqlite3",
    "ssl", "_ssl", "_hashlib", "bz2", "_bz2", "lzma", "_lzma",
    # pywin32 (solo lo usa el instalador)
    "win32com", "pythoncom", "pywintypes", "win32api",
    # módulos Qt no usados (QtCore, QtGui, QtWidgets, QtNetwork, QtSvg y QtOpenGL/QtOpenGLWidgets
    # —vista 3D— sí)
    "PySide6.QtQml", "PySide6.QtQuick", "PySide6.QtQuickWidgets", "PySide6.QtQuick3D",
    "PySide6.QtWebEngineCore", "PySide6.QtWebEngineWidgets", "PySide6.QtWebChannel",
    "PySide6.QtMultimedia", "PySide6.QtMultimediaWidgets", "PySide6.QtCharts",
    "PySide6.QtDataVisualization", "PySide6.QtGraphs", "PySide6.Qt3DCore", "PySide6.QtPdf",
    "PySide6.QtPdfWidgets", "PySide6.QtSql",
    "PySide6.QtTest", "PySide6.QtDesigner", "PySide6.QtHelp", "PySide6.QtBluetooth",
    "PySide6.QtPositioning", "PySide6.QtLocation", "PySide6.QtSensors", "PySide6.QtSerialPort",
    "PySide6.QtTextToSpeech", "PySide6.QtXml", "PySide6.QtDBus", "PySide6.QtConcurrent",
    "PySide6.QtUiTools", "PySide6.QtSpatialAudio", "PySide6.QtRemoteObjects", "PySide6.QtScxml",
]

# Archivos que PyInstaller arrastra igual y la app no necesita (rutas relativas a _internal/PySide6).
PRUNE = [
    "translations",                      # traducciones de Qt (la UI es propia, en español)
    "opengl32sw.dll",                    # OpenGL por software (~20 MB): pintamos con QPainter
    "Qt6Pdf.dll", "Qt6Qml.dll", "Qt6QmlModels.dll", "Qt6QmlMeta.dll", "Qt6QmlWorkerScript.dll",
    "Qt6Quick.dll", "Qt6VirtualKeyboard.dll",
    "plugins/imageformats/qpdf.dll", "plugins/imageformats/qtiff.dll", "plugins/imageformats/qwebp.dll",
    "plugins/imageformats/qtga.dll", "plugins/imageformats/qwbmp.dll", "plugins/imageformats/qicns.dll",
    "plugins/imageformats/qgif.dll",     # qjpeg.dll se queda: splash.jpg y papel.jpg
    "plugins/platforminputcontexts", "plugins/networkinformation", "plugins/generic",
    "plugins/tls",                       # QLocalSocket no usa TLS
    "plugins/platforms/qminimal.dll", "plugins/platforms/qoffscreen.dll", "plugins/platforms/qdirect2d.dll",
    "../libssl-3-x64.dll", "../libcrypto-3-x64.dll",  # OpenSSL de Qt: sin TLS no se carga
]


def _version_tuple() -> tuple[int, int, int, int]:
    nums = [int("".join(ch for ch in part if ch.isdigit()) or 0) for part in __version__.split(".")]
    return tuple((nums + [0, 0, 0, 0])[:4])  # type: ignore[return-value]


def _version_file() -> Path:
    v = _version_tuple()
    txt = f"""# Recursos de versión de {APP_NAME}.exe (generado por tools/build_exe.py)
VSVersionInfo(
  ffi=FixedFileInfo(filevers={v}, prodvers={v}, mask=0x3f, flags=0x0, OS=0x40004,
                    fileType=0x1, subtype=0x0, date=(0, 0)),
  kids=[
    StringFileInfo([StringTable('0C0A04B0', [
      StringStruct('CompanyName', '{ORG}'),
      StringStruct('FileDescription', '{APP_NAME}'),
      StringStruct('FileVersion', '{__version__}'),
      StringStruct('InternalName', '{APP_NAME}'),
      StringStruct('LegalCopyright', '© {ORG}'),
      StringStruct('OriginalFilename', '{APP_NAME}.exe'),
      StringStruct('ProductName', '{APP_NAME}'),
      StringStruct('ProductVersion', '{__version__}')])]),
    VarFileInfo([VarStruct('Translation', [0x0C0A, 1200])])
  ]
)
"""
    BUILD.mkdir(exist_ok=True)
    path = BUILD / "version_info.txt"
    path.write_text(txt, encoding="utf-8")
    return path


def _dir_size(path: Path) -> int:
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def build() -> Path:
    if not ICON.exists():
        subprocess.run([sys.executable, str(ROOT / "tools" / "make_icon.py")], check=True)
    sep = ";"
    args = [
        sys.executable, "-m", "PyInstaller", str(ROOT / "main.py"),
        "--noconfirm", "--clean", "--onedir", "--windowed",
        "--name", APP_NAME,
        "--icon", str(ICON),
        "--version-file", str(_version_file()),
        "--distpath", str(DIST), "--workpath", str(BUILD / "pyi"), "--specpath", str(BUILD),
        "--add-data", f"{ROOT / 'mendeleev_app' / 'data'}{sep}mendeleev_app/data",
        "--add-data", f"{ROOT / 'mendeleev_app' / 'assets'}{sep}mendeleev_app/assets",
        "--add-data", f"{ROOT / 'mendeleev_app' / 'ui' / 'assets'}{sep}mendeleev_app/ui/assets",
        "--add-data", f"{ROOT / 'CHANGELOG.md'}{sep}.",
        "--log-level", "WARN",
    ]
    for m in EXCLUDE_MODULES:
        args += ["--exclude-module", m]
    t = time.perf_counter()
    subprocess.run(args, check=True, cwd=ROOT)
    qt = APP_DIR / "_internal" / "PySide6"
    for rel in PRUNE:
        target = qt / rel
        if target.is_dir():
            shutil.rmtree(target)
        elif target.exists():
            target.unlink()
    print(f"\nListo en {time.perf_counter() - t:.0f} s: {EXE}")
    print(f"Tamaño de {APP_DIR.name}/: {_dir_size(APP_DIR) / 1e6:.1f} MB")
    return EXE


if __name__ == "__main__":
    build()
