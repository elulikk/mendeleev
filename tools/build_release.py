"""Arma el release del .exe para el actualizador: zip + sha256 + release.json.

    .venv/Scripts/python tools/build_release.py              construye el .exe y arma el release
    .venv/Scripts/python tools/build_release.py --sin-build  usa el dist/Mendeleev ya construido

Deja en `dist/release/`:
  - `Mendeleev-<versión>-win64.zip`   el contenido de dist/Mendeleev (el .exe y _internal/)
  - `Mendeleev-<versión>-win64.zip.sha256`
  - `release.json`                    versión, nombre del zip, tamaño, sha256 y novedades

La app instalada lee `release.json` del último release de GitHub (ver `RELEASES_REPO` en
`mendeleev_app/updater.py`). Para publicarlo: `tools/publicar_release.py`.
Antes de cada release, subí `__version__` en `mendeleev_app/__init__.py`: el actualizador solo
ofrece versiones mayores a la instalada.

Para probar sin GitHub: `MENDELEEV_UPDATE_FEED=<ruta a dist/release>` al abrir Mendeleev.exe.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

from mendeleev_app import APP_NAME, __version__  # noqa: E402

APP_DIR = ROOT / "dist" / APP_NAME
OUT = ROOT / "dist" / "release"


def notes_from_changelog(version: str) -> str:
    """La sección de esa versión en CHANGELOG.md (o «Sin publicar» si todavía no tiene la suya)."""
    text = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    parts = re.split(r"(?m)^## ", text)[1:]
    for wanted in (f"[{version}]", "[Sin publicar]"):
        for part in parts:
            if part.startswith(wanted):
                return "\n".join(part.splitlines()[1:]).strip()
    return ""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def build_release(version: str = __version__) -> Path:
    if not (APP_DIR / f"{APP_NAME}.exe").exists():
        raise SystemExit(f"Falta {APP_DIR}: corré primero tools/build_exe.py (o sacá --sin-build).")
    OUT.mkdir(parents=True, exist_ok=True)
    name = f"{APP_NAME}-{version}-win64.zip"
    zpath = OUT / name
    with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as z:
        for f in sorted(APP_DIR.rglob("*")):
            if f.is_file():
                z.write(f, f.relative_to(APP_DIR).as_posix())
    digest = sha256(zpath)
    (OUT / f"{name}.sha256").write_text(f"{digest}  {name}\n", encoding="utf-8")
    rel = {"version": version, "asset": name, "size": zpath.stat().st_size, "sha256": digest,
           "notes": notes_from_changelog(version)}
    (OUT / "release.json").write_text(json.dumps(rel, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"{name}  {rel['size'] / 1e6:.1f} MB  sha256 {digest[:16]}…")
    print(f"Listo en {OUT}")
    return OUT


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--sin-build", action="store_true", help="no reconstruir el .exe")
    args = ap.parse_args()
    if not args.sin_build:
        subprocess.run([sys.executable, str(ROOT / "tools" / "build_exe.py")], check=True)
    build_release()
